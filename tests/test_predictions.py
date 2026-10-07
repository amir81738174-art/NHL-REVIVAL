"""Prediction Pass, daily trophies and Team of the Week."""

from __future__ import annotations

import random
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from hockey_bot.db.models import Match, Pack, RewardGrant, User
from hockey_bot.game import economy, loot, predictions, totw, users
from hockey_bot.game.errors import GameError
from hockey_bot.game.realsources import RealGame, parse_flashscore, parse_nhl_schedule
from hockey_bot.game.rewards import daily_trophy

NOW = datetime(2026, 10, 5, 12, 0, tzinfo=UTC)


async def player(sf, tg_id: int, side: str = "NHL") -> int:
    async with sf() as s, s.begin():
        user, _ = await users.get_or_create_user(s, tg_id, f"Игрок {tg_id}")
        await users.choose_side(s, user.id, side, random.Random(tg_id))
        return user.id


def game(ext: str, start: datetime, status="scheduled", hs=None, as_=None, winner=None):
    return RealGame(
        "NHL", "nhl", ext, start, "BOS", "TOR", "Бостон", "Торонто", status, hs, as_, winner
    )


def test_parsers():
    data = {
        "gameWeek": [
            {
                "games": [
                    {
                        "id": 1,
                        "gameType": 2,
                        "gameState": "OFF",
                        "startTimeUTC": "2026-10-03T23:00:00Z",
                        "homeTeam": {"abbrev": "BUF", "score": 4},
                        "awayTeam": {"abbrev": "CHI", "score": 3},
                    },
                    {
                        "id": 2,
                        "gameType": 2,
                        "gameState": "FUT",
                        "startTimeUTC": "2026-10-06T23:00:00Z",
                        "homeTeam": {"abbrev": "TOR"},
                        "awayTeam": {"abbrev": "NSH"},
                    },
                ]
            }
        ]
    }
    done, future = parse_nhl_schedule(data)
    assert done.winner == "home" and done.home_name == "Баффало" and done.status == "finished"
    assert future.status == "scheduled" and future.winner is None
    html = (
        "cjs.initialFeeds['results'] = {\n data: `SA÷4¬~ZA÷KHL¬~AA÷abc¬AD÷1791045000¬AB÷3¬"
        "AS÷2¬WM÷SOC¬AE÷Sochi¬WN÷NOV¬AF÷Nizhny¬AG÷0¬AH÷6¬~AA÷bad¬AD÷x¬`"
    )
    (khl,) = parse_flashscore(html)
    assert khl.winner == "away" and khl.home_name == "Сочи" and khl.away_name == "Торпедо"


async def test_predictions_score_asymmetric_and_pass_levels(session_factory):
    sf = session_factory
    uid = await player(sf, 7001)
    games = [game(str(i), NOW + timedelta(hours=1 + i)) for i in range(8)]
    async with sf() as s, s.begin():
        await predictions.upsert_games(s, games, NOW)
        rows = await predictions.upcoming(s, uid, NOW)
        assert len(rows) == 8
        for m, _ in rows:
            await predictions.set_pick(s, uid, m.id, "home", NOW)
    # 6 correct, 2 wrong: 6*2 - 2*3 = 6 points -> no level yet
    finished = [
        game(str(i), NOW + timedelta(hours=1 + i), "finished", 3, 1, "home" if i < 6 else "away")
        for i in range(8)
    ]
    later = NOW + timedelta(days=1)
    async with sf() as s, s.begin():
        await predictions.upsert_games(s, finished, later)
        result = await predictions.settle(s, later)
    assert result[uid].correct == 6 and result[uid].wrong == 2
    assert result[uid].points == 6 * economy.PREDICTION_CORRECT + 2 * economy.PREDICTION_WRONG
    assert result[uid].rewards == []
    async with sf() as s, s.begin():  # settled once only
        assert await predictions.settle(s, later) == {}
        view = await predictions.pass_view(s, uid, later)
    assert view.points == 6 and view.level == 0 and view.next_points == 20
    # seven more correct games -> 20 points -> level 1 (coins)
    more = [game(f"m{i}", later + timedelta(hours=1)) for i in range(7)]
    async with sf() as s, s.begin():
        await predictions.upsert_games(s, more, later)
        for m, _ in await predictions.upcoming(s, uid, later):
            await predictions.set_pick(s, uid, m.id, "away", later)
        done = [
            game(f"m{i}", later + timedelta(hours=1), "finished", 1, 2, "away") for i in range(7)
        ]
        await predictions.upsert_games(s, done, later + timedelta(hours=5))
        res = await predictions.settle(s, later + timedelta(hours=5))
        coins = (await s.get(User, uid)).coins
    assert res[uid].rewards and coins >= economy.STARTING_COINS + economy.PASS_LEVELS[0][2]


