"""FACEOFF frames in group chats (game/chatframes.py): the photo in the frame and sticker packs.

An outer middleware placed before the chat counter, so it sees group messages and the presses of
its own button, which the game middlewares drop outside the private chat:

* a photo (or an image file) with the bot's @mention in its caption, or a text with the mention in
  reply to a photo — the frame with that text, answered in the chat with «В мой стикерпак»;
* «/newpack Название» in reply to a frame — a new sticker pack «Название (@bot)» of the person
  who wrote it, with that frame as its first sticker; it becomes the current pack;
* the button «В мой стикерпак» — the frame goes to the current pack of whoever pressed it;
* «/mypacks» — the person's packs with links, «/usepack N» — choose the current one.

Group messages go on to the chat counter after this, so they still count for the chat events.
"""

from __future__ import annotations

import asyncio
import logging
import time
from html import escape
from typing import Any

from aiogram import BaseMiddleware, Bot
from aiogram.types import (
    BufferedInputFile,
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InputSticker,
    Message,
    TelegramObject,
)

from hockey_bot.bot import rendering_frame
from hockey_bot.game import chatframes
from hockey_bot.game.errors import GameError

log = logging.getLogger(__name__)
ADD = "cframe:add"
RENDER_GAP = 8.0  # seconds between two frames of one person
MAX_FILE = 10 * 1024 * 1024
STICKER_EMOJI = "🏒"


def _keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="В мой стикерпак", callback_data=ADD)]]
    )


def _command(message: Message, bot_username: str) -> tuple[str, str] | None:
    """(command, argument) of «/cmd[@bot] arg», or None. A command for another bot is not ours."""
    text = (message.text or "").strip()
    if not text.startswith("/"):
        return None
    head, _, arg = text.partition(" ")
    cmd, _, target = head[1:].partition("@")
    if target and target.lower() != bot_username.lower():
        return None
    cmd = cmd.lower()
    return (cmd, arg.strip()) if cmd in ("newpack", "mypacks", "usepack") else None


def _mentions(message: Message, bot_username: str) -> bool:
    text = message.text or message.caption or ""
    entities = message.entities or message.caption_entities or []
    for e in entities:
        if e.type == "mention":
            if e.extract_from(text).lower() == f"@{bot_username.lower()}":
                return True
    return False


def _image_of(message: Message | None) -> tuple[str, int] | None:
    """(file_id, size) of the picture of a message: the largest photo or an image file."""
    if message is None:
        return None
    if message.photo:
        best = message.photo[-1]
        return best.file_id, best.file_size or 0
    doc = message.document
    if doc is not None and (doc.mime_type or "").startswith("image/"):
        return doc.file_id, doc.file_size or 0
    return None


def _is_frame(message: Message | None, bot: Bot) -> bool:
    return bool(
        message is not None
        and message.photo
        and message.from_user
        and message.from_user.id == bot.id
    )


async def _download(bot: Bot, file_id: str) -> bytes:
    stream = await bot.download(file_id)
    return stream.read()


def _no_start(exc: Exception) -> bool:
    text = str(exc).upper()
    return "PEER_ID_INVALID" in text or "USER_NOT_FOUND" in text or "BOT_WAS_BLOCKED" in text


