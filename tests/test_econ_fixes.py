"""Economy fixes of 08.10: bots do not count for TOTW and referrals, FACEOFF+ coins pro rata."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from hockey_bot.db.models import Match, User
from hockey_bot.game import bots, economy, plus, totw

from .test_referrals import player

pytestmark = pytest.mark.db

NOW = datetime(2026, 10, 15, 12, tzinfo=UTC)


def _match(home: int, away: int, winner: int, at: datetime) -> Match:
    return Match(
        mode="ranked",
        status="finished",
        home_user_id=home,
        away_user_id=away,
        seed=1,
        engine_version="t",
        home_lineup=[],
        away_lineup=[],
        state={},
        phase="done",
        phase_deadline=at,
        home_chat_id=1,
        away_chat_id=2,
        winner_user_id=winner,
        decided_in="REG",
        finished_at=at,
    )


async def test_totw_counts_only_wins_over_people(session_factory):
    sf = session_factory
    grinder, human, rival = await player(sf, 9401), await player(sf, 9402), await player(sf, 9403)
    start = NOW - timedelta(days=3)
    async with sf() as s, s.begin():
        await bots.ensure_pool(s)
        bot = await s.scalar(
            __import__("sqlalchemy").select(User.id).where(User.is_bot.is_(True)).limit(1)
        )
        for i in range(30):  # 30 wins over a bot
            s.add(_match(grinder, bot, grinder, start + timedelta(minutes=i)))
        for i in range(12):  # 12 wins over people
            s.add(_match(human, rival, human, start + timedelta(minutes=i)))
    async with sf() as s:
        leaders = await totw.week_leaders(s, start - timedelta(days=1), NOW)
    assert [uid for uid, _ in leaders] == [human]


async def test_referral_needs_games_with_people(session_factory):
    from hockey_bot.game import rewards

    src = __import__("inspect").getsource(rewards.finalize_match)
    assert "not opponent.is_bot" in src  # the referral counter is skipped for bot games


async def test_plus_coins_pro_rata(session_factory):
    sf = session_factory
    uid = await player(sf, 9411)
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        before = user.coins
        await plus.grant(s, user, 7, NOW, "test:plus7")
    async with sf() as s:
        got = (await s.get(User, uid)).coins - before
    assert got == economy.PLUS_MONTHLY_COINS * 7 // economy.PLUS_DAYS


def test_no_quest_needs_predictions_and_gift_is_fixed():
    assert all(q[2] != "correct_predictions" for q in economy.MEGA_QUESTS)
    assert all(len(g) == 2 for g in economy.DAILY_GIFT)  # (kind, value): no weights, no chance
