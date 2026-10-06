"""Reminder about our channel and chat: the first one to every player, then every
SOCIAL_PING_DAYS to those who still do not have both cards."""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime

from aiogram.exceptions import TelegramForbiddenError, TelegramRetryAfter

from hockey_bot.bot import keyboards, texts
from hockey_bot.game import social

log = logging.getLogger(__name__)
PERIOD_SECONDS = 600


class SocialSync:
    def __init__(self, sf, bot) -> None:
        self.sf, self.bot = sf, bot
        self._task: asyncio.Task | None = None

    def start(self) -> None:
        self._task = asyncio.create_task(self.run(), name="social-sync")

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()

    async def step(self) -> int:
        now = datetime.now(UTC)
        async with self.sf() as session:
            players = await social.due(session, now)
        sent = 0
        for user_id, tg_id in players:
            async with self.sf() as session:
                done = await social.claimed(session, user_id)
            try:
                await self.bot.send_message(
                    tg_id,
                    texts.social_text(done, reminder=True),
                    reply_markup=keyboards.social(done, menu=False),
                )
                sent += 1
            except TelegramRetryAfter as exc:
                await asyncio.sleep(exc.retry_after)
                continue  # try this player next time
            except TelegramForbiddenError:
                pass  # blocked the bot: still marked, asked again in 5 days
            except Exception:
                log.warning("social reminder failed", exc_info=True)
            async with self.sf() as session, session.begin():
                await social.mark_pinged(session, user_id, now)
            await asyncio.sleep(0.05)  # ~20 messages per second
        if players:
            log.info(f"social reminders: {sent}/{len(players)}")
        return sent

    async def run(self) -> None:
        await asyncio.sleep(30)  # let the bot start first
        while True:
            try:
                await self.step()
            except asyncio.CancelledError:
                raise
            except Exception:
                log.exception("social sync failed")
            await asyncio.sleep(PERIOD_SECONDS)
