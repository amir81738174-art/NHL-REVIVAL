from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram import Bot
from aiogram.types import Message, Update

from hockey_bot import lobby


@pytest.mark.asyncio
async def test_lobby_without_catalog(monkeypatch):
    profile = SimpleNamespace(id=7, display_name="Игрок", coins=0)
    register = AsyncMock(return_value=(profile, False))
    monkeypatch.setattr(lobby, "get_or_create_user", register)
    sessions = MagicMock()
    sessions.return_value.__aenter__.return_value = MagicMock()
    dp = lobby.build_lobby(sessions, frozenset({1}), "FACEOFF")
    answer, photo = AsyncMock(), AsyncMock()
    monkeypatch.setattr(Message, "answer", answer)
    monkeypatch.setattr(Message, "answer_photo", photo)
    async with Bot("123456:offline") as bot:

        async def send(uid, text):
            message = {
                "message_id": 1,
                "date": 1,
                "text": text,
                "chat": {"id": uid, "type": "private"},
                "from": {"id": uid, "is_bot": False, "first_name": "Игрок"},
            }
            await dp.feed_update(
                bot, Update.model_validate({"update_id": 1, "message": message})
            )

        await send(2, "/start")
        register.assert_not_awaited()
        assert "закрытая" in answer.await_args.args[0]
        await send(1, "/start")
        assert photo.await_args.args[0].data.startswith(b"\xff\xd8")
        await send(1, lobby.PROFILE)
        assert "№7" in answer.await_args.args[0]
        await send(1, "/status")
        assert "Матчи пока закрыты" in answer.await_args.args[0]
        await send(1, "/start")
        assert photo.await_count == 2
