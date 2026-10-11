"""One-time post: every player once, resumable, the picture is uploaded once."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from hockey_bot.bot import announce
from hockey_bot.bot.community_sync import targets

from .test_game_services import new_player

pytestmark = pytest.mark.db


class FakeBot:
    def __init__(self):
        self.sent = []

    async def send_photo(self, chat_id, photo, caption, reply_markup, parse_mode=None):
        self.sent.append((chat_id, photo))
        return SimpleNamespace(photo=[SimpleNamespace(file_id="FILE")])


async def test_post_once(session_factory):
    for i in range(3):
        await new_player(session_factory, 7500 + i)
    bot = FakeBot()
    sent, failed = await announce.send_post(bot, session_factory, announce.POSTS[0])
    assert sent == 3 and failed == 0
    assert [p for _, p in bot.sent][1:] == ["FILE", "FILE"]
    assert await announce.send_post(bot, session_factory, announce.POSTS[0]) == (0, 0)


async def test_salavat_posts_go_to_chat_channel_and_players_five_minutes_apart(
    session_factory, monkeypatch
):
    sf = session_factory
    await new_player(sf, 7510)
    event, bundle = (p for p in announce.POSTS if p.code.startswith("salavat_"))
    bot = FakeBot()
    # the bundle never goes out before the event post
    assert await announce.send_post(bot, sf, bundle) == (0, 0) and bot.sent == []
    await announce.send_post(bot, sf, event)
    public = [chat for chat, _ in bot.sent if isinstance(chat, str)]
    assert public == targets()  # our chat and our channel, once
    waits = []

    async def fake_sleep(seconds):
        waits.append(seconds)

    monkeypatch.setattr(announce.asyncio, "sleep", fake_sleep)
    bot.sent.clear()
    await announce.send_post(bot, sf, bundle)
    assert waits and 290 < waits[0] <= 300  # five minutes after the event post started
    assert [c for c, _ in bot.sent if isinstance(c, str)] == targets()
    # a restart sends nothing twice
    bot.sent.clear()
    await announce.send_post(bot, sf, event)
    await announce.send_post(bot, sf, bundle)
    assert bot.sent == []
    started = await announce._started(sf, "salavat_event", mark=False)
    assert datetime.now(UTC) - started < timedelta(minutes=1)
