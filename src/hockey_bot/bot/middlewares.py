"""Middlewares: player loading, anti-spam for buttons, structured request logging."""

from __future__ import annotations

import logging
import time
from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hockey_bot.game.users import get_or_create_user

log = logging.getLogger("hockey_bot.requests")


class UserMiddleware(BaseMiddleware):
    """Loads or creates the player for every message and button press (private chats only)."""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        allowed_tg_ids: frozenset[int] | None = None,
    ) -> None:
        self.session_factory = session_factory
        self.allowed_tg_ids = allowed_tg_ids

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        from_user = getattr(event, "from_user", None)
        chat = getattr(event, "chat", None) or getattr(
            getattr(event, "message", None), "chat", None
        )
        if from_user is None or from_user.is_bot:
            return None
        if chat is not None and chat.type != "private":
            return None  # the game works only in private chats
        if self.allowed_tg_ids is not None and from_user.id not in self.allowed_tg_ids:
            text = "Сейчас идёт закрытое тестирование. Доступ пока ограничен."
            if isinstance(event, CallbackQuery):
                await event.answer(text, show_alert=True)
            elif isinstance(event, Message):
                await event.answer(text)
            return None
        async with self.session_factory() as session, session.begin():
            user, created = await get_or_create_user(session, from_user.id, from_user.first_name)
        if user.is_banned:
            if isinstance(event, CallbackQuery):
                await event.answer("Доступ ограничен.", show_alert=True)
            return None
        data["user"] = user
        data["user_created"] = created
        return await handler(event, data)


class ThrottleMiddleware(BaseMiddleware):
    """Ignores button presses that come faster than `interval` seconds from the same user."""

    def __init__(self, interval: float = 0.4) -> None:
        self.interval = interval
        self._last: dict[int, float] = {}

    async def __call__(self, handler, event: TelegramObject, data: dict[str, Any]) -> Any:
        if isinstance(event, CallbackQuery) and event.from_user:
            now = time.monotonic()
            last = self._last.get(event.from_user.id, 0.0)
            if now - last < self.interval:
                await event.answer("Подождите секунду.")
                return None
            self._last[event.from_user.id] = now
            if len(self._last) > 50_000:
                self._last.clear()
        return await handler(event, data)


class LoggingMiddleware(BaseMiddleware):
    """One structured line per handled update: type, internal user id, duration. No texts."""

    async def __call__(self, handler, event: TelegramObject, data: dict[str, Any]) -> Any:
        started = time.monotonic()
        try:
            return await handler(event, data)
        finally:
            user = data.get("user")
            kind = (
                "callback"
                if isinstance(event, CallbackQuery)
                else ("message" if isinstance(event, Message) else type(event).__name__)
            )
            handler_obj = data.get("handler")
            log.info(
                "update handled",
                extra={
                    "update_type": kind,
                    "user_id": getattr(user, "id", None),
                    "handler": getattr(getattr(handler_obj, "callback", None), "__name__", None),
                    "duration_ms": round((time.monotonic() - started) * 1000, 1),
                },
            )
