from datetime import UTC, datetime
from unittest.mock import AsyncMock, Mock

import pytest
from aiogram import Bot
from aiogram.types import CallbackQuery, Chat, Message, User

from hockey_bot.bot.middlewares import UserMiddleware
from hockey_bot.config import load_settings


@pytest.mark.parametrize("callback", [False, True])
async def test_rejected_before_database_access(callback, monkeypatch):
    bot = Bot("123456:TEST")
    sender = User(id=99, is_bot=False, first_name="Test")
    message = Message(
        message_id=1,
        date=datetime.now(UTC),
        chat=Chat(id=99, type="private"),
        from_user=sender,
        text="/start",
    ).as_(bot)
    event = (
        CallbackQuery(id="x", from_user=sender, message=message, chat_instance="x").as_(bot)
        if callback
        else message
    )
    request = AsyncMock(return_value=True)
    monkeypatch.setattr(bot.session, "make_request", request)
    database, handler = Mock(), AsyncMock()
    await UserMiddleware(database, frozenset({1, 2, 3, 4}))(handler, event, {})
    database.assert_not_called()
    handler.assert_not_called()
    assert request.call_count == 1
    await bot.session.close()


def test_access_configuration(monkeypatch):
    monkeypatch.delenv("ADMIN_IDS", raising=False)
    monkeypatch.setenv("ALLOWED_TG_IDS", "1,2")
    monkeypatch.delenv("LAUNCH_AT", raising=False)
    assert load_settings().allowed_tg_ids == frozenset({1, 2})
    assert load_settings().launch_at is None
    monkeypatch.setenv("LAUNCH_AT", "2030-01-01T00:00:00+00:00")
    assert load_settings().allowed_tg_ids == frozenset({1, 2})
    monkeypatch.setenv("LAUNCH_AT", "off")
    assert load_settings().launch_at is None
    monkeypatch.delenv("ALLOWED_TG_IDS", raising=False)
    assert load_settings().allowed_tg_ids is None
    monkeypatch.setenv("ALLOWED_TG_IDS", "1,2;3,4")
    assert load_settings().allowed_tg_ids == frozenset({1, 2, 3, 4})
    monkeypatch.setenv("ALLOWED_TG_IDS", "")
    assert load_settings().allowed_tg_ids == frozenset()
    monkeypatch.setenv("ALLOWED_TG_IDS", "invalid")
    with pytest.raises(ValueError):
        load_settings()
