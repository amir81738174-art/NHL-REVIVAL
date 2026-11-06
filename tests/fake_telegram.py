"""In-memory Telegram for end-to-end tests: real aiogram handlers, no network.

`FakeTelegram` plays the Bot API server: it records every request, keeps the last state of
every message (so edits are visible) and lets simulated players press inline buttons.
"""

from __future__ import annotations

import asyncio
import html
import itertools
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from aiogram import Bot, Dispatcher
from aiogram.client.session.base import BaseSession
from aiogram.methods import (
    AnswerCallbackQuery,
    DeleteMessage,
    EditMessageCaption,
    EditMessageMedia,
    EditMessageReplyMarkup,
    EditMessageText,
    GetMe,
    SendDocument,
    SendMessage,
    SendPhoto,
    TelegramMethod,
)
from aiogram.types import Chat, InlineKeyboardMarkup, Message, Update, User

BOT_USER = User(id=42, is_bot=True, first_name="HockeyBot", username="hockey_test_bot")


def plain(text: str) -> str:
    """What a Telegram client shows for an HTML message (tags removed, entities decoded)."""
    return html.unescape(re.sub(r"<[^>]+>", "", text or ""))


@dataclass
class StoredMessage:
    chat_id: int
    message_id: int
    text: str
    markup: InlineKeyboardMarkup | None
    history: list[str] = field(default_factory=list)  # all versions (sent + edits)

    photo: bool = False

    def buttons(self) -> list[tuple[str, str]]:
        if not self.markup:
            return []
        return [
            (b.text, b.callback_data)
            for row in self.markup.inline_keyboard
            for b in row
            if b.callback_data
        ]

    def find_button(self, startswith: str) -> str | None:
        for text, data in self.buttons():
            if data.startswith(startswith) or text.startswith(startswith):
                return data
        return None


class FakeSession(BaseSession):
    def __init__(self, server: FakeTelegram) -> None:
        super().__init__()
        self.server = server

    async def close(self) -> None:
        return None

    async def stream_content(self, *args, **kwargs):  # pragma: no cover
        raise NotImplementedError

    async def make_request(
        self, bot: Bot, method: TelegramMethod, timeout: int | None = None
    ) -> Any:
        return self.server.handle(method)


class FakeTelegram:
    def __init__(self) -> None:
        self.requests: list[TelegramMethod] = []
        self.messages: dict[tuple[int, int], StoredMessage] = {}
        self.callback_answers: list[tuple[str, str | None]] = []
        self._ids = itertools.count(100)
        self._updates = itertools.count(1)
        self.documents: list[SendDocument] = []

    # --- Bot API emulation --------------------------------------------------------------------
    def handle(self, method: TelegramMethod) -> Any:
        self.requests.append(method)
        if isinstance(method, GetMe):
            return BOT_USER
        if isinstance(method, SendMessage):
            mid = next(self._ids)
            stored = StoredMessage(method.chat_id, mid, plain(method.text), method.reply_markup)
            stored.history.append(stored.text)
            self.messages[(method.chat_id, mid)] = stored
            return self._message(stored)
        if isinstance(method, SendPhoto):
            mid = next(self._ids)
            stored = StoredMessage(
                method.chat_id, mid, plain(method.caption), method.reply_markup, photo=True
            )
            stored.history.append(stored.text)
            self.messages[(method.chat_id, mid)] = stored
            return self._message(stored)
        if isinstance(method, (EditMessageMedia, EditMessageCaption, EditMessageReplyMarkup)):
            stored = self.messages[(method.chat_id, method.message_id)]
            if isinstance(method, EditMessageMedia):
                stored.text = plain(method.media.caption)
                stored.photo = True
            elif isinstance(method, EditMessageCaption):
                stored.text = plain(method.caption)
            stored.markup = method.reply_markup
            stored.history.append(stored.text)
            return self._message(stored)
        if isinstance(method, DeleteMessage):
            self.messages.pop((method.chat_id, method.message_id), None)
            return True
        if isinstance(method, SendDocument):
            self.documents.append(method)
            mid = next(self._ids)
            return Message(
                message_id=mid, date=datetime.now(UTC), chat=Chat(id=method.chat_id, type="private")
            )
        if isinstance(method, EditMessageText):
            stored = self.messages[(method.chat_id, method.message_id)]
            stored.text = plain(method.text)
            stored.markup = method.reply_markup
            stored.history.append(stored.text)
            return self._message(stored)
        if isinstance(method, AnswerCallbackQuery):
            self.callback_answers.append((method.callback_query_id, method.text))
            return True
        return True  # setMyCommands, deleteWebhook, ...

    @staticmethod
    def _message(stored: StoredMessage) -> Message:
        return Message(
            message_id=stored.message_id,
            date=datetime.now(UTC),
            chat=Chat(id=stored.chat_id, type="private"),
            from_user=BOT_USER,
            text=None if stored.photo else stored.text,
            caption=stored.text if stored.photo else None,
            photo=[
                {
                    "file_id": "fake-photo",
                    "file_unique_id": "fake-photo",
                    "width": 900,
                    "height": 1200,
                }
            ]
            if stored.photo
            else None,
            # a ForceReply is not echoed back by Telegram either
            reply_markup=stored.markup if isinstance(stored.markup, InlineKeyboardMarkup) else None,
        )

    # --- helpers for tests --------------------------------------------------------------------
    def chat(self, chat_id: int) -> list[StoredMessage]:
        return [m for (cid, _), m in sorted(self.messages.items()) if cid == chat_id]

    def last(self, chat_id: int) -> StoredMessage:
        return self.chat(chat_id)[-1]

    def board(self, chat_id: int) -> StoredMessage | None:
        boards = [m for m in self.chat(chat_id) if m.text.startswith("Матч #")]
        return boards[-1] if boards else None


