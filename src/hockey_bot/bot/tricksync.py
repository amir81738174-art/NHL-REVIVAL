"""«Trick or Treating» in our chat: the start, every «Ведьмин час», the top every hour and the
results after the end (game/trick.chat_slots). A loop like RaceSync; every post goes out once
(an AppSetting marker per slot, written before sending), and a post more than
trick.CHAT_WINDOW late is skipped, so a restart never floods the chat."""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime
from html import escape

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from sqlalchemy.dialects.postgresql import insert

from hockey_bot.bot.dayrace import send
from hockey_bot.bot.texts import icon, trick_prizes_text
from hockey_bot.db.models import AppSetting, User
from hockey_bot.game import economy, trick

log = logging.getLogger(__name__)
PERIOD_SECONDS = 30


def button(bot_username: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="Стучаться в двери", url=f"https://t.me/{bot_username}?start=trick"
                )
            ]
        ]
    )


def top_lines(rows: list[tuple[str, int]]) -> str:
    return "\n".join(f"{i}. {escape(name)} — {c}" for i, (name, c) in enumerate(rows, 1))


def post_text(slot: str, rows: list[tuple[str, int]]) -> str:
    head = icon("gift", "🎃") + "<b>Trick or Treating</b>"
    if slot == "start":
        return (
            f"{head} начался!\n\nУ каждого своя улица из {economy.TRICK_DOORS} домов и "
            f"{economy.TRICK_START_KNOCKS} стука. Treat, Trick или сюрприз — решает дверь. "
            f"Стуки дают матчи.\n\n{trick_prizes_text()}"
        )
    if slot.startswith("witch:"):
        return (
            icon("event", "🌕") + f"<b>Ведьмин час!</b> {economy.TRICK_WITCHING_MINUTES} минут "
            "все конфеты ×2. Стучитесь, пока луна высоко."
        )
    if slot == "final":
        if not rows:
            return f"{head} завершён."
        king = escape(rows[0][0])
        return (
            f"{head} завершён!\n\n<b>Король Хэллоуина — {king}</b> ({rows[0][1]} конфет): "
            "эксклюзив Анже Копитар 79, один на весь сервер.\n\n"
            + top_lines(rows)
            + "\n\nПризы уже пришли."
        )
    if not rows:
        return f"{head}: конфет пока никто не собрал — самое время начать."
    return f"{head} · топ по конфетам\n\n{top_lines(rows)}\n\nИтоги и призы — в 00:00 МСК."


class TrickSync:
    def __init__(self, sf, bot, settings, bot_username: str = "nhlplay_bot") -> None:
        self.sf, self.bot, self.settings = sf, bot, settings
        self.bot_username = bot_username
        self.clock = lambda: datetime.now(UTC)
        self._task: asyncio.Task | None = None

    def start(self) -> None:
        self._task = asyncio.create_task(self.run(), name="trick")

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()

    async def run(self) -> None:
        await asyncio.sleep(15)
        while True:
            try:
                await self.step()
            except asyncio.CancelledError:
                raise
            except Exception:
                log.exception("trick chat post failed")
            await asyncio.sleep(PERIOD_SECONDS)

    async def step(self) -> bool:
        if not self.settings.race_chat_posts or not self.settings.race_chat:
            return False
        now = self.clock()
        slot = trick.due_slot(now)
        if slot is None:
            return False
        async with self.sf() as session, session.begin():
            fresh = await session.execute(
                insert(AppSetting)
                .values(key=f"{trick.CODE}:post:{slot}", value={"at": now.isoformat()})
                .on_conflict_do_nothing(index_elements=["key"])
                .returning(AppSetting.key)
            )
            if fresh.first() is None:
                return False
            rows = []
            for uid, c in await trick.ranking(session, economy.TRICK_CHAT_TOP):
                user = await session.get(User, uid)
                rows.append((user.display_name if user else "—", c))
        return await send(
            self.bot, self.settings.race_chat, post_text(slot, rows), button(self.bot_username)
        )
