"""Telegram side of the match runner: one board message per player, edited in place."""

from __future__ import annotations

import asyncio
import logging
from collections import defaultdict
from datetime import UTC, datetime

from aiogram import Bot
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramRetryAfter,
)
from aiogram.types import BufferedInputFile, InputMediaPhoto
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hockey_bot.bot import keyboards, texts
from hockey_bot.bot.rendering import render, rich_caption
from hockey_bot.db.models import Match, User
from hockey_bot.game.matches import decisions_for, visible_events
from hockey_bot.sim.types import Side

log = logging.getLogger(__name__)


class TelegramNotifier:
    def __init__(self, bot: Bot, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self.bot = bot
        self.session_factory = session_factory
        self._locks: defaultdict[int, asyncio.Lock] = defaultdict(asyncio.Lock)

    async def match_started(self, match_id: int) -> None:
        await self.match_updated(match_id)

    async def queue_timeout(self, chat_id: int) -> None:
        await self._safe_send(
            chat_id,
            "Соперник не найден. Попробуйте ещё раз или вызовите друга по ссылке.",
            keyboards.after_match(),
        )

    async def match_updated(self, match_id: int) -> None:
        # The lock + fresh read guarantees the last edit always shows the latest state.
        async with self._locks[match_id]:
            async with self.session_factory() as session:
                match = await session.get(Match, match_id)
                if match is None:
                    return
                users = {
                    Side.HOME: await session.get(User, match.home_user_id),
                    Side.AWAY: await session.get(User, match.away_user_id),
                }
                decisions = (
                    await decisions_for(session, match.id, match.segment_index)
                    if match.phase == "decide"
                    else {}
                )
            events = visible_events(match)
            now = datetime.now(UTC)
            for side in Side:
                if users[side] is not None and users[side].is_bot:
                    continue
                text = texts.match_board(
                    match,
                    side,
                    users,
                    events,
                    decisions[side].tactic if side in decisions else None,
                    side.other in decisions,
                    now,
                )
                if match.status != "active":
                    markup = keyboards.after_match()
                elif match.phase == "decide" and side not in decisions:
                    markup = keyboards.tactics(match.id, match.stage, side.value)
                else:
                    markup = None
                await self._render(match, side, text, markup)
            if match.status != "active":
                self._locks.pop(match_id, None)

    async def _render(self, match: Match, side: Side, text: str, markup) -> None:
        chat_id = match.home_chat_id if side is Side.HOME else match.away_chat_id
        message_id = match.home_message_id if side is Side.HOME else match.away_message_id
        data = await render(text, "match")
        cap, mode = rich_caption(text)
        upload = BufferedInputFile(data, filename="match.jpg") if data else None
        try:
            if message_id is not None:
                try:
                    if upload:
                        await self._call(
                            lambda: self.bot.edit_message_media(
                                chat_id=chat_id,
                                message_id=message_id,
                                media=InputMediaPhoto(media=upload, caption=cap, parse_mode=mode),
                                reply_markup=markup,
                            )
                        )
                    else:
                        try:
                            await self._call(
                                lambda: self.bot.edit_message_caption(
                                    chat_id=chat_id,
                                    message_id=message_id,
                                    caption=cap,
                                    parse_mode=mode,
                                    reply_markup=markup,
                                )
                            )
                        except TelegramBadRequest:
                            await self._call(
                                lambda: self.bot.edit_message_text(
                                    text=text,
                                    chat_id=chat_id,
                                    message_id=message_id,
                                    reply_markup=markup,
                                )
                            )
                    return
                except TelegramBadRequest as exc:
                    if "not modified" in str(exc):
                        return
                    log.warning("edit failed, sending new board", extra={"match_id": match.id})
                except TelegramForbiddenError:
                    return
            sent = None
            if upload:
                try:
                    sent = await self._call(
                        lambda: self.bot.send_photo(
                            chat_id,
                            upload,
                            caption=cap,
                            parse_mode=mode,
                            reply_markup=markup,
                        )
                    )
                except TelegramBadRequest:
                    log.warning("board photo rejected; using text")
                except TelegramForbiddenError:
                    return
            if sent is None:
                sent = await self._safe_send(chat_id, text, markup)
            if sent is not None:
                column = "home_message_id" if side is Side.HOME else "away_message_id"
                async with self.session_factory() as session, session.begin():
                    await session.execute(
                        update(Match).where(Match.id == match.id).values({column: sent.message_id})
                    )
        finally:
            if upload:
                upload.data = b""
            data = None

    async def _safe_send(self, chat_id: int, text: str, markup):
        try:
            return await self._call(
                lambda: self.bot.send_message(chat_id, text, reply_markup=markup)
            )
        except TelegramForbiddenError:
            log.info("user blocked the bot")
        except TelegramBadRequest:
            log.warning("send failed", exc_info=True)
        return None

    @staticmethod
    async def _call(factory):
        """Run a Bot API call; on flood control wait once and retry."""
        try:
            return await factory()
        except TelegramRetryAfter as exc:
            await asyncio.sleep(exc.retry_after)
            return await factory()
