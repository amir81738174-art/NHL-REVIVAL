"""Steampunk posts with guide videos, the early access sold by the seller, the main menu button."""

from __future__ import annotations

import re
from datetime import datetime, timedelta
from urllib.parse import unquote

from hockey_bot.bot import announce, keyboards
from hockey_bot.game import economy, shop, steampunk
from hockey_bot.paths import project_root


def _post(code: str) -> announce.Post:
    return next(p for p in announce.POSTS if p.code == code)


def test_both_posts_carry_a_video_and_go_everywhere():
    for code, at in (
        ("sp_bundle", economy.SP_BUNDLE_POST_AT),
        ("sp_start", economy.SP_START_POST_AT),
    ):
        post = _post(code)
        assert post.video and (project_root() / "data" / post.video).is_file()
        assert post.dm and post.public_buttons is not None and not post.channel_only
        assert post.at == at and post.until and post.at < post.until
        text = post.text()
        assert "видео" in text
        assert len(re.sub(r"<[^>]+>", "", text)) <= 1024  # a video caption
        bare = re.sub(r"<tg-emoji[^>]*>.*?</tg-emoji>", "", text)
        assert not re.findall(r"[\U0001F000-\U0001FAFF☀-➿]", bare)  # premium emoji only
    assert steampunk.bundle_state(datetime.fromisoformat(economy.SP_BUNDLE_POST_AT)) == "on"
    assert steampunk.is_active(datetime.fromisoformat(economy.SP_START_POST_AT))


def test_timed_posts_stay_in_time_order():
    """run() sends the posts one by one and a timed post waits: a later one must not block."""
    times = [p.at for p in announce.POSTS if p.at]
    assert times == sorted(times)


def test_early_access_is_sold_by_the_seller(monkeypatch):
    monkeypatch.setattr(economy, "PAYMENTS_ON", False)
    when = datetime.fromisoformat(economy.SP_BUNDLE_SALE[0]) + timedelta(hours=12)
    assert "sp_bundle" in [o.code for o in shop.offers(when)]
    buy = keyboards.offer("sp_bundle").inline_keyboard[0][0]
    assert buy.url.startswith(f"https://t.me/{economy.BS_BUNDLE_SELLER}?text=")
    assert "Ранний доступ" in unquote(buy.url.split("text=")[1])
    assert "offer_sp_bundle" in str(keyboards.steampunk(False, "on"))
    post_buttons = _post("sp_bundle").dm_buttons("nhlplay_bot")
    assert post_buttons[0].url == buy.url
    from hockey_bot.bot.handlers import admin as admin_handlers

    router = admin_handlers.build_giver_router()
    commands = {c for h in router.message.handlers for f in h.filters for c in f.callback.commands}
    assert "sp_bundle" in commands  # the seller gives it himself


def test_steampunk_is_the_main_event_while_it_runs():
    during = datetime.fromisoformat(economy.SP_START) + timedelta(days=3)
    assert keyboards._event_buttons(during)[0].text == "Стимпанк"