class ChatFrames(BaseMiddleware):
    def __init__(self, sf, bot_username: str) -> None:
        self.sf, self.username = sf, bot_username
        self.last: dict[int, float] = {}
        self.hinted: dict[int, float] = {}
        self.busy: set[int] = set()

    async def __call__(self, handler, event: TelegramObject, data: dict[str, Any]) -> Any:
        if isinstance(event, CallbackQuery):
            if event.data == ADD and event.message and event.message.chat.type != "private":
                await self._add(event)
                return None
            return await handler(event, data)
        if not isinstance(event, Message) or event.chat.type not in ("group", "supergroup"):
            return await handler(event, data)
        if event.from_user is None or event.from_user.is_bot:
            return await handler(event, data)
        try:
            command = _command(event, self.username)
            if command is not None:
                await self._command(event, *command)
            elif _mentions(event, self.username):
                await self._frame(event)
        except Exception:
            log.exception("chat frame failed")
        return await handler(event, data)

    # --- the frame -------------------------------------------------------------------------
    async def _frame(self, message: Message) -> None:
        bot, uid = message.bot, message.from_user.id
        image = _image_of(message) or _image_of(message.reply_to_message)
        now = time.monotonic()
        if image is None:
            if now - self.hinted.get(uid, -1e9) > 60:
                self.hinted[uid] = now
                await message.reply(
                    f"Пришлите фото с подписью и отметьте @{self.username} — "
                    "или ответьте на фото текстом с отметкой. Сделаю кадр FACEOFF."
                )
            return
        if now - self.last.get(uid, -1e9) < RENDER_GAP:
            return
        self.last[uid] = now
        file_id, size = image
        if size > MAX_FILE:
            await message.reply("Фото больше 10 МБ — пришлите поменьше.")
            return
        text = chatframes.caption_text(message.caption or message.text, self.username)
        photo = await _download(bot, file_id)
        try:
            picture = await asyncio.to_thread(rendering_frame.render, photo, text)
        except Exception:
            log.info("chat frame: unreadable picture", exc_info=True)
            await message.reply("Не получилось открыть картинку. Пришлите обычное фото.")
            return
        await message.reply_photo(
            BufferedInputFile(picture, "faceoff.png"), reply_markup=_keyboard()
        )

    # --- packs -----------------------------------------------------------------------------
    async def _command(self, message: Message, cmd: str, arg: str) -> None:
        uid = message.from_user.id
        if cmd == "mypacks":
            async with self.sf() as session:
                have = await chatframes.packs(session, uid)
                cur = await chatframes.current(session, uid)
            if not have:
                await message.reply(
                    "Паков пока нет. Ответьте на кадр FACEOFF командой /newpack Название."
                )
                return
            lines = ["<b>Ваши стикерпаки</b>"]
            for p in have:
                mark = " · текущий" if cur and cur["name"] == p["name"] else ""
                lines.append(
                    f'{p["number"]}. <a href="https://t.me/addstickers/{p["name"]}">'
                    f"{escape(p['title'])}</a>{mark}"
                )
            lines.append("\nСменить текущий: /usepack номер")
            await message.reply("\n".join(lines), disable_web_page_preview=True)
            return
        if cmd == "usepack":
            try:
                async with self.sf() as session, session.begin():
                    pack = await chatframes.choose(session, uid, int(arg) if arg.isdigit() else 0)
            except GameError as exc:
                await message.reply(exc.message)
                return
            await message.reply(f"Текущий пак — «{escape(pack['title'])}».")
            return
        await self._newpack(message, arg)

    async def _newpack(self, message: Message, title: str) -> None:
        bot, uid = message.bot, message.from_user.id
        frame = message.reply_to_message
        if not _is_frame(frame, bot):
            await message.reply(
                "Ответьте этой командой на кадр FACEOFF: он станет первым стикером пака.\n"
                "Пример: /newpack Мемы чата"
            )
            return
        if uid in self.busy:
            return
        self.busy.add(uid)
        try:
            async with self.sf() as session:
                have = await chatframes.packs(session, uid)
            try:
                number = chatframes.next_number(have)
                full = chatframes.pack_title(title, self.username)
            except GameError as exc:
                await message.reply(exc.message)
                return
            name = chatframes.pack_name(uid, number, self.username)
            sticker = await self._sticker(bot, frame)
            try:
                await bot.create_new_sticker_set(
                    user_id=uid, name=name, title=full, stickers=[sticker], sticker_type="regular"
                )
            except Exception as exc:
                log.info("chat frame: pack not created", exc_info=True)
                await message.reply(self._refusal(exc))
                return
            pack = {"name": name, "title": full, "number": number}
            async with self.sf() as session, session.begin():
                await chatframes.remember_pack(session, uid, pack)
                await chatframes.claim_add(session, name, frame.chat.id, frame.message_id)
            await message.reply(
                f'Пак <a href="https://t.me/addstickers/{name}">{escape(full)}</a> создан — '
                "первый стикер уже в нём. Новые кадры добавляйте кнопкой «В мой стикерпак».",
                disable_web_page_preview=True,
            )
        finally:
            self.busy.discard(uid)

    async def _sticker(self, bot: Bot, frame: Message) -> InputSticker:
        picture = await _download(bot, frame.photo[-1].file_id)
        data = await asyncio.to_thread(rendering_frame.sticker, picture)
        return InputSticker(
            sticker=BufferedInputFile(data, "frame.png"),
            format="static",
            emoji_list=[STICKER_EMOJI],
        )

    def _refusal(self, exc: Exception) -> str:
        if _no_start(exc):
            return (
                f"Сначала откройте @{self.username} в личке и нажмите «Старт» — "
                "без этого Telegram не даёт боту сделать вам стикерпак. Потом повторите."
            )
        if "STICKERS_TOO_MUCH" in str(exc).upper():
            return f"В паке уже {chatframes.MAX_STICKERS} стикеров — создайте новый: /newpack."
        return "Telegram не принял стикерпак. Попробуйте ещё раз чуть позже."

    async def _add(self, query: CallbackQuery) -> None:
        bot, uid, frame = query.bot, query.from_user.id, query.message
        if not _is_frame(frame, bot):
            await query.answer("Это не кадр FACEOFF.", show_alert=True)
            return
        if uid in self.busy:
            await query.answer("Добавляю…")
            return
        self.busy.add(uid)
        try:
            async with self.sf() as session, session.begin():
                pack = await chatframes.current(session, uid)
                if pack is None:
                    await query.answer(
                        "У вас ещё нет пака. Ответьте на кадр командой /newpack Название.",
                        show_alert=True,
                    )
                    return
                if not await chatframes.claim_add(
                    session, pack["name"], frame.chat.id, frame.message_id
                ):
                    await query.answer(f"Этот кадр уже в «{pack['title']}».", show_alert=True)
                    return
            try:
                await bot.add_sticker_to_set(
                    user_id=uid, name=pack["name"], sticker=await self._sticker(bot, frame)
                )
            except Exception as exc:
                log.info("chat frame: sticker not added", exc_info=True)
                async with self.sf() as session, session.begin():
                    await chatframes.release_add(
                        session, pack["name"], frame.chat.id, frame.message_id
                    )
                await query.answer(self._refusal(exc), show_alert=True)
                return
            await query.answer(f"Добавлено в «{pack['title']}»!", show_alert=True)
        finally:
            self.busy.discard(uid)
