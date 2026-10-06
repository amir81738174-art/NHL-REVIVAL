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
    from datetime import timedelta

    from hockey_bot.bot.rendering import render_community

    until = (community.end() + timedelta(hours=3) - timedelta(minutes=1)).strftime("%d.%m")
    try:
        if index is None:
            return render_community(total, "Старт: 100 000 сообщений", until)
        need = economy.COMMUNITY_STEPS[index][0]
        return render_community(total, f"Ступень {need:,} открыта".replace(",", " "), until)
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
    head = icon("challenge", "🔥") + "<b>Ивент чата</b>"
    tail = (
        "Награды игроки получают в @nhlplay_bot сами, ничего нажимать не нужно. "
        "Счётчик обновляется раз в 10 минут."
        if active
        else "Ивент закончился, открытые награды уже у игроков."
    )
    return "\n".join([head, "", *texts.community_lines(total, reached), "", tail])


def step_text(index: int) -> str:
    need, rewards = economy.COMMUNITY_STEPS[index]
    lines = [
        icon("trophy", "🏆") + f"<b>В чате {need:,} сообщений</b>".replace(",", " "),
        "",
        f"Всем игрокам бота начислено: {community.prose(rewards)}.",
    ]
    if index + 1 < len(economy.COMMUNITY_STEPS):
        nxt, nxt_rewards = economy.COMMUNITY_STEPS[index + 1]
        lines.append(
            f"Следующая награда на {nxt:,}: {community.prose(nxt_rewards)}.".replace(",", " ")
        )
    else:
        lines.append("Это была последняя ступень ивента.")
    return "\n".join(lines)


START_TEXT = (
    icon("challenge", "🔥") + "<b>Ивент чата: 100 000 сообщений за 14 дней</b>\n\n"
    "Со 2 по 15 ноября считаем все сообщения в @nhl_card. На 10, 25, 50, 75 и 100 тысячах "
    "открываются награды, и получают их все игроки бота, даже те, кто в чате не пишет.\n\n"
    "10 000: 1000 монет\n"
    "25 000: пак из 3 карточек\n"
    "50 000: карта First Line и 1000 монет\n"
    "75 000: карта Team of the Week и пак из 3 карточек\n"
    "100 000: эксклюзивная карта, 2000 монет и FACEOFF+ на 7 дней\n\n"
    "Засчитывается сообщение от двух символов, фото или стикер, не чаще одного раза в 3 секунды. "
    "Прогресс закреплён в чате, в боте он в меню, кнопка «Ивент чата»."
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
