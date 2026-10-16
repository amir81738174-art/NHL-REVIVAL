"""Admin /stats: the day report counts players, matches and coins of the window only."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import update

from hockey_bot.bot import texts
from hockey_bot.bot.rendering import render_summary
from hockey_bot.db.models import User
from hockey_bot.game import stats
from hockey_bot.game.matches import create_match
from hockey_bot.game.rewards import day_start

from .fake_telegram import FakePlayer
from .test_e2e_bot import ADMIN_TG, make_world
from .test_game_services import TIMING, new_player, play_match_to_end

pytestmark = pytest.mark.db


async def test_day_report_counts_only_the_window(session_factory):
    sf = session_factory
    a, b = await new_player(sf, 9101), await new_player(sf, 9102, "KHL")
    old = await new_player(sf, 9103)
    now = datetime.now(UTC)
    async with sf() as s, s.begin():
        await s.execute(
            update(User)
            .where(User.id == old)
            .values(created_at=now - timedelta(days=3), last_seen_at=now - timedelta(days=3))
        )
        match = await create_match(s, a, b, "ranked", TIMING, now)
    await play_match_to_end(sf, match.id, now)
    async with sf() as s:
        report = await stats.day_report(s, day_start(now))
    assert report.players == 3 and report.new == 2 and report.active == 2
    assert report.played == 2 and report.matches == {"ranked": 1}
    assert report.coins_in > 0  # starter coins and match coins
    text = texts.admin_stats_text(report, 1)
    assert "Статистика · сегодня" in text and "Матчей: 1 (рейтинг 1)" in text
    assert render_summary(text, "admin_stats")[:2] == b"\xff\xd8"


async def test_stats_command_is_for_admins_only(session_factory):
    tg, bot, dp, runner, settings = await make_world(session_factory)
    try:
        admin = FakePlayer(tg, dp, bot, ADMIN_TG, "Админ")
        await admin.send("/stats 7")
        shown = tg.last(ADMIN_TG)
        assert shown.photo and "Статистика · за 7 дн." in shown.text
        player = FakePlayer(tg, dp, bot, 9201, "Игрок")
        await player.send("/stats")
        assert "Статистика" not in tg.last(9201).text
    finally:
        await runner.stop()
