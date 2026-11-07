"""The welcome of our chat: everyone who joins gets a short greeting with a button into the bot.

An outer middleware next to the chat frames: it reacts only to the «new members» service message of
our chat (economy.SOCIAL_CARDS «chat»), never to bots joining. People joining together get one
greeting with all their names. To keep the chat clean the previous greeting is deleted when a new
one goes out, so at most one hangs in the chat. The message always goes on to the next middleware.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from html import escape
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message, TelegramObject

from hockey_bot.bot.chattop import chat_username
from hockey_bot.bot.texts import icon

log = logging.getLogger(__name__)
MAX_NAMES = 5  # more people at once: the first names and «и ещё N»


def welcome_text(people: list[tuple[int, str]], now: datetime | None = None) -> str:
    """The greeting: the newcomers by name (links to their profiles), what the game is, what to do."""
    links = [f'<a href="tg://user?id={uid}">{escape(name or "игрок")}</a>' for uid, name in people]
    shown = ", ".join(links[:MAX_NAMES])
    if len(links) > MAX_NAMES:
        shown += f" и ещё {len(links) - MAX_NAMES}"
    lines = [
        icon("play", "🏒") + f"<b>Привет, {shown}!</b>",
        "",
        "Это чат FACEOFF — хоккейных карточек НХЛ и КХЛ в Telegram. Собирайте звено из реальных "
        "игроков, играйте живые матчи с другими тренерами и выбирайте тактику по ходу игры.",
        "",
        icon("gift", "🎁") + "На старте — 6 карточек и 300 монет, а после первых трёх матчей "
        "бесплатный пак.",
    ]
    lines += _event_line(now or datetime.now(UTC))
    lines += ["", "Жмите «Играть» — матч займёт около минуты."]
    return "\n".join(lines)


def _event_line(now: datetime) -> list[str]:
    from hockey_bot.game import elite

    if elite.is_active(now):
        return [
            icon("event", "🚩") + "Сейчас идёт «Элита FACEOFF»: розовая ава — и карта Элиты сразу."
        ]
    return []


def welcome_kb(bot_username: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Играть в FACEOFF", url=f"https://t.me/{bot_username}")]
        ]
    )


class ChatWelcome(BaseMiddleware):
    def __init__(self, bot_username: str) -> None:
        self.username = bot_username
        self.last: dict[int, int] = {}  # chat -> the message id of the last greeting

    async def __call__(self, handler, event: TelegramObject, data: dict[str, Any]) -> Any:
        # only messages carry new_chat_members (the middleware sits on messages anyway)
        if (
            getattr(event, "new_chat_members", None)
            and (event.chat.username or "").lower() == chat_username()
        ):
            try:
                await self._greet(event)
            except Exception:
                log.warning("chat welcome failed", exc_info=True)
        return await handler(event, data)

    async def _greet(self, event: Message) -> None:
        people = [(u.id, u.first_name) for u in event.new_chat_members if not u.is_bot]
        if not people:
            return
        chat = event.chat.id
        previous = self.last.get(chat)
        sent = await event.answer(
            welcome_text(people),
            reply_markup=welcome_kb(self.username),
            disable_web_page_preview=True,
        )
        self.last[chat] = sent.message_id
        if previous:
            try:
                await event.bot.delete_message(chat, previous)
            except Exception:  # already deleted by an admin, or too old
                pass
