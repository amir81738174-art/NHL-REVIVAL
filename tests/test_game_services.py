"""Game services on a real PostgreSQL: idempotency, ownership, stages, restart recovery."""

from __future__ import annotations

import asyncio
import random
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select, update

from hockey_bot.db.models import (
    CardTemplate,
    CoinLedger,
    EventPoints,
    Match,
    MatchDecision,
    Pack,
    User,
    UserCard,
)
from hockey_bot.game import admin, cards, economy, matchmaking, packs, users
from hockey_bot.game.errors import AlreadyDone, Forbidden, GameError, NotEnoughCoins, StaleAction
from hockey_bot.game.events import TASKS
from hockey_bot.game.matches import (
    Timing,
    advance,
    cancel_match,
    create_match,
    export_for_replay,
    load_segments,
    lock_match,
    submit_decision,
)
from hockey_bot.game.rewards import finalize_match
from hockey_bot.sim.engine import replay
from hockey_bot.sim.types import Lineup, MatchState, Tactic

from .conftest import fast_settings

pytestmark = pytest.mark.db

SETTINGS = fast_settings()
TIMING = Timing.from_settings(SETTINGS)


def now() -> datetime:
    return datetime.now(UTC)


async def new_player(sf, tg_id: int, side: str = "NHL") -> int:
    async with sf() as s, s.begin():
        user, created = await users.get_or_create_user(s, tg_id, f"Игрок {tg_id}")
        assert created
        await users.choose_side(s, user.id, side, random.Random(tg_id))
        return user.id


async def play_match_to_end(sf, match_id: int, clock_start: datetime) -> Match:
    """Drive a match by calling advance() with a fake clock that jumps over deadlines."""
    t = clock_start
    for _ in range(500):
        async with sf() as s, s.begin():
            m = await lock_match(s, match_id)
            if m.status != "active":
                return m
            t = max(t, m.phase_deadline)
            await advance(s, m, TIMING, t, SETTINGS)
    raise AssertionError("match did not finish")


# --- profile, side, starter line --------------------------------------------------------------


async def test_start_creates_profile_once_and_starter_line_is_valid(session_factory):
    sf = session_factory
    uid = await new_player(sf, 1001, "KHL")
    async with sf() as s:
        lineup = await cards.get_lineup(s, uid)
        user = await s.get(User, uid)
        assert set(lineup) == {"LW", "C", "RW", "LD", "RD", "G"}
        assert all(
            c.league == "KHL" and c.base_ovr <= economy.STARTER_MAX_OVR for c in lineup.values()
        )
        assert lineup["G"].position == "G"
        assert user.coins == economy.STARTING_COINS
    async with sf() as s, s.begin():
        _, created = await users.get_or_create_user(s, 1001, "Новое имя")
        assert not created
        with pytest.raises(AlreadyDone):
            await users.choose_side(s, uid, "NHL")
    async with sf() as s:
        assert await cards.count_cards(s, uid) == 6


async def test_concurrent_side_choice_grants_starter_only_once(session_factory):
    sf = session_factory
    async with sf() as s, s.begin():
        user, _ = await users.get_or_create_user(s, 1002, "Twin")

    async def choose():
        try:
            async with sf() as s, s.begin():
                await users.choose_side(s, user.id, "NHL")
            return "ok"
        except AlreadyDone:
            return "dup"

    results = await asyncio.gather(*(choose() for _ in range(5)))
    assert results.count("ok") == 1
    async with sf() as s:
        assert await cards.count_cards(s, user.id) == 6
        assert (await s.get(User, user.id)).coins == economy.STARTING_COINS


# --- lineup -----------------------------------------------------------------------------------


async def test_lineup_swap_and_ownership_checks(session_factory):
    sf = session_factory
    a = await new_player(sf, 2001)
    b = await new_player(sf, 2002)
    async with sf() as s, s.begin():
        lineup = await cards.get_lineup(s, a)
        lw, rw = lineup["LW"], lineup["RW"]
        await cards.set_slot(s, a, "RW", lw.id)  # swap LW and RW
    async with sf() as s:
        lineup = await cards.get_lineup(s, a)
        assert lineup["RW"].id == lw.id and lineup["LW"].id == rw.id
    async with sf() as s, s.begin():
        with pytest.raises(GameError):
            await cards.set_slot(s, a, "G", lineup["C"].id)  # skater cannot play goalie
    async with sf() as s, s.begin():
        foreign = (await cards.get_lineup(s, b))["C"]
        with pytest.raises(Forbidden):
            await cards.set_slot(s, a, "C", foreign.id)


