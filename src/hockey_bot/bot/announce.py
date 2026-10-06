"""One-time posts to every player (picture + text + button), resumable after a restart:
each delivery is recorded with grant_once("announce:<code>")."""

from __future__ import annotations

import asyncio
import logging

from aiogram.exceptions import TelegramForbiddenError, TelegramRetryAfter
from aiogram.types import FSInputFile, InlineKeyboardButton, InlineKeyboardMarkup
from sqlalchemy import select

from hockey_bot.db.models import RewardGrant, User
from hockey_bot.game.ledger import grant_once
from hockey_bot.paths import project_root

log = logging.getLogger(__name__)


def chat_top_text() -> str:
    from hockey_bot.bot.texts import icon

    return (
        icon("trophy", "🏆")
        + "<b>Топ чата — призы каждый день</b>\n\n"
        + "Общайтесь в нашем чате @nhl_card: бот сам считает сообщения и в 00:00 МСК "
        + "награждает трёх самых активных игроков:\n"
        + icon("top", "🥇")
        + "<b>1.</b> пак из 3 карточек + 300 монет\n"
        + icon("cards", "🥈")
        + "<b>2.</b> карточка + 200 монет\n"
        + icon("packs", "🥉")
        + "<b>3.</b> карточка + 100 монет\n\n"
        + "Засчитываются сообщения от 3 символов, фото и стикеры — не чаще раза в 15 секунд, "
        + "минимум 10 за день. Текущий топ — команда /chattop прямо в чате.\n\n"
        + icon("challenge", "🎁")
        + "А за вступление в чат — эксклюзивная карта Ивана Морозова (MADE BY EPSTEIN): "
        + "меню → «Наши соцсети»."
    )


# (code, image under data/, caption or a function returning it, button text, button url)
POSTS: tuple[tuple[str, str, object, str, str], ...] = (
    ("chattop1", "announce/chat_top.jpg", chat_top_text, "Зайти в чат", "https://t.me/nhl_card"),
)


async def _pending(sf, code: str) -> list[tuple[int, int]]:
    done = select(RewardGrant.user_id).where(RewardGrant.source_key == f"announce:{code}")
    async with sf() as session:
        rows = await session.execute(
            select(User.id, User.tg_id)
            .where(User.is_bot.is_(False), User.is_banned.is_(False), User.id.not_in(done))
            .order_by(User.id)
        )
        return [(a, b) for a, b in rows.all()]


async def send_post(bot, sf, post) -> tuple[int, int]:
    code, image, text, button, url = post
    text = text() if callable(text) else text
    markup = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=button, url=url)]])
    photo: object = FSInputFile(project_root() / "data" / image)
    sent = failed = 0
    for user_id, tg_id in await _pending(sf, code):
        try:
            msg = await bot.send_photo(tg_id, photo, caption=text, reply_markup=markup)
            if msg.photo:
                photo = msg.photo[-1].file_id  # upload once, then reuse
            sent += 1
        except TelegramRetryAfter as exc:
            await asyncio.sleep(exc.retry_after)
            continue  # this player gets it on the next start
        except TelegramForbiddenError:
            failed += 1
        except Exception:
            log.warning("announce failed", exc_info=True)
            failed += 1
        async with sf() as session, session.begin():
            await grant_once(session, user_id, f"announce:{code}")
        await asyncio.sleep(0.05)
    log.info(f"announce {code}: sent {sent}, failed {failed}")
    return sent, failed


async def run(bot, sf) -> None:
    await asyncio.sleep(40)
    for post in POSTS:
        try:
            await send_post(bot, sf, post)
        except Exception:
            log.exception("announce run failed")
