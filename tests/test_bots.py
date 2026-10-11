"""Bot opponents: they join a long search, play like a player and never take rewards."""

from __future__ import annotations

import random
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from hockey_bot.db.models import Match, MatchDecision, MatchmakingEntry, User
from hockey_bot.game import admin, bots, cards, matchmaking, trophies
from hockey_bot.game.matches import Timing, lock_match, submit_decision
from hockey_bot.sim.types import Lineup, Tactic

from .conftest import fast_settings
from .test_game_services import new_player, play_match_to_end

pytestmark = pytest.mark.db

SETTINGS = fast_settings()
TIMING = Timing.from_settings(SETTINGS)


def now() -> datetime:
    return datetime.now(UTC)


async def _queue(sf, uid: int, t: datetime) -> None:
    async with sf() as s, s.begin():
        assert (await matchmaking.join_queue(s, uid, uid, TIMING, t)).match is None


async def _sweep(sf, t: datetime, after: float = 5) -> matchmaking.SweepResult:
    async with sf() as s, s.begin():
        return await matchmaking.sweep_queue(s, TIMING, t, 90, after)


async def test_bot_joins_only_after_waiting(session_factory):
    sf = session_factory
    a = await new_player(sf, 7101)
    t0 = now()
    await _queue(sf, a, t0)
    assert (await _sweep(sf, t0 + timedelta(seconds=3))).started == []
    assert (await _sweep(sf, t0 + timedelta(seconds=3), after=0)).started == []  # bots off
    result = await _sweep(sf, t0 + timedelta(seconds=18))
    assert len(result.started) == 1 and result.timed_out == []
    async with sf() as s:
        m = await s.get(Match, result.started[0])
        human = await s.get(User, a)
        bot = await s.get(User, m.away_user_id if m.home_user_id == a else m.home_user_id)
        assert m.mode == "ranked" and bot.is_bot and bot.tg_id < 0
        assert human.active_match_id == m.id and bot.active_match_id is None
        assert await s.get(MatchmakingEntry, a) is None
        line = Lineup.from_list(m.away_lineup if bot.id == m.away_user_id else m.home_lineup)
        assert all(p.card_id.startswith("-") for p in line.players)
        assert abs(bot.rating - human.rating) <= 45


async def test_bot_strength_is_close_to_player(session_factory):
    sf = session_factory
    a = await new_player(sf, 7102)
    async with sf() as s:
        await bots.ensure_pool(s)
        mine = sum(p.ovr for p in (await cards.require_full_lineup(s, a)).players)
        for seed in range(20):
            line = await bots.build_lineup(s, a, 30, "NHL", random.Random(seed))
            theirs = sum(p.ovr for p in line.players)
            assert abs(theirs - mine) / 6 <= 6


async def test_bots_switch_off(session_factory):
    sf = session_factory
    a = await new_player(sf, 7103)
    t0 = now()
    await _queue(sf, a, t0)
    async with sf() as s, s.begin():
        await admin.toggle_bots(s, 999, False)
    try:
        assert (await _sweep(sf, t0 + timedelta(seconds=40))).started == []
    finally:
        async with sf() as s, s.begin():
            await admin.toggle_bots(s, 999, True)


async def test_match_against_bot_rewards_only_the_human(session_factory):
    sf = session_factory
    a = await new_player(sf, 7104)
    t0 = now()
    async with sf() as s, s.begin():
        m = await bots.start_match(s, a, TIMING, t0, random.Random(5))
        mid, bot_id = m.id, (m.away_user_id if m.home_user_id == a else m.home_user_id)
        side = "home" if m.home_user_id == a else "away"
        bot_rating = (await s.get(User, bot_id)).rating
    # the human picks: the bot answers within a few seconds instead of the full timer
    async with sf() as s, s.begin():
        await submit_decision(s, mid, a, 1, Tactic.PRESSURE, t0)
    async with sf() as s:
        m = await lock_match(s, mid)
        assert m.phase_deadline <= t0 + timedelta(seconds=4.6)
    m = await play_match_to_end(sf, mid, t0)
    assert m.status == "finished"
    async with sf() as s:
        human, bot = await s.get(User, a), await s.get(User, bot_id)
        assert human.matches_played == 1 and human.active_match_id is None
        assert bot.matches_played == 0 and bot.rating == bot_rating and bot.coins == 0
        assert m.rewards[side]["coins"] > 0
        bot_side = "away" if side == "home" else "home"
        decisions = (
            await s.scalars(
                select(MatchDecision).where(
                    MatchDecision.match_id == mid, MatchDecision.side == bot_side
                )
            )
        ).all()
        assert decisions and all(d.source == "player" for d in decisions)
        board = await trophies.leaderboard(s, 50)
        assert all(not u.is_bot for u, _ in board)


async def test_waiting_players_meet_each_other_before_bots(session_factory):
    sf = session_factory
    ids = [await new_player(sf, 7110 + i) for i in range(2)]
    t0 = now()
    async with sf() as s, s.begin():
        for uid in ids:
            await s.merge(
                MatchmakingEntry(
                    user_id=uid,
                    rating=1000,
                    side="NHL",
                    chat_id=uid,
                    joined_at=t0 - timedelta(seconds=60),
                )
            )
    # two waiting humans are paired with each other first, not with bots
    result = await _sweep(sf, t0)
    assert len(result.started) == 1
    async with sf() as s:
        m = await s.get(Match, result.started[0])
        assert {m.home_user_id, m.away_user_id} == set(ids)


async def test_stale_active_match_is_cleared(session_factory):
    from sqlalchemy import update as sql_update

    sf = session_factory
    a = await new_player(sf, 7121)
    t0 = now()
    async with sf() as s, s.begin():
        m = await bots.start_match(s, a, TIMING, t0, random.Random(1))
        mid = m.id
    async with sf() as s, s.begin():
        await s.execute(sql_update(Match).where(Match.id == mid).values(status="finished"))
    async with sf() as s, s.begin():
        assert (await s.get(User, a)).active_match_id == mid  # stale pointer
        assert (await matchmaking.join_queue(s, a, a, TIMING, t0)).match is None
        assert (await s.get(User, a)).active_match_id is None


def test_pairing_by_rating_and_newcomers_first():
    from types import SimpleNamespace as NS

    t0 = now()

    def e(uid, rating, ago):
        return NS(user_id=uid, rating=rating, joined_at=t0 - timedelta(seconds=ago))

    vet_a, vet_b, far, rookie = e(1, 1300, 2), e(2, 1350, 1), e(3, 900, 1), e(4, 1000, 1)
    played = {1: 50, 2: 60, 3: 40, 4: 3}
    pairs = matchmaking.pair_up([vet_a, vet_b, far, rookie], played, t0)
    assert [(a.user_id, b.user_id) for a, b in pairs] == [(1, 2)]  # close ratings only
    # after a long wait the gap may grow and the newcomer tier opens
    later = t0 + timedelta(seconds=60)
    pairs = matchmaking.pair_up([far, rookie], played, later)
    assert [(a.user_id, b.user_id) for a, b in pairs] == [(3, 4)]