async def test_upgrade_is_paid_once_even_on_double_press(session_factory, no_sales):
    sf = session_factory
    uid = await new_player(sf, 2101)
    async with sf() as s, s.begin():
        card = (await cards.get_lineup(s, uid))["C"]
        await admin.give_coins(s, 999, str(2101), 1000)
        with pytest.raises(GameError):  # coins are not enough without card XP
            await cards.upgrade_card(s, uid, card.id, from_level=0)
        await s.execute(
            update(UserCard).where(UserCard.id == card.id).values(xp=economy.UPGRADE_XP[0])
        )

    async def press():
        try:
            async with sf() as s, s.begin():
                await cards.upgrade_card(s, uid, card.id, from_level=0)
            return "ok"
        except AlreadyDone:
            return "dup"

    results = await asyncio.gather(press(), press(), press())
    assert results.count("ok") == 1
    async with sf() as s:
        assert (await cards.get_card(s, uid, card.id)).level == 1
        assert (await s.get(User, uid)).coins == (
            economy.STARTING_COINS + 1000 - economy.UPGRADE_COSTS[0]
        )


async def test_cannot_spend_more_than_balance(session_factory):
    sf = session_factory
    uid = await new_player(sf, 2201)
    async with sf() as s, s.begin():
        with pytest.raises(NotEnoughCoins):
            await packs.buy_pack_with_coins(s, uid, "k1")
    async with sf() as s:
        assert (await s.get(User, uid)).coins == economy.STARTING_COINS


# --- packs ------------------------------------------------------------------------------------


async def test_buy_choice_idempotent_and_pick_once(session_factory, no_sales):
    sf = session_factory
    uid = await new_player(sf, 3001)
    async with sf() as s, s.begin():
        await admin.give_coins(s, 999, str(3001), 2000)

    async def buy(key):
        try:
            async with sf() as s, s.begin():
                return await packs.buy_pack_with_coins(s, uid, key)
        except AlreadyDone:
            return None

    ids = await asyncio.gather(buy("same"), buy("same"), buy("same"))
    pack_ids = [i for i in ids if i]
    assert len(pack_ids) == 1
    async with sf() as s:
        coins = (await s.get(User, uid)).coins
        assert coins == economy.STARTING_COINS + 2000 - economy.STANDARD_PACK_PRICE
        pack = await packs.get_pack(s, uid, pack_ids[0])
        pool = await packs.eligible(s, uid, pack)
        # the player sees every allowed card, best first, none above the cap
        assert pool and all(t.base_ovr <= 70 and t.collection == "default" for t in pool)
        assert [t.base_ovr for t in pool] == sorted((t.base_ovr for t in pool), reverse=True)
        assert pool == await packs.eligible(s, uid, pack)  # the same list every time
        goalies = await packs.eligible(s, uid, pack, "G")
        assert goalies and all(t.position == "G" for t in goalies)
    chosen = pool[0].id
    for i in range(3):
        async with sf() as s, s.begin():
            card, left = await packs.pick(s, uid, pack_ids[0], chosen)
            assert card.template_id == chosen and left == 2 - i
    async with sf() as s, s.begin():
        with pytest.raises(AlreadyDone):
            await packs.pick(s, uid, pack_ids[0], chosen)
    async with sf() as s:
        assert await cards.count_cards(s, uid) == 6 + 3


async def test_choice_cannot_take_a_card_above_the_cap(session_factory):
    sf = session_factory
    uid = await new_player(sf, 3002)
    async with sf() as s, s.begin():
        pid = await packs.grant_pack(s, uid, "single", "test:cap")
        strong = await s.scalar(
            select(CardTemplate.id).where(
                CardTemplate.collection == "default", CardTemplate.base_ovr >= 72
            )
        )
        with pytest.raises(GameError):
            await packs.pick(s, uid, pid, strong)


async def test_cap_hit_choice(session_factory):
    sf = session_factory
    uid = await new_player(sf, 3051)
    async with sf() as s, s.begin():
        await admin.give_pack(s, 999, str(3051), "pick:cap_hit")
    async with sf() as s, s.begin():
        pack = (await packs.list_unopened(s, uid))[0]
        pool = await packs.eligible(s, uid, pack)
        assert pool and {t.collection for t in pool} == {"cap_hit"}
        card, left = await packs.pick(s, uid, pack.id, pool[-1].id)
    assert card.collection == "cap_hit" and left == 0
    assert packs.pack_name("cap_hit") == "Карта Cap Hit на выбор"
    start = datetime.fromisoformat(economy.CAP_HIT_PACK_SALE[0])
    assert packs.cap_hit_sale_state(start - timedelta(minutes=1)) == "soon"
    assert packs.cap_hit_sale_state(start) == "on"
    assert packs.cap_hit_sale_state(datetime.fromisoformat(economy.CAP_HIT_PACK_SALE[1])) == "over"


