"""Telegram screens: native buttons, disposable in-memory image uploads."""

from __future__ import annotations

import logging

from aiogram.exceptions import TelegramBadRequest
from aiogram.types import BufferedInputFile, CallbackQuery, InputMediaPhoto, Message

from hockey_bot.bot.rendering import caption, render

log = logging.getLogger(__name__)


async def show(target, text, markup=None, *, visual="screen", cards=None):
    message = target.message if isinstance(target, CallbackQuery) else target
    if not isinstance(message, Message):
        return
    edit = isinstance(target, CallbackQuery)
    # Historical match boards stay intact, including boards sent before this update.
    previous = message.text or message.caption or ""
    if previous.startswith(("Матч #", "🏒 Матч #")):
        edit = False
    data = await render(text, visual, cards) if visual else None
    upload = BufferedInputFile(data, filename="nhl-revival.jpg") if data else None
    try:
        if upload:
            if edit:
                try:
                    await message.edit_media(
                        InputMediaPhoto(media=upload, caption=caption(text), parse_mode=None),
                        reply_markup=markup,
                    )
                    return
                except TelegramBadRequest as exc:
                    if "not modified" in str(exc):
                        return
            try:
                await message.answer_photo(
                    upload, caption=caption(text), parse_mode=None, reply_markup=markup
                )
                return
            except TelegramBadRequest:
                log.warning("photo rejected; using text screen")
        if edit:
            try:
                if message.photo:
                    # Telegram cannot turn a photo back into a text message. Remove old
                    # controls, send the next text screen, then delete the obsolete photo.
                    await message.edit_reply_markup(reply_markup=None)
                else:
                    await message.edit_text(text, reply_markup=markup)
                    return
            except TelegramBadRequest as exc:
                if "not modified" in str(exc):
                    return
        await message.answer(text, reply_markup=markup)
        if edit and message.photo:
            try:
                await message.delete()
            except TelegramBadRequest:
                pass  # an old/removed message does not prevent navigation
    finally:
        # No image cache or disk files. Explicitly release even on errors/cancellation.
        if upload:
            upload.data = b""
        data = None
