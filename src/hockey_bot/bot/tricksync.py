"""«Trick or Treating» in our chat: the start, every «Ведьмин час», the top every hour and the
results after the end (game/trick.chat_slots). A loop like RaceSync; every post goes out once
(an AppSetting marker per slot, written before sending), and a post more than
trick.CHAT_WINDOW late is skipped, so a restart never floods the chat."""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime
from html import escape

from aiogram.exceptions import TelegramRetryAfter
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


def bears_post(names: list[str]) -> str:
    title = economy.BEARS["title"]
    if not names:
        return icon("gift", "🎁") + f"<b>{title}</b> завершён: участников не было."
    lines = "\n".join(f"{i}. {escape(n)}" for i, n in enumerate(names, 1))
    return (
        icon("gift", "🎁")
        + f"<b>{title}: итоги!</b>\n\nПобедители:\n{lines}\n\nМишки уже едут к вам — админ напишет."
    )


def bears_admin(rows: list[tuple[str, int, str]]) -> str:
    lines = "\n".join(
        f'{i}. <a href="tg://user?id={tg}">{escape(name)}</a> · tg {tg} · {uid}'
        for i, (name, tg, uid) in enumerate(rows, 1)
    )
    return f"<b>{economy.BEARS['title']}</b>: кому отправить мишек\n\n{lines or 'никого'}"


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

    async def bears_results(self) -> bool:
        """After the draw: the winners to our channel and to the admins (they give the prize)."""
        from hockey_bot.game import bears

        async with self.sf() as session, session.begin():
            won = await bears.winners(session)
            if won is None:
                return False
            fresh = await session.execute(
                insert(AppSetting)
                .values(key=f"{bears.KEY}:posted", value={"at": self.clock().isoformat()})
                .on_conflict_do_nothing(index_elements=["key"])
                .returning(AppSetting.key)
            )
            if fresh.first() is None:
                return False
            users = [await session.get(User, uid) for uid in won]
        for chat, error in (await post_bears(self.bot, self.settings.admin_ids, users)).items():
            if error:
                log.warning("bears result not delivered chat=%s error=%s", chat, error)
        return True


async def deliver(bot, chat_id, text: str) -> str | None:
    """One message; None when delivered, else the reason (also for a closed chat)."""
    for _ in range(2):
        try:
            await bot.send_message(chat_id, text)
            return None
        except TelegramRetryAfter as exc:
            await asyncio.sleep(exc.retry_after)
        except Exception as exc:  # noqa: BLE001 - the reason goes back to the admin
            return f"{type(exc).__name__}: {exc}"
    return "flood control"


async def post_bears(bot, admin_ids, users) -> dict[str, str | None]:
    """The result to our channel and the winners' list to every admin. Chat -> error or None."""
    users = [u for u in users if u]
    channel = economy.SOCIAL_CARDS["channel"][1]
    out = {channel: await deliver(bot, channel, bears_post([u.display_name for u in users]))}
    admin = bears_admin([(u.display_name, u.tg_id, f"#{u.id}") for u in users])
    for tg_id in admin_ids:
        out[str(tg_id)] = await deliver(bot, tg_id, admin)
    return out

    async def step(self) -> bool:
        await self.bears_results()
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
