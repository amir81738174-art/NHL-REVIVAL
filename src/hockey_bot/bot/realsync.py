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
            timeout = self.settings.real_sync_minutes * 60
            launch = self.settings.launch_at
            if launch is not None:
                left = (launch - datetime.now(UTC)).total_seconds()
                if left > 0:  # wake up exactly at the launch to announce it
                    timeout = min(timeout, left + 1)
            try:
                await asyncio.wait_for(self._stop.wait(), timeout=timeout)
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

    async def announce_launch(self, now: datetime) -> int:
        """Once per player: «we have started». Returns how many were notified."""
        from sqlalchemy import select

        from hockey_bot.game.ledger import grant_once

        launch = self.settings.launch_at
        if launch is None or now < launch:
            return 0
        async with self.sf() as session:
            ids = (
                await session.scalars(
                    select(User.id).where(User.is_banned.is_(False), User.is_bot.is_(False))
                )
            ).all()
        sent = 0
        for user_id in ids:
            async with self.sf() as session, session.begin():
                fresh = await grant_once(session, user_id, "launch_notice")
            if not fresh:
                continue
            await self.notify(
                user_id,
                f"{realsources.tg_emoji('play', '🏒')} <b>FACEOFF стартовал!</b>\n\n"
                "Выберите сторону, получите стартовое звено и сыграйте первый матч: /start\n"
                "Ивент NHL vs KHL, FACEOFF Pass «Первый лёд» и прогнозы уже идут.",
            )
            sent += 1
            await asyncio.sleep(0.05)  # stay far below Telegram's broadcast limits
        return sent

    async def step(self) -> None:
        now = datetime.now(UTC)
        await self.announce_launch(now)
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
            from hockey_bot.game import halloween

            hw_notes = await halloween.finish(session, now)
        for user_id, text in hw_notes:
            await self.notify(user_id, f"{realsources.tg_emoji('event', '🎃')} {text}")
        async with self.sf() as session, session.begin():
            from hockey_bot.game import trophies

            resets = await trophies.season_reset(session, now)
        for user_id, coins, _code in resets:
            share = int(economy.TROPHY_RESET_SHARE * 100)
            await self.notify(
                user_id,
                f"{realsources.tg_emoji('trophy', '🏆')} <b>Сезон завершён</b>\n"
                f"Карточки отдали {share} % очков — вы получили {coins} монет.",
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