async def test_foreign_choice_cannot_be_used(session_factory):
    sf = session_factory
    a = await new_player(sf, 3101)
    b = await new_player(sf, 3102)
    async with sf() as s, s.begin():
        pid = await packs.grant_pack(s, a, "standard", "test")
    async with sf() as s, s.begin():
        with pytest.raises(Forbidden):
            await packs.get_pack(s, b, pid)


# --- matches ----------------------------------------------------------------------------------


async def test_decisions_are_hidden_single_and_stage_checked(session_factory):
    sf = session_factory
    a = await new_player(sf, 4001, "NHL")
    b = await new_player(sf, 4002, "KHL")
    c = await new_player(sf, 4003, "KHL")
    t0 = now()
    async with sf() as s, s.begin():
        m = await create_match(s, a, b, "ranked", TIMING, t0, seed=77)
        mid, stage = m.id, m.stage
    async with sf() as s, s.begin():
        out = await submit_decision(s, mid, a, stage, Tactic.PRESSURE, t0)
        assert not out.both_ready
    async with sf() as s, s.begin():
        with pytest.raises(AlreadyDone):
            await submit_decision(s, mid, a, stage, Tactic.DEFENSE, t0)
    async with sf() as s, s.begin():
        with pytest.raises(Forbidden):
            await submit_decision(s, mid, c, stage, Tactic.DEFENSE, t0)
    async with sf() as s, s.begin():
        with pytest.raises(StaleAction):
            await submit_decision(s, mid, b, stage + 1, Tactic.DEFENSE, t0)
    async with sf() as s, s.begin():
        out = await submit_decision(s, mid, b, stage, Tactic.DEFENSE, t0)
        assert out.both_ready
    async with sf() as s:
        m = await s.get(Match, mid)
        assert m.phase_deadline <= t0 + timedelta(seconds=0.01)  # resolve immediately
        decisions = (
            await s.scalars(select(MatchDecision).where(MatchDecision.match_id == mid))
        ).all()
        assert {(d.side, d.tactic) for d in decisions} == {
            ("home", "pressure"),
            ("away", "defense"),
        }


async def test_player_cannot_join_two_matches(session_factory):
    sf = session_factory
    a = await new_player(sf, 4101)
    b = await new_player(sf, 4102)
    c = await new_player(sf, 4103)
    async with sf() as s, s.begin():
        await create_match(s, a, b, "ranked", TIMING, now())
    async with sf() as s, s.begin():
        with pytest.raises(GameError):
            await create_match(s, a, c, "ranked", TIMING, now())


async def test_full_match_timeouts_rewards_and_replay(session_factory):
    """Nobody presses anything: timeouts apply the neutral/previous tactic and the match ends."""
    sf = session_factory
    a = await new_player(sf, 5001, "NHL")
    b = await new_player(sf, 5002, "KHL")
    t0 = now()
    async with sf() as s, s.begin():
        m = await create_match(s, a, b, "ranked", TIMING, t0, seed=4242)
        mid = m.id
    m = await play_match_to_end(sf, mid, t0)
    assert m.status == "finished" and m.winner_user_id in (a, b)
    async with sf() as s:
        decisions = (
            await s.scalars(select(MatchDecision).where(MatchDecision.match_id == mid))
        ).all()
        assert decisions and all(d.source == "timeout" and d.tactic == "balance" for d in decisions)
        ua, ub = await s.get(User, a), await s.get(User, b)
        assert ua.matches_played == ub.matches_played == 1
        assert ua.active_match_id is None and ub.active_match_id is None
        assert ua.rating + ub.rating == 2 * economy.START_RATING
        assert ua.coins > economy.STARTING_COINS and ub.coins > economy.STARTING_COINS
        # first match of the day: daily bonus x2 for coins and XP of every card in the line
        info = m.rewards["home"]
        assert info["bonus_left"] == economy.DAILY_BONUS_MATCHES - 1
        assert info["xp"] == (4 if info["won"] else 2)
        line = await cards.get_lineup(s, a)
        assert {c.xp for c in line.values()} == {
            m.rewards["home" if m.home_user_id == a else "away"]["xp"]
        }
        points = (
            await s.scalars(
                select(EventPoints).where(EventPoints.event_code == "first_line_launch")
            )
        ).all()
        assert {p.side for p in points} == {"NHL", "KHL"}
        # replay from seed reproduces the stored score
        segments = await load_segments(s, mid)
        data = export_for_replay(m, segments)
        state, _ = replay(
            data["seed"],
            Lineup.from_list(data["home_lineup"]),
            Lineup.from_list(data["away_lineup"]),
            [(Tactic(h), Tactic(x)) for h, x in data["tactics"]],
        )
        assert [state.home.score, state.away.score] == data["final_score"]