@dataclass
class FakePlayer:
    tg: FakeTelegram
    dp: Dispatcher
    bot: Bot
    user_id: int
    first_name: str

    def _user(self) -> dict:
        return {"id": self.user_id, "is_bot": False, "first_name": self.first_name}

    async def send(self, text: str, reply_to: StoredMessage | None = None) -> None:
        update = {
            "update_id": next(self.tg._updates),
            "message": {
                "message_id": next(self.tg._ids),
                "date": int(datetime.now(UTC).timestamp()),
                "chat": {"id": self.user_id, "type": "private"},
                "from": self._user(),
                "text": text,
                "entities": [{"type": "bot_command", "offset": 0, "length": len(text.split()[0])}]
                if text.startswith("/")
                else None,
                "reply_to_message": {
                    "message_id": reply_to.message_id,
                    "date": int(datetime.now(UTC).timestamp()),
                    "chat": {"id": reply_to.chat_id, "type": "private"},
                    "from": BOT_USER.model_dump(),
                    "text": reply_to.text,
                }
                if reply_to
                else None,
            },
        }
        await self.dp.feed_update(
            self.bot, Update.model_validate(update, context={"bot": self.bot})
        )

    async def press(self, message: StoredMessage, callback_data: str) -> str | None:
        qid = str(next(self.tg._updates))
        update = {
            "update_id": next(self.tg._updates),
            "callback_query": {
                "id": qid,
                "from": self._user(),
                "chat_instance": "ci",
                "data": callback_data,
                "message": {
                    "message_id": message.message_id,
                    "date": int(datetime.now(UTC).timestamp()),
                    "chat": {"id": message.chat_id, "type": "private"},
                    "from": BOT_USER.model_dump(),
                    "text": None if message.photo else message.text,
                    "caption": message.text if message.photo else None,
                    "photo": [
                        {
                            "file_id": "fake-photo",
                            "file_unique_id": "fake-photo",
                            "width": 900,
                            "height": 1200,
                        }
                    ]
                    if message.photo
                    else None,
                    "reply_markup": message.markup.model_dump() if message.markup else None,
                },
            },
        }
        await self.dp.feed_update(
            self.bot, Update.model_validate(update, context={"bot": self.bot})
        )
        await asyncio.sleep(0)
        answers = [text for cid, text in self.tg.callback_answers if cid == qid]
        return answers[-1] if answers else None

    async def press_button(
        self, startswith: str, message: StoredMessage | None = None
    ) -> str | None:
        message = message or self.tg.last(self.user_id)
        data = message.find_button(startswith)
        assert data, f"button {startswith!r} not found in {message.buttons()}"
        return await self.press(message, data)