async def test_pick_closed_after_start_and_manual_result(session_factory):
    sf = session_factory
    uid = await player(sf, 7101)
    async with sf() as s, s.begin():
        await predictions.upsert_games(s, [game("x", NOW + timedelta(minutes=5))], NOW)
        (m, _), *_ = await predictions.upcoming(s, uid, NOW)
        await predictions.set_pick(s, uid, m.id, "away", NOW)
    async with sf() as s, s.begin():
        try:
            await predictions.set_pick(s, uid, m.id, "home", NOW + timedelta(minutes=6))
            raise AssertionError("pick after start must fail")
        except GameError:
            pass
    async with sf() as s, s.begin():
        await predictions.set_result(s, m.id, 2, 3, NOW + timedelta(hours=3))
        # a later feed refresh must not overwrite the admin result
        await predictions.upsert_games(
            s, [game("x", NOW, "finished", 5, 0, "home")], NOW + timedelta(hours=4)
        )
        res = await predictions.settle(s, NOW + timedelta(hours=4))
    assert res[uid].correct == 1


async def test_daily_trophies_first_six_wins(session_factory):
    sf = session_factory
    uid = await player(sf, 7201)
    got = []
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        for i in range(economy.TROPHIES_PER_DAY + 2):
            s.add(RewardGrant(user_id=uid, source_key=f"match:{9000 + i}", payload={"won": True}))
            await s.flush()
            got.append(await daily_trophy(s, user, datetime.now(UTC), random.Random(i)))
    assert all(got[: economy.TROPHIES_PER_DAY]) and not any(got[economy.TROPHIES_PER_DAY :])
    assert [t["number"] for t in got if t] == list(range(1, economy.TROPHIES_PER_DAY + 1))


async def test_special_collections_are_obtainable(session_factory):
    sf = session_factory
    uid = await player(sf, 7301, "KHL")
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        from .picks import take_all

        for i, col in enumerate(("first_line", "totw", "prediction_pass")):
            reward = await loot.grant(s, user, "card", col, f"test:{i}")
            assert reward and reward.kind == "pack" and "на выбор" in reward.text
        got = await take_all(s, uid)
        assert [c.collection for c in got] == ["first_line", "totw", "prediction_pass"]
        assert got[0].league == "KHL"  # First Line of the player's own league
        pack = await loot.grant(s, user, "pack", "single", "test:p")
        assert pack and await s.scalar(select(Pack).where(Pack.source_key == "test:p"))
        assert await loot.grant(s, user, "pack", "single", "test:p") is None  # idempotent
    # trophies are a fixed ladder: the same win number always gives the same trophy
    assert [loot.trophy(n) for n in range(1, 9)] == list(economy.TROPHY_LADDER)
    assert loot.trophy(99) == economy.TROPHY_LADDER[-1]


async def test_team_of_the_week_awards_top_players_once(session_factory):
    sf = session_factory
    a = await player(sf, 7401)
    b = await player(sf, 7402)
    monday = totw.week_start(NOW)
    finished = monday - timedelta(days=2)
    async with sf() as s, s.begin():
        for i in range(economy.TOTW_MIN_WINS):
            s.add(
                Match(
                    home_user_id=a,
                    away_user_id=b,
                    mode="ranked",
                    status="finished",
                    phase="done",
                    winner_user_id=a,
                    finished_at=finished,
                    seed=i,
                    engine_version="test",
                    phase_deadline=finished,
                    home_chat_id=1,
                    away_chat_id=2,
                    state={},
                    home_lineup=[],
                    away_lineup=[],
                )
            )
    async with sf() as s, s.begin():
        awarded = await totw.award_past_week(s, NOW, random.Random(3))
        again = await totw.award_past_week(s, NOW, random.Random(3))
    assert [x[0] for x in awarded] == [a] and again == []
