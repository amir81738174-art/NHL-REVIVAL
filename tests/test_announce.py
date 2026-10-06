"""One-time post: every player once, resumable, the picture is uploaded once."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from hockey_bot.bot import announce

from .test_game_services import new_player

pytestmark = pytest.mark.db


class FakeBot:
    def __init__(self):
        self.sent = []

    async def send_photo(self, chat_id, photo, caption, reply_markup):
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
