"""Halloween event «Haunted Ice»: boss fights, candles, damage, track, chest and results."""

from __future__ import annotations

import random
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select

from hockey_bot.bot import rendering, texts
from hockey_bot.db.models import CardTemplate, EventDamage, EventPoints, Pack, User, UserCard
from hockey_bot.game import bots, economy, halloween
from hockey_bot.game.errors import AlreadyDone

from .test_game_services import TIMING, new_player, play_match_to_end

pytestmark = pytest.mark.db

ACT1 = halloween.START + timedelta(days=1, hours=9)  # 19.10, inside act I


@pytest.fixture
def live(monkeypatch):
    """Shift the event so that the real clock is inside act I (matches use real created_at)."""
    now = datetime.now(UTC)
    start = now - timedelta(days=1)
    ends = [now + timedelta(days=d) for d in (4, 9, 14)]
    monkeypatch.setattr(halloween, "START", start)
    monkeypatch.setattr(halloween, "END", ends[-1])
    # the final night stays at the end of the shifted event, away from the real clock
    monkeypatch.setattr(halloween, "FINAL_START", ends[-1] - timedelta(days=1))
    monkeypatch.setattr(halloween, "FINAL_END", ends[-1])
    monkeypatch.setattr(
        economy,
        "HW_ACTS",
        tuple(
            (n, name, boss, e.isoformat(), ovr)
            for (n, name, boss, _, ovr), e in zip(economy.HW_ACTS, ends, strict=True)
        ),
    )
    return now


def test_timeline():
    acts = halloween.acts()
    assert [a.number for a in acts] == [1, 2, 3]
    assert acts[0].starts == halloween.START and acts[-1].ends == halloween.END
    assert all(a.ends == b.starts for a, b in zip(acts, acts[1:], strict=False))
    assert halloween.act_at(ACT1).number == 1
    assert halloween.boss_now(halloween.FINAL_START + timedelta(hours=1))[0] == "Король Тумана"
    assert not halloween.is_active(halloween.START - timedelta(seconds=1))
    assert not halloween.is_active(halloween.END)


async def test_boss_fight_gives_double_candles_and_damage(session_factory, live):
    sf = session_factory
    uid = await new_player(sf, 6601)
    async with sf() as s, s.begin():
        match = await halloween.start_boss_match(s, uid, TIMING, live, random.Random(1))
        assert match.mode == "boss"
        boss = await s.get(User, match.away_user_id)
        assert boss.is_bot and boss.display_name == "Призрачный вратарь"
        mid = match.id
    done = await play_match_to_end(sf, mid, live)
    assert done.status == "finished", (done.status, done.rewards)
    info = done.rewards["home"]
    hw = info["halloween"]
    goals = done.home_score
    won = done.winner_user_id == uid
    assert hw["boss"] is True
    assert hw["damage"] == goals + (economy.HW_DAMAGE_WIN if won else 0)
    assert hw["candles"] == halloween.base_candles(won, done.decided_in) * economy.HW_BOSS_MULT
    assert info["rating"] == 0  # boss fights never move the rating
    async with sf() as s:
        assert await halloween.candles(s, uid) == hw["candles"]
        assert await halloween.act_damage(s, 1, uid) == hw["damage"]
        # bosses are never picked as ordinary opponents
        for i in range(30):
            picked = await bots.pick_bot(s, uid, live, random.Random(i))
            assert picked.tg_id > bots.BOSS_TG_BASE


async def test_daily_boss_limit(session_factory, monkeypatch, live):
    sf = session_factory
    uid = await new_player(sf, 6602)
    monkeypatch.setattr(economy, "HW_BOSS_FIGHTS_PER_DAY", 1)
    async with sf() as s, s.begin():
        m = await halloween.start_boss_match(s, uid, TIMING, live, random.Random(2))
    await play_match_to_end(sf, m.id, live)
    with pytest.raises(AlreadyDone):
        async with sf() as s, s.begin():
            await halloween.start_boss_match(s, uid, TIMING, live, random.Random(3))


async def test_track_chest_and_kill(session_factory):
    sf = session_factory
    uid = await new_player(sf, 6603)
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        s.add(
            EventPoints(
                event_code=halloween.CODE, user_id=uid, side="NHL", points=1000, source_key="t"
            )
        )
        await s.flush()
        texts_ = await halloween.claim_track(s, user)
        assert len(texts_) == 4  # 150, 400, 700, 1000
        assert await halloween.claim_track(s, user) == []
        got = await halloween.open_chest(s, user, ACT1)
        assert got == {"coins": "100 монет", "candles": "30 свечей"}.get(
            halloween.chest_of(ACT1)[0], got
        )
        # the chest is a calendar: the same day gives the same thing to everyone
        assert halloween.chest_of(halloween.START) == economy.HW_CHEST[0]
        assert halloween.chest_of(halloween.START + timedelta(days=6)) == economy.HW_CHEST[6]
        with pytest.raises(AlreadyDone):
            await halloween.open_chest(s, user, ACT1)
        assert await halloween.chest_open_today(s, uid, ACT1)
        assert not await halloween.chest_open_today(s, uid, ACT1 + timedelta(days=1))
        # the whole server kills the boss: the next match marks the kill and starts the rage
        act = halloween.act_at(ACT1)
        hp = await halloween.boss_hp(s, act)
        s.add(EventDamage(event_code=halloween.CODE, user_id=uid, act=1, damage=hp, source_key="k"))
        await s.flush()
        match = await halloween.start_boss_match(s, uid, TIMING, ACT1, random.Random(6))
        res = await halloween.on_match(
            s, user, match, won=True, goals=2, decided_in="REG", now=ACT1
        )
        assert res["killed"] is True
        view = await halloween.view(s, user, ACT1)
        assert view.killed and view.state == "active"
        text = texts.halloween_text(view)
    assert "Босс повержен" in text
    image = rendering.render_halloween(text)
    assert image[:2] == b"\xff\xd8"
    assert rendering.render_hw_boss(texts.hw_boss_text("Король Тумана", 80))[:2] == b"\xff\xd8"


