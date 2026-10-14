"""Promo codes of bloggers: /promo <CODE> and the start link t.me/<bot>?start=p_<CODE>."""

from __future__ import annotations

from datetime import UTC, datetime
from html import escape

from aiogram.filters import Command, CommandObject
from aiogram.types import Message

from hockey_bot.bot import keyboards, texts
from hockey_bot.bot.presentation import show
from hockey_bot.bot.routes import RouteTable
from hockey_bot.db.models import User
from hockey_bot.game import promo
from hockey_bot.game.errors import GameError

router = RouteTable("promo")

HOW = (
    texts.icon("gift", "🎁")
    + "<b>Промокод</b>\n\nВведите код блогера командой <code>/promo КОД</code> — "
    "и получите его промо-карту. Каждый код — один раз на аккаунт, число активаций ограничено."
)


def got_text(reward: str) -> str:
    return (
        texts.icon("gift", "🎁") + f"<b>Промокод активирован!</b>\n\nВаша карта: {escape(reward)}"
    )


async def redeem_and_show(message: Message, sf, user: User, code: str) -> None:
    try:
        async with sf() as session, session.begin():
            fresh = await session.get(User, user.id, with_for_update=True)
            reward = await promo.redeem(session, fresh, code, datetime.now(UTC))
    except GameError as exc:
        await show(
            message,
            texts.icon("help", "❓") + escape(exc.message),
            keyboards.back_to_menu(),
            visual="list",
        )
        return
    await show(message, got_text(reward), keyboards.main_menu(), visual="menu")


@router.message(Command("promo"))
async def cmd_promo(message: Message, command: CommandObject, sf, user: User) -> None:
    code = (command.args or "").strip()
    if not code:
        await show(message, HOW, keyboards.back_to_menu(), visual="list")
        return
    await redeem_and_show(message, sf, user, code)
