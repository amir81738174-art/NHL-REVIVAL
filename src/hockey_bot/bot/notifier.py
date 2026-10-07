"""Telegram side of the match runner.

Every shown event (goal, penalty, save...) is its own short message, sent live. The board with
the tactic buttons is sent anew at each of the pauses, so it is always the last message."""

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
from hockey_bot.game.matches import SHOWN_EVENTS, decisions_for, visible_events
from hockey_bot.sim.types import Side

log = logging.getLogger(__name__)


class TelegramNotifier:
    def __init__(self, bot: Bot, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self.bot = bot
        self.session_factory = session_factory
        self._locks: defaultdict[int, asyncio.Lock] = defaultdict(asyncio.Lock)
        self._sent: dict[tuple[int, str], int] = {}  # (match, side) -> shown events sent
        self._board_stage: dict[tuple[int, str], int] = {}  # board re-sent at each pause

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
            shown = [e for e in events if e.kind in SHOWN_EVENTS]
            names = {s: texts.name(users[s]) for s in Side}
            for side in Side:
                if users[side] is not None and users[side].is_bot:
                    continue
                chat_id = match.home_chat_id if side is Side.HOME else match.away_chat_id
                key = (match.id, side.value)
                # after a restart old events are not repeated
                start = self._sent.get(key, 0 if match.stage == 0 else len(shown))
                for e in shown[start:]:
                    line = texts.live_event(e, side, names)
                    if line:  # broadcast lines are silent, goals and penalties ring
                        await self._safe_send(
                            chat_id, line, None, silent=e.kind.startswith("c_") or e.kind == "save"
                        )
                self._sent[key] = len(shown)
                if (
                    match.status == "active"
                    and match.phase == "playback"
                    and match.playback.get("revealed", 0) > 0
                ):
                    continue  # during playback only the event messages
                # the board goes under the events at every pause and at the final whistle
                marker = match.stage if match.status == "active" else -1
                moved = self._board_stage.get(key)
                first_final = marker == -1 and moved != marker
                if (
                    match.phase == "decide" and match.stage > 0 or marker == -1
                ) and moved != marker:
                    await self._move_board_down(match, side)
                self._board_stage[key] = marker
                text = texts.match_board(
                    match,
                    side,
                    users,
                    events,
                    decisions[side].tactic if side in decisions else None,
                    side.other in decisions,
                    now,
                )
                claims = ((match.rewards or {}).get(side.value) or {}).get("claim") or []
                if match.status != "active":
                    markup = keyboards.after_match(claims)
                elif match.phase == "decide" and side not in decisions:
                    markup = keyboards.tactics(match.id, match.stage, side.value)
                else:
                    markup = None
                from hockey_bot.bot.rendering import CURRENT_THEME

                CURRENT_THEME.set(getattr(users[side], "theme", None))
                await self._render(match, side, text, markup)
                if first_final and claims and match.status == "finished":
                    await self._safe_send(
                        chat_id, texts.claims_notice(claims), keyboards.claims_notice(claims)
                    )
            if match.status != "active":
                self._locks.pop(match_id, None)
                for side in Side:
                    self._sent.pop((match.id, side.value), None)
                    self._board_stage.pop((match.id, side.value), None)

    async def _move_board_down(self, match: Match, side: Side) -> None:
        """Delete the old board so the new one (with buttons) comes after the events."""
        chat_id = match.home_chat_id if side is Side.HOME else match.away_chat_id
        message_id = match.home_message_id if side is Side.HOME else match.away_message_id
        if message_id is None:
            return
        try:
            await self.bot.delete_message(chat_id, message_id)
        except Exception:
            pass
        column = "home_message_id" if side is Side.HOME else "away_message_id"
        setattr(match, column, None)
        async with self.session_factory() as session, session.begin():
            await session.execute(update(Match).where(Match.id == match.id).values({column: None}))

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

    async def _safe_send(self, chat_id: int, text: str, markup, silent: bool = False):
        try:
            return await self._call(
                lambda: self.bot.send_message(
                    chat_id, text, reply_markup=markup, disable_notification=silent
                )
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
