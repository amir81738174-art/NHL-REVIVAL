"""Community event loop: start announcement, pinned progress in the chat, steps for everyone."""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime

from aiogram.exceptions import TelegramForbiddenError, TelegramRetryAfter
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from hockey_bot.bot import keyboards, texts
from hockey_bot.bot.texts import icon
from hockey_bot.db.models import AppSetting, User
from hockey_bot.game import community, economy
from hockey_bot.game.ledger import grant_once

log = logging.getLogger(__name__)
PERIOD_SECONDS = 120
PIN_EVERY = 5  # update the pinned progress every 5 periods (10 min)


def chat() -> str:
    return economy.SOCIAL_CARDS["chat"][1]


def targets() -> list[str]:
    """Where event posts go: our chat and our channel."""
    return [economy.SOCIAL_CARDS[k][1] for k in ("chat", "channel") if economy.SOCIAL_CARDS[k][1]]


def picture(total: int, index: int | None) -> bytes | None:
    from hockey_bot.bot.community_render import render

    try:
        if index is None:
            return render(
                total, "Ивент чата стартовал!", "14 дней · 100 000 сообщений · награды всем"
            )
        need = economy.COMMUNITY_STEPS[index][0]
        return render(
            total, f"Чат набрал {need:,}!".replace(",", " "), "Награда уже у всех игроков"
        )
    except Exception:
        log.warning("community render failed", exc_info=True)
        return None


async def once(session, key: str) -> bool:
    row = await session.execute(
        insert(AppSetting)
        .values(key=key, value={})
        .on_conflict_do_nothing(index_elements=["key"])
        .returning(AppSetting.key)
    )
    return row.first() is not None


def pin_text(total: int, reached: list[int], active: bool) -> str:
    head = icon("challenge", "🔥") + "<b>Ивент чата</b> — пишем вместе, награды всем игрокам"
    tail = (
        "Награды выдаются автоматически в @nhlplay_bot · обновляется каждые 10 минут"
        if active
        else "Ивент завершён. Спасибо всем!"
    )
    return "\n".join([head, "", *texts.community_lines(total, reached), "", tail])


def step_text(index: int) -> str:
    need, rewards = economy.COMMUNITY_STEPS[index]
    return (
        icon("trophy", "🏆")
        + f"<b>Чат набрал {need:,} сообщений!</b>".replace(",", " ")
        + f"\n\nВсе игроки получают: {community.reward_text(rewards)}.\n"
        + (
            "Следующая ступень уже ждёт — пишем дальше!"
            if index + 1 < len(economy.COMMUNITY_STEPS)
            else "Это была последняя ступень. Вы легенды!"
        )
    )


START_TEXT = (
    icon("challenge", "🔥") + "<b>Ивент чата стартовал!</b>\n\n"
    "14 дней весь чат @nhl_card вместе набирает 100 000 сообщений. Каждая из 5 ступеней — "
    "награда <b>всем игрокам бота</b>, даже тем, кто не пишет:\n"
    "10 000 — 1000 монет\n25 000 — пак из 3 карточек\n50 000 — First Line + 1000 монет\n"
    "75 000 — Team of the Week + пак из 3\n100 000 — эксклюзивная карта + 2000 монет + "
    "FACEOFF+ на 7 дней\n\nЗаходите в чат и общайтесь — каждое сообщение двигает шкалу."
)


class CommunitySync:
    def __init__(self, sf, bot) -> None:
        self.sf, self.bot = sf, bot
        self._task: asyncio.Task | None = None
        self._ticks = 0
        self._last_total = -1

    def start(self) -> None:
        self._task = asyncio.create_task(self.run(), name="community")

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()

    async def _send(self, chat_id, text: str, image: bytes | None, markup=None):
        if image:
            from aiogram.types import BufferedInputFile

            from hockey_bot.bot.rendering import rich_caption

            cap, mode = rich_caption(text)
            return await self.bot.send_photo(
                chat_id,
                BufferedInputFile(image, "event.jpg"),
                caption=cap,
                parse_mode=mode,
                reply_markup=markup,
            )
        return await self.bot.send_message(chat_id, text, reply_markup=markup)

    async def _post(self, text: str, image: bytes | None) -> None:
        for target in targets():
            try:
                await self._send(target, text, image)
            except Exception:
                log.warning("community post failed", exc_info=True)

    async def _dm(self, tg_id: int, text: str, markup=None, image: bytes | None = None) -> None:
        try:
            await self._send(tg_id, text, image, markup)
        except TelegramRetryAfter as exc:
            await asyncio.sleep(exc.retry_after)
        except TelegramForbiddenError:
            pass
        except Exception:
            log.warning("community dm failed", exc_info=True)
        await asyncio.sleep(0.05)

    async def _start_notice(self) -> None:
        from hockey_bot.db.models import RewardGrant

        async with self.sf() as session, session.begin():
            first = await once(session, "community:start_post")
        async with self.sf() as session:
            done = select(RewardGrant.user_id).where(RewardGrant.source_key == "community:start")
            users = (
                await session.scalars(
                    select(User).where(
                        User.is_bot.is_(False), User.is_banned.is_(False), User.id.not_in(done)
                    )
                )
            ).all()
        if not first and not users:
            return
        image = picture(0, None)
        if first:
            await self._post(START_TEXT, image)
        for user in users:
            async with self.sf() as session, session.begin():
                fresh = await grant_once(session, user.id, "community:start")
            if fresh:
                await self._dm(user.tg_id, START_TEXT, keyboards.community(), image)

    async def _pin(self, total: int, reached: list[int], active: bool) -> None:
        async with self.sf() as session:
            row = await session.get(AppSetting, "community:pin")
        text = pin_text(total, reached, active)
        try:
            if row and row.value.get("message_id"):
                await self.bot.edit_message_text(
                    text, chat_id=chat(), message_id=row.value["message_id"]
                )
                return
            sent = await self.bot.send_message(chat(), text)
            try:
                await self.bot.pin_chat_message(chat(), sent.message_id, disable_notification=True)
            except Exception:
                log.warning("community pin failed", exc_info=True)
            async with self.sf() as session, session.begin():
                await session.merge(
                    AppSetting(key="community:pin", value={"message_id": sent.message_id})
                )
        except Exception as exc:
            if "not modified" not in str(exc):
                log.warning("community pin update failed", exc_info=True)

    async def step(self) -> None:
        now = datetime.now(UTC)
        if not community.is_visible(now):
            return
        active = community.is_active(now)
        if active:
            await self._start_notice()
        async with self.sf() as session:
            total = await community.total(session)
        reached = community.reached(total)
        self._ticks += 1
        if (active and total != self._last_total and self._ticks % PIN_EVERY == 1) or (
            not active and self._last_total == -1
        ):
            await self._pin(total, reached, active)
        self._last_total = total
        for index in reached:
            async with self.sf() as session, session.begin():
                first = await once(session, f"community:post:{index}")
            async with self.sf() as session:
                users = await community.pending_users(session, index)
            if not first and not users:
                continue
            image = picture(total, index)
            if first:
                await self._post(step_text(index), image)
            for user in users:
                async with self.sf() as session, session.begin():
                    fresh = await session.get(User, user.id)
                    given = await community.grant(session, fresh, index)
                if given:
                    await self._dm(user.tg_id, step_text(index), keyboards.community(), image)

    async def run(self) -> None:
        await asyncio.sleep(25)
        while True:
            try:
                await self.step()
            except asyncio.CancelledError:
                raise
            except Exception:
                log.exception("community sync failed")
            await asyncio.sleep(PERIOD_SECONDS)
