"""Quests and event motivation (milestones, fair side result)."""

from __future__ import annotations

import random
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select

from hockey_bot.db.models import EventPoints, GameEvent, Quest, User
from hockey_bot.game import economy, events, quests, users

IN_SEASON = datetime(2026, 10, 10, 12, 0, tzinfo=UTC)


async def player(sf, tg_id: int, side: str = "NHL") -> int:
    async with sf() as s, s.begin():
        user, _ = await users.get_or_create_user(s, tg_id, f"Игрок {tg_id}")
        await users.choose_side(s, user.id, side, random.Random(tg_id))
        return user.id


async def test_random_daily_weekly_and_mega_quests(session_factory):
    sf = session_factory
    uid = await player(sf, 9001)
    async with sf() as s, s.begin():
        view = await quests.view(s, uid, IN_SEASON)
        assert len(view.daily) == economy.DAILY_QUEST_COUNT
        assert len(view.weekly) == economy.WEEKLY_QUEST_COUNT
        assert len(view.mega) == len(economy.MEGA_QUESTS)
        again = await quests.view(s, uid, IN_SEASON)  # same set within a period
        assert [q.code for q in again.daily] == [q.code for q in view.daily]
        user = await s.get(User, uid)
        big = {
            m: 1000
            for m in (
                "matches",
                "wins",
                "goals",
                "shutouts",
                "big_wins",
                "ot_wins",
                "rival_wins",
                "trophies",
                "predictions",
                "correct_predictions",
                "upgrades",
                "packs",
                "friendly_matches",
                "friendly_wins",
            )
        }
        texts = await quests.track(s, user, IN_SEASON, big)
        plain = [q for q in [*view.daily, *view.weekly, *view.mega] if q.param is None]
        assert len(texts) == len(plain)  # player quests need their own player metrics
        assert await quests.track(s, user, IN_SEASON, big) == []  # paid once
    async with sf() as s, s.begin():
        tomorrow = await quests.view(s, uid, IN_SEASON + timedelta(days=1))
        assert all(q.completed_at is None for q in tomorrow.daily)
        assert (await s.scalar(select(Quest.id).where(Quest.user_id == uid))) is not None


async def test_event_milestones_and_fair_side_result(session_factory):
    sf = session_factory
    a = await player(sf, 9101, "NHL")
    b = await player(sf, 9102, "KHL")
    c = await player(sf, 9103, "KHL")
    async with sf() as s, s.begin():
        event = await s.get(GameEvent, "first_line_launch")
        # NHL: one player with 600; KHL: two players with 400 each (more total, less per player)
        for uid, side, pts in ((a, "NHL", 600), (b, "KHL", 400), (c, "KHL", 400)):
            s.add(
                EventPoints(
                    event_code=event.code, user_id=uid, side=side, points=pts, source_key=f"t{uid}"
                )
            )
        await s.flush()
        texts = await events.claim_milestones(s, await s.get(User, a), event)
        assert len(texts) == 2  # 200 and 600 points
        standings = await events.side_standings(s, event.code)
        assert standings["NHL"][2] > standings["KHL"][2]
        notes = await events.finish_event(s, event.ends_at + timedelta(minutes=1))
        assert {uid for uid, _ in notes} == {a, b, c}
        assert any("победила" in t for uid, t in notes if uid == a)
        assert await events.finish_event(s, event.ends_at + timedelta(minutes=2)) == []


async def test_player_and_friendly_quests(session_factory):
    sf = session_factory
    uid = await player(sf, 9201)
    async with sf() as s, s.begin():
        await quests.view(s, uid, IN_SEASON)
        tid, name, _ = (await quests._owned_players(s, uid))[0]
        await s.execute(delete(Quest).where(Quest.user_id == uid, Quest.code == "d_with"))
        s.add(
            Quest(
                user_id=uid,
                kind="daily",
                period=quests.periods(IN_SEASON)["daily"],
                code="d_with",
                metric="play_with",
                target=2,
                param=f"{tid}|{name}",
            )
        )
        await s.flush()
        q = await s.scalar(select(Quest).where(Quest.user_id == uid, Quest.code == "d_with"))
        assert quests.title(q) == f"Сыграй 2 матча с {name} в звене"
        user = await s.get(User, uid)
        await quests.track(s, user, IN_SEASON, {"play_with:other": 5})
        assert q.progress == 0
        texts = await quests.track(s, user, IN_SEASON, {f"play_with:{tid}": 1})
        texts += await quests.track(s, user, IN_SEASON, {f"play_with:{tid}": 1})
        assert any(name in t for t in texts)
    rng_sets = set()
    for day in range(10):  # player quests appear among daily quests over time
        async with sf() as s, s.begin():
            view = await quests.view(s, uid, IN_SEASON + timedelta(days=day))
            rng_sets |= {q.code for q in view.daily}
    assert rng_sets & {"d_with", "d_scorer", "d_friendly"}


async def test_quests_only_for_owned_cards_and_available_games(session_factory):
    sf = session_factory
    uid = await player(sf, 9301)
    async with sf() as s, s.begin():
        owned = {o[0] for o in await quests._owned_players(s, uid)}
        for day in range(15):  # no real games in the test DB -> no prediction quests
            view = await quests.view(s, uid, IN_SEASON + timedelta(days=day))
            for q in [*view.daily, *view.weekly]:
                assert q.metric not in quests.PREDICTION_METRICS
                if q.param:
                    assert q.param.split("|")[0] in owned
        tid = "default:NHL_EDMONTON_97_MCDAVID"  # not owned
        await s.execute(delete(Quest).where(Quest.user_id == uid, Quest.code == "d_with"))
        s.add(
            Quest(
                user_id=uid,
                kind="daily",
                period=quests.periods(IN_SEASON)["daily"],
                code="d_with",
                metric="play_with",
                target=3,
                progress=2,
                param=f"{tid}|Mcdavid",
            )
        )
        await s.flush()
        view = await quests.view(s, uid, IN_SEASON)
        assert all(not (q.param or "").startswith(tid) for q in view.daily)
