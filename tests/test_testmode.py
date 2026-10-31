"""Test mode of the test bot: never in production, season 2 now, the tester commands."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from hockey_bot.config import load_settings
from hockey_bot.game import economy, nhlpass, testmode


def test_never_in_production(monkeypatch):
    monkeypatch.setenv("TEST_MODE", "1")
    monkeypatch.setenv("APP_ENV", "production")
    assert not load_settings().test_mode
    monkeypatch.setenv("APP_ENV", "staging")
    monkeypatch.setenv("TEST_SEASON_START", "2026-10-31T12:00:00+00:00")
    settings = load_settings()
    assert settings.test_mode and settings.test_season_start.hour == 12
    monkeypatch.delenv("TEST_MODE")
    assert not load_settings().test_mode


def test_apply_moves_season_two_and_mutes_posts(monkeypatch):
    monkeypatch.setattr(economy, "NHL_PASS_SEASONS", economy.NHL_PASS_SEASONS)
    monkeypatch.setattr(economy, "SOCIAL_CARDS", economy.SOCIAL_CARDS)
    now = datetime(2026, 10, 31, 12, 30, tzinfo=UTC)
    testmode.apply(now)
    season = nhlpass.season_at(now + timedelta(minutes=1))
    assert season.code == "s2" and season.ends_at == now + timedelta(days=28)
    assert nhlpass.season_at(now - timedelta(minutes=1)).code == "s1"
    from hockey_bot.bot.community_sync import targets

    assert targets() == []  # nothing goes to our real chat and channel


@pytest.mark.db
async def test_tester_commands_through_the_bot(session_factory, monkeypatch):
    from .test_e2e_bot import make_world, onboard

    monkeypatch.setattr(economy, "NHL_PASS_SEASONS", economy.NHL_PASS_SEASONS)
    monkeypatch.setattr(economy, "SOCIAL_CARDS", economy.SOCIAL_CARDS)
    testmode.apply(datetime.now(UTC) - timedelta(hours=1))
    tg, bot, dp, runner, settings = await make_world(session_factory, test_mode=True)
    try:
        anna = await onboard(tg, dp, bot, 9981, "Анна", "Играть за НХЛ")
        await anna.send("/test")
        assert "Вальхалла" in tg.last(9981).text
        await anna.send("/t_xp 4000")
        assert "уровень 10" in tg.last(9981).text
        await anna.send("/t_pass")
        assert "Pass+ открыт" in tg.last(9981).text
        await anna.send("/t_runes 1000")
        assert "Руны: 1000" in tg.last(9981).text
        await anna.send("/pass")
        assert "Сезон 2" in tg.last(9981).text
        await anna.press_button("Забрать", tg.last(9981))
        await anna.press_button("Кузня", tg.last(9981))
        assert "Руны: <b>" in tg.last(9981).text or "Руны:" in tg.last(9981).text
        await anna.send("/t_level 35")
        assert "Уровень 35" in tg.last(9981).text
        await anna.send("/t_level 3")
        assert "только поднять" in tg.last(9981).text
        await anna.send("/t_reset")
        assert "заново" in tg.last(9981).text
        await anna.send("/t_boost")
        assert "+10 уровней" in tg.last(9981).text
        await anna.send("/t_xp abc")
        assert "Нужно число" in tg.last(9981).text
    finally:
        await runner.stop()
