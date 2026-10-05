"""Human check in the chat: the prompt with the Mini App button and the gate that lets a flagged
player do nothing else — his messages are deleted and buttons only remind about the check."""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject

from hockey_bot.bot import keyboards
from hockey_bot.db.models import User
from hockey_bot.game import antibot

log = logging.getLogger(__name__)

PROMPT = (
    "🏒 <b>Проверка: ты не бот?</b>\n\n"
    "Мы иногда просим игроков пройти короткую проверку — так мы защищаем рейтинг и награды "
    "от автокликеров. Пока проверка не пройдена, бот ничего другого не принимает.\n\n"
    "Открой проверку и проведи шайбу мимо защитника в ворота. Это займёт пару секунд."
)
REMIND = "Сначала пройди проверку — кнопка «Пройти проверку» в сообщении выше."


async def send_prompt(bot, sf, settings, user: User, force: bool = False) -> bool:
    """Send the check (a fresh one if none is live). False when checks are off."""
    now = datetime.now(UTC)
    async with sf() as session, session.begin():
        fresh = await session.get(User, user.id)
        if not settings.public_url:
            fresh.check_passed_at = now  # nowhere to host the check: let the player play
            return False
        live = await antibot.live_check(session, user.id, now)
        if live is not None and not force:
            return True  # the prompt is already in the chat
        check = live or await antibot.new_check(session, user.id, now)
    url = f"{settings.public_url.rstrip('/')}/check?t={check.token}"
    await bot.send_message(user.tg_id, PROMPT, reply_markup=keyboards.human_check(url))
    return True


class CheckGate(BaseMiddleware):
    """While a check is pending (or matches are blocked) nothing else works."""

    def __init__(self, admin_ids: frozenset[int]) -> None:
        self.admin_ids = admin_ids

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user: User | None = data.get("user")
        settings = data.get("settings")
        if (
            user is None
            or user.tg_id in self.admin_ids
            or settings is None
            or not settings.public_url
        ):
            return await handler(event, data)
        now = datetime.now(UTC)
        until = antibot.blocked_until(user, now)
        if until is None and not antibot.needs_check(user):
            return await handler(event, data)
        if isinstance(event, CallbackQuery) and (event.data or "").startswith("t:"):
            return await handler(event, data)  # a match already running is played to the end
        bot, sf = data["bot"], data["sf"]
        if isinstance(event, Message):
            try:
                await event.delete()
            except Exception:
                log.info("could not delete a message of a checked player")
        if until is not None:
            text = antibot.block_text(until)
            if isinstance(event, CallbackQuery):
                await event.answer(text[:190], show_alert=True)
            return None
        sent = await send_prompt(bot, sf, settings, user)
        if not sent:
            return await handler(event, data)
        if isinstance(event, CallbackQuery):
            await event.answer(REMIND, show_alert=True)
        return None