async def test_rewards_are_never_paid_twice(session_factory):
    sf = session_factory
    a = await new_player(sf, 5101)
    b = await new_player(sf, 5102)
    t0 = now()
    async with sf() as s, s.begin():
        mid = (await create_match(s, a, b, "ranked", TIMING, t0, seed=1)).id
    m = await play_match_to_end(sf, mid, t0)
    async with sf() as s:
        coins_after = (await s.get(User, a)).coins
    # Force a second finalize on the finished match (e.g. a bug or a duplicated job)
    async with sf() as s, s.begin():
        match = await lock_match(s, mid)
        await finalize_match(s, match, MatchState.from_dict(match.state), now(), SETTINGS)
        match.status = "active"  # even a broken status does not reopen payouts
        await s.flush()
        await finalize_match(s, match, MatchState.from_dict(match.state), now(), SETTINGS)
        match.status = "finished"
    async with sf() as s:
        assert (await s.get(User, a)).coins == coins_after
        ledger = (
            await s.scalars(select(CoinLedger.source_key).where(CoinLedger.user_id == a))
        ).all()
        assert len(ledger) == len(set(ledger))
        assert m.status == "finished"


async def test_restart_recovery_continues_from_database(session_factory):
    """Simulate a crash between segments: a new 'process' continues the match from the DB."""
    sf = session_factory
    a = await new_player(sf, 6001)
    b = await new_player(sf, 6002)
    t0 = now()
    async with sf() as s, s.begin():
        mid = (await create_match(s, a, b, "ranked", TIMING, t0, seed=99)).id
    async with sf() as s, s.begin():
        m = await lock_match(s, mid)
        await submit_decision(s, mid, a, m.stage, Tactic.PRESSURE, t0)
    async with sf() as s, s.begin():
        m = await lock_match(s, mid)
        await submit_decision(s, mid, b, m.stage, Tactic.DEFENSE, t0)
    # "crash" here: nothing in memory survives. A fresh loop picks the overdue match.
    finished = await play_match_to_end(sf, mid, t0 + timedelta(minutes=5))
    assert finished.status == "finished"
    async with sf() as s:
        segs = await load_segments(s, mid)
        assert segs[0].home_tactic == "pressure" and segs[0].away_tactic == "defense"
        assert all(x.home_tactic == "pressure" for x in segs[1:])  # timeout keeps previous tactic
        assert all(x.away_tactic == "defense" for x in segs[1:])


async def test_free_pack_after_three_matches_and_event_tasks(session_factory):
    sf = session_factory
    a = await new_player(sf, 7001, "NHL")
    b = await new_player(sf, 7002, "KHL")
    for i in range(3):
        t0 = now()
        async with sf() as s, s.begin():
            mid = (await create_match(s, a, b, "ranked", TIMING, t0, seed=1000 + i)).id
        await play_match_to_end(sf, mid, t0)
    async with sf() as s:
        for uid in (a, b):
            free = (
                await s.scalars(
                    select(Pack).where(Pack.user_id == uid, Pack.source_key == "free_pack_first3")
                )
            ).all()
            assert len(free) == 1
        progress = await s.scalar(
            select(func.count())
            .select_from(EventPoints)
            .where(EventPoints.source_key.like("event:%play3"))
        )
        assert progress == 2  # "play 3 matches" completed by both
        assert len(TASKS) == 4


async def test_same_opponent_farming_is_limited(session_factory):
    sf = session_factory
    a = await new_player(sf, 7101)
    b = await new_player(sf, 7102)
    for i in range(SETTINGS.same_opponent_daily_rewarded + 1):
        t0 = now()
        async with sf() as s, s.begin():
            mid = (await create_match(s, a, b, "friendly", TIMING, t0, seed=i)).id
        m = await play_match_to_end(sf, mid, t0)
    assert m.rewards["home"]["limited"] and m.rewards["home"]["coins"] == 0


async def test_cancel_stuck_match(session_factory):
    sf = session_factory
    a = await new_player(sf, 8001)
    b = await new_player(sf, 8002)
    async with sf() as s, s.begin():
        mid = (await create_match(s, a, b, "ranked", TIMING, now())).id
    async with sf() as s, s.begin():
        await admin.admin_cancel_match(s, 999, mid)
    async with sf() as s, s.begin():
        with pytest.raises(AlreadyDone):
            await cancel_match(s, mid, "again")
    async with sf() as s:
        assert (await s.get(User, a)).active_match_id is None
        assert (await s.get(Match, mid)).status == "cancelled"


