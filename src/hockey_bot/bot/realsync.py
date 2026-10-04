"""Background job: real NHL/KHL schedule and results, prediction scoring, Team of the Week."""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime, timedelta

import aiohttp
from aiogram import Bot
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hockey_bot.config import Settings
from hockey_bot.db.models import User
from hockey_bot.game import economy, predictions, realsources, totw
from hockey_bot.game.errlog import record_error

log = logging.getLogger(__name__)


class RealSync:
    def __init__(
        self, session_factory: async_sessionmaker[AsyncSession], settings: Settings, bot: Bot
    ) -> None:
        self.sf, self.settings, self.bot = session_factory, settings, bot
        self._stop = asyncio.Event()
        self._task: asyncio.Task | None = None

    def start(self) -> None:
        self._task = asyncio.create_task(self.run(), name="real-sync")

    async def stop(self) -> None:
        self._stop.set()
        if self._task:
            await self._task

    async def run(self) -> None:
        log.info("real sync started")
        while not self._stop.is_set():
            try:
                await self.step()
            except Exception as exc:  # never let the loop die
                log.exception("real sync failed")
                await record_error(self.sf, "real_sync", exc)
            try:
                await asyncio.wait_for(
                    self._stop.wait(), timeout=self.settings.real_sync_minutes * 60
                )
            except TimeoutError:
                pass

    async def fetch(self) -> list[realsources.RealGame]:
        games: list[realsources.RealGame] = []
        timeout = aiohttp.ClientTimeout(total=30)
        async with aiohttp.ClientSession(timeout=timeout, headers=realsources.HTTP_HEADERS) as http:
            day = (datetime.now(UTC) - timedelta(days=1)).date().isoformat()
            try:
                url = realsources.NHL_SCHEDULE_URL.format(date=day)
                async with http.get(url) as resp:
                    resp.raise_for_status()
                    games += realsources.parse_nhl_schedule(await resp.json())
            except Exception:
                log.warning("NHL schedule unavailable", exc_info=True)
            try:
                async with http.get(realsources.KHL_FLASHSCORE_URL) as resp:
                    resp.raise_for_status()
                    games += realsources.parse_flashscore(await resp.text())
            except Exception:
                log.warning("KHL schedule unavailable", exc_info=True)
        return games

    async def step(self) -> None:
        now = datetime.now(UTC)
        if self.settings.feature_prediction_pass:
            games = await self.fetch()
            async with self.sf() as session, session.begin():
                await predictions.upsert_games(session, games, now)
                settled = await predictions.settle(session, now)
            log.info("real games synced", extra={"count": len(games)})
            for user_id, s in settled.items():
                text = (
                    f"{realsources.tg_emoji('predict', '✅')} <b>Прогнозы рассчитаны</b>\nВерно: {s.correct} · мимо: {s.wrong} · "
                    f"очки {s.points:+d}"
                )
                if s.rewards:
                    text += "\n" + "\n".join(s.rewards)
                await self.notify(user_id, text)
        async with self.sf() as session, session.begin():
            from hockey_bot.game import events

            finished = await events.finish_event(session, now)
        for user_id, text in finished:
            await self.notify(user_id, f"{realsources.tg_emoji('event', '🚩')} {text}")
        async with self.sf() as session, session.begin():
            from hockey_bot.game import trophies

            resets = await trophies.season_reset(session, now)
        for user_id, coins, _code in resets:
            share = int(economy.TROPHY_RESET_SHARE * 100)
            await self.notify(
                user_id,
                f"{realsources.tg_emoji('trophy', '🏆')} <b>Сезон завершён</b>\n"
                f"Карточки отдали {share} % кубков — вы получили {coins} монет.",
            )
        async with self.sf() as session, session.begin():
            from hockey_bot.game import referrals

            reached = await referrals.pending_notifications(session)
        for user_id, titles in reached:
            await self.notify(
                user_id,
                f"{realsources.tg_emoji('challenge', '🤝')} <b>Позови друзей</b>\n"
                "Ваши друзья в игре — новые награды:\n" + "\n".join(titles),
            )
        if self.settings.feature_totw:
            async with self.sf() as session, session.begin():
                awarded = await totw.award_past_week(session, now)
            for user_id, place, card in awarded:
                await self.notify(
                    user_id,
                    f"{realsources.tg_emoji('top', '🏆')} <b>Team of the Week</b>\n{place}-е место по победам за неделю.\n"
                    f"Новая карточка: {card}",
                )

    async def notify(self, user_id: int, text: str) -> None:
        async with self.sf() as session:
            user = await session.get(User, user_id)
        if user is None:
            return
        try:
            await self.bot.send_message(user.tg_id, text)
        except Exception:
            log.warning("notify failed", exc_info=True)
