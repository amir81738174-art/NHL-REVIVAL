"""Rewards wait for «Забрать»: career road, match-end notice, seasonal screen dressing."""

from __future__ import annotations

import random
from io import BytesIO

from PIL import Image

from hockey_bot.bot import keyboards, rendering, texts
from hockey_bot.db.models import User
from hockey_bot.game import career, economy, users


async def test_career_steps_wait_for_claim(session_factory):
    sf = session_factory
    async with sf() as s, s.begin():
        user, _ = await users.get_or_create_user(s, 7701, "Игрок")
        await users.choose_side(s, user.id, "NHL", random.Random(1))
        first, second = economy.CAREER_STEPS[0][0], economy.CAREER_STEPS[1][0]
        user.career_points = second
        assert len(career.notices(0, second)) == 2
        assert career.notices(second, second) == []
        assert await career.pending(s, user) == [first, second]
        coins = user.coins
        got = await career.claim(s, user)
        assert got and await career.pending(s, user) == []
        assert await career.claim(s, user) == []
        view = await career.view(s, await s.get(User, user.id))
        assert view.pending == 0
        assert user.coins >= coins


def test_claim_buttons_and_notice():
    markup = keyboards.after_match(["pass", "ach"])
    first = markup.inline_keyboard[0]
    assert [b.callback_data for b in first] == ["m:pass", "m:ach"]
    assert len(keyboards.after_match().inline_keyboard) == 1
    text = texts.claims_notice(["career"])
    assert "Путь в Зал славы" in text and "Забрать" in text
    assert "Забрать награды · 3" in str(keyboards.nhl_pass(True, 3))
    assert "Забрать" not in str(keyboards.career(0))


def test_theme_dressing_only_for_its_owner(monkeypatch):
    plain = rendering.render_summary("Профиль\nРейтинг: 1000")
    for code in ("halloween", "steampunk"):
        monkeypatch.setattr(rendering, "THEME_OVERRIDE", code)
        dressed = rendering.render_summary("Профиль\nРейтинг: 1000")
        with Image.open(BytesIO(plain)) as a, Image.open(BytesIO(dressed)) as b:
            assert b.width == a.width and b.height == a.height + 150
    boss = rendering.render_hw_boss("Босс: Король Тумана · команда OVR 80")
    with Image.open(BytesIO(boss)) as c:
        assert c.height == 1000  # the event's own screens stay as they are
    monkeypatch.setattr(rendering, "THEME_OVERRIDE", None)
    assert rendering.theme() is None  # nobody gets a theme by date any more
    token = rendering.CURRENT_THEME.set("steampunk")
    try:
        assert rendering.theme() == "steampunk"
    finally:
        rendering.CURRENT_THEME.reset(token)