# --- matchmaking and challenges ---------------------------------------------------------------


async def test_queue_pairs_players_and_respects_stop_switch(session_factory):
    sf = session_factory
    a = await new_player(sf, 9001)
    b = await new_player(sf, 9002)
    c = await new_player(sf, 9003)
    async with sf() as s, s.begin():
        assert (await matchmaking.join_queue(s, a, 9001, TIMING, now())).match is None
    async with sf() as s, s.begin():
        with pytest.raises(AlreadyDone):
            await matchmaking.join_queue(s, a, 9001, TIMING, now())
    async with sf() as s, s.begin():
        match = (await matchmaking.join_queue(s, b, 9002, TIMING, now())).match
        assert match is not None and {match.home_user_id, match.away_user_id} == {a, b}
    async with sf() as s, s.begin():
        await admin.toggle_matchmaking(s, 999, False)
    async with sf() as s, s.begin():
        with pytest.raises(GameError):
            await matchmaking.join_queue(s, c, 9003, TIMING, now())


async def test_simultaneous_queue_joins_are_paired_by_sweep(session_factory):
    sf = session_factory
    ids = [await new_player(sf, 9100 + i) for i in range(4)]

    async def join(uid):
        async with sf() as s, s.begin():
            return await matchmaking.join_queue(s, uid, uid, TIMING, now())

    await asyncio.gather(*(join(u) for u in ids))
    async with sf() as s, s.begin():
        await matchmaking.sweep_queue(s, TIMING, now(), 60)
    async with sf() as s:
        active = (await s.scalars(select(Match).where(Match.status == "active"))).all()
        players = [p for m in active for p in (m.home_user_id, m.away_user_id)]
        assert sorted(players) == sorted(ids) and len(set(players)) == 4


async def test_challenge_link_flow(session_factory):
    sf = session_factory
    a = await new_player(sf, 9201)
    b = await new_player(sf, 9202)
    async with sf() as s, s.begin():
        ch = await matchmaking.create_challenge(s, a, 30, now())
        token = ch.token
    async with sf() as s, s.begin():
        with pytest.raises(GameError):
            await matchmaking.accept_challenge(s, token, a, TIMING, now())
    async with sf() as s, s.begin():
        match = await matchmaking.accept_challenge(s, token, b, TIMING, now())
        assert match.mode == "friendly"
    async with sf() as s, s.begin():
        with pytest.raises(AlreadyDone):
            await matchmaking.accept_challenge(s, token, b, TIMING, now())


async def test_admin_tools(session_factory):
    sf = session_factory
    uid = await new_player(sf, 9301)
    async with sf() as s, s.begin():
        user, card = await admin.give_card(s, 999, "9301", "first_line:NHL_EDMONTON_MCDAVID", 2)
        assert card.ovr == 74
        await admin.set_balance(s, 999, f"#{uid}", 5)
    async with sf() as s:
        info = await admin.user_info(s, "9301")
        assert info.user.coins == 5 and info.cards == 7
        assert (await s.scalar(select(func.count()).select_from(UserCard))) == 7


async def test_shop_tiers_and_prices(session_factory, no_sales):
    sf = session_factory
    uid = await new_player(sf, 3301)
    async with sf() as s, s.begin():
        await admin.give_coins(s, 999, str(3301), 20000)
    spent = 0
    for kind, price in economy.SHOP_PRICES.items():
        async with sf() as s, s.begin():
            pid = await packs.buy_pack_with_coins(s, uid, f"buy-{kind}", kind)
            pack = await packs.get_pack(s, uid, pid)
            pool = await packs.eligible(s, uid, pack)
            assert max(t.base_ovr for t in pool) <= economy.PICKS[kind][3]
            spent += price
    async with sf() as s:
        coins = (await s.get(User, uid)).coins
    assert coins == economy.STARTING_COINS + 20000 - spent


def test_bonus_day_starts_at_moscow_midnight():
    from hockey_bot.game.rewards import day_start, match_xp

    assert day_start(datetime(2026, 10, 4, 20, 59, tzinfo=UTC)) == datetime(
        2026, 10, 3, 21, 0, tzinfo=UTC
    )
    assert day_start(datetime(2026, 10, 4, 21, 0, tzinfo=UTC)) == datetime(
        2026, 10, 4, 21, 0, tzinfo=UTC
    )
    assert match_xp(won=True, bonus=True) == 4 and match_xp(won=False, bonus=False) == 1
