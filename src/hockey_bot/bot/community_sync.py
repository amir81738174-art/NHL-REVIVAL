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
PERIOD_SECONDS = 60  # the pinned progress in the chat and the channel updates every minute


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
            head = f"Старт: {community.goal():,} сообщений".replace(",", " ")
            return render_community(total, head, until)
        need = community.steps()[index][0]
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
    head = icon("challenge", "🔥") + f"<b>Ивент чата · {community.title()}</b>"
    tail = (
        "Награды игроки получают в @nhlplay_bot сами, ничего нажимать не нужно. "
        "Счётчик обновляется раз в минуту."
        if active
        else "Ивент закончился, открытые награды уже у игроков."
    )
    return "\n".join([head, "", *texts.community_lines(total, reached), "", tail])


def step_text(index: int) -> str:
    steps = community.steps()
    need, rewards = steps[index]
    lines = [
        icon("trophy", "🏆") + f"<b>В чате {need:,} сообщений</b>".replace(",", " "),
        "",
        f"Всем игрокам бота начислено: {community.prose(rewards)}.",
    ]
    if index + 1 < len(steps):
        nxt, nxt_rewards = steps[index + 1]
        lines.append(
            f"Следующая награда на {nxt:,}".replace(",", " ") + f": {community.prose(nxt_rewards)}."
        )
    else:
        lines.append("Это была последняя ступень ивента.")
    return "\n".join(lines)


def late_card_text() -> str:
    label = community.current().get("card_label") or "карта ивента"
    name = label.split(" (")[0]
    return (
        icon("cards", "🃏")
        + f"<b>{community.title()}</b>: вы написали в чате — карта <b>{name}</b> уже у вас."
    )


STEP_ICONS = {"coins": ("coin", "🪙"), "pack": ("packs", "🎁"), "card": ("cards", "🃏")}


def start_text(site: str = "") -> str:
    from datetime import timedelta

    ev = community.current()
    a = community.start() + community.MSK
    b = community.end() + community.MSK - timedelta(minutes=1)
    when = f"{a:%d.%m}, до {b:%H:%M} МСК" if a.date() == b.date() else f"с {a:%d.%m} по {b:%d.%m}"
    lines = [
        icon("challenge", "🔥")
        + f"<b>Ивент чата · {ev['title']}: {community.goal():,} сообщений</b>".replace(",", " "),
        "",
        f"Считаем все сообщения в @nhl_card {when}. На каждой ступени открываются награды, "
        "и получают их все игроки бота, даже те, кто в чате не пишет.",
        "",
    ]
    for need, rewards in community.steps():
        name, fallback = STEP_ICONS.get(rewards[-1][0], ("trophy", "🏆"))
        lines.append(
            icon(name, fallback)
            + f"<b>{need:,}</b>".replace(",", " ")
            + f": {community.prose(rewards)}"
        )
    if ev["key"] == "community:bye":
        lines += [
            "",
            icon("packs", "🎁") + "<b>Bye Bye Pack в последний раз.</b> Дальше паков с картами "
            "в боте не будет: только карты, которые вы выбираете сами, магазин дня и кредиты.",
        ]
    lines += [
        "",
        "Засчитывается каждое сообщение от двух символов, фото или стикер, одинаковые подряд "
        "не считаются. Прогресс закреплён в чате, в боте он в меню, кнопка «Ивент чата».",
    ]
    if site:
        lines += ["", icon("help", "ℹ️") + f'Всё о FACEOFF: <a href="{site}">сайт</a>']
    return "\n".join(lines)


class CommunitySync:
    def __init__(self, sf, bot, site: str = "") -> None:
        self.sf, self.bot, self.site = sf, bot, site.rstrip("/")
        self._task: asyncio.Task | None = None
        self._last_total = -1
        self._final_done = False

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

    async def _post(self, text: str, image: bytes | None, markup=None) -> None:
        for target in targets():
            try:
                await self._send(target, text, image, markup)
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
            first = await once(session, community.key("start_post"))
        async with self.sf() as session:
            done = select(RewardGrant.user_id).where(
                RewardGrant.source_key == community.key("start")
            )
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
            await self._post(start_text(self.site), image, keyboards.community_post(self.site))
        for user in users:
            async with self.sf() as session, session.begin():
                fresh = await grant_once(session, user.id, community.key("start"))
            if fresh:
                await self._dm(
                    user.tg_id, start_text(self.site), keyboards.community(self.site), image
                )

    def _pin_places(self) -> list[tuple[str, str]]:
        """(chat, setting key) of every progress message: our chat and our channel."""
        out = [(chat(), community.key("pin"))]
        channel = economy.SOCIAL_CARDS["channel"][1]
        if channel:
            out.append((channel, community.key("pin:channel")))
        return out

    async def _pin(self, total: int, reached: list[int], active: bool) -> None:
        text = pin_text(total, reached, active)
        for where, key in self._pin_places():
            await self._pin_one(where, key, text)

    async def _pin_one(self, where: str, key: str, text: str) -> None:
        async with self.sf() as session:
            row = await session.get(AppSetting, key)
        try:
            if row and row.value.get("message_id"):
                await self.bot.edit_message_text(
                    text, chat_id=where, message_id=row.value["message_id"]
                )
                return
            sent = await self.bot.send_message(where, text)
            try:
                await self.bot.pin_chat_message(where, sent.message_id, disable_notification=True)
            except Exception:
                log.warning("community pin failed", exc_info=True)
            async with self.sf() as session, session.begin():
                await session.merge(AppSetting(key=key, value={"message_id": sent.message_id}))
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
        if (active and total != self._last_total) or (not active and not self._final_done):
            await self._pin(total, reached, active)  # once more when the event is over
            self._final_done = not active
        self._last_total = total
        for index in reached:
            async with self.sf() as session, session.begin():
                first = await once(session, community.key(f"post:{index}"))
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
                    await self._dm(
                        user.tg_id, step_text(index), keyboards.community(self.site), image
                    )
        await self._late_cards(reached)

    async def _late_cards(self, reached: list[int]) -> None:
        """The card of the event to those who first wrote in the chat after its step."""
        for index in community.card_steps():
            if index not in reached:
                continue
            async with self.sf() as session, session.begin():
                users = await community.late_cards(session, index)
            for user in users:
                await self._dm(user.tg_id, late_card_text(), keyboards.community(self.site))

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