async def test_act_and_final_results(session_factory):
    sf = session_factory
    a = await new_player(sf, 6604)
    b = await new_player(sf, 6605)
    async with sf() as s, s.begin():
        for uid, dmg, src in ((a, 500, "x1"), (b, 10, "x2")):
            s.add(
                EventDamage(
                    event_code=halloween.CODE, user_id=uid, act=1, damage=dmg, source_key=src
                )
            )
        s.add(
            EventDamage(
                event_code=halloween.CODE, user_id=a, act=3, damage=99, final=True, source_key="f"
            )
        )
        await s.flush()
        after_act1 = halloween.acts()[0].ends + timedelta(minutes=1)
        notes = await halloween.finish(s, after_act1)
        assert [u for u, _ in notes] == [a]  # b dealt less than HW_MIN_DAMAGE
        assert await halloween.finish(s, after_act1) == []  # paid once
        packs = await s.scalar(
            select(func.count())
            .select_from(Pack)
            .where(Pack.user_id == a, Pack.source_key.like("hw:act1%"))
        )
        hp = await halloween.boss_hp(s, halloween.acts()[0])
        killed = 500 >= hp
        assert packs == economy.HW_ACT_CARDS[1][0 if killed else 1]
        notes = await halloween.finish(s, halloween.END + timedelta(minutes=1))
        assert any(u == a and "1-е место" in t for u, t in notes)
        legend = await s.scalar(
            select(func.count())
            .select_from(UserCard)
            .join(CardTemplate, CardTemplate.id == UserCard.template_id)
            .where(UserCard.user_id == a, CardTemplate.id == economy.HW_LEGEND_TEMPLATE)
        )
        assert legend == 1


async def test_haunted_ice_cards_in_catalog(session_factory):
    async with session_factory() as s:
        rows = (
            await s.scalars(
                select(CardTemplate).where(CardTemplate.collection.like("haunted_ice%"))
            )
        ).all()
    assert len(rows) == 14  # 12 + the legend + the early access exclusive
    assert not any(r.in_packs for r in rows)
    assert {r.id for r in rows if r.collection == "haunted_ice_exclusive"} == {
        economy.HW_BUNDLE_EXCLUSIVE
    }
    assert {r.id for r in rows if r.collection == "haunted_ice_legend"} == {
        economy.HW_LEGEND_TEMPLATE
    }


def test_unused_now_import():
    assert isinstance(ACT1, datetime)


async def test_early_access_bundle(session_factory, monkeypatch):
    sf = session_factory
    uid = await new_player(sf, 7311)
    monkeypatch.setattr(
        economy, "HW_BUNDLE_EXCLUSIVE", "haunted_ice_legend:NHL_WINNIPEG_37_HELLEBUYCK"
    )
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        got = await halloween.grant_bundle(s, user, "pay:1")
        assert len(got) == 4  # 2 cards to choose, the exclusive card, candles, the theme
        assert await halloween.grant_bundle(s, user, "pay:1") == []
        from hockey_bot.game import themes

        from .picks import take_all

        assert await themes.owned(s, uid) == ["halloween"]
        assert (await s.get(User, uid)).theme == "halloween"
        assert await halloween.candles(s, uid) == economy.HW_BUNDLE_CANDLES
        chosen = await take_all(s, uid)
        assert [c.collection for c in chosen] == ["haunted_ice", "haunted_ice"]
        assert chosen[0].template_id != chosen[1].template_id  # never the same card twice
        exclusive = await s.scalar(
            select(func.count())
            .select_from(UserCard)
            .where(UserCard.user_id == uid, UserCard.template_id == economy.HW_BUNDLE_EXCLUSIVE)
        )
        assert exclusive == 1


def test_bundle_sale_window():
    assert halloween.bundle_state(datetime(2026, 10, 10, 12, tzinfo=UTC)) == "soon"
    assert halloween.bundle_state(datetime(2026, 10, 11, 12, tzinfo=UTC)) == "on"
    assert halloween.bundle_state(datetime(2026, 11, 3, tzinfo=UTC)) == "over"
    assert "480" in texts.halloween_bundle_text("on")
    assert "шанс" not in texts.halloween_bundle_text("on")
