"""Promo codes of bloggers: /promo <CODE> and the start link t.me/<bot>?start=p_<CODE>."""

from __future__ import annotations

from datetime import UTC, datetime
from html import escape

from aiogram import F
from aiogram.filters import Command, CommandObject, Filter
from aiogram.types import CallbackQuery, Message

from hockey_bot.bot import keyboards, texts
from hockey_bot.bot.callbacks import MenuCb
from hockey_bot.bot.presentation import show
from hockey_bot.bot.routes import RouteTable
from hockey_bot.db.models import User
from hockey_bot.game import economy, promo
from hockey_bot.game.errors import GameError

router = RouteTable("promo")

HOW = (
    texts.icon("gift", "🎁")
    + "<b>Промокод</b>\n\nВведите код блогера командой <code>/promo КОД</code> — "
    "и получите его промо-карту. Каждый код — один раз на аккаунт, число активаций ограничено."
)
ASK = (
    texts.icon("gift", "🎁")
    + "<b>Промокоды</b>\n\nОтправьте промокод одним сообщением — например, <code>ZHAR97</code>.\n\n"
    "За код блогера — его промо-карта. Каждый код — один раз на аккаунт, "
    "активаций ограниченное число: кто первый, тот и забрал."
)


def got_text(reward: str, slot: str | None = None, first_match: bool = True) -> str:
    lines = [
        texts.icon("gift", "🎁") + "<b>Промокод активирован!</b>",
        "",
        f"Ваша карта: {escape(reward)}",
    ]
    if slot:
        lines.append(f"Она уже в составе — на позиции {slot}.")
    lines.append("")
    if first_match:
        coins = dict(economy.FIRST_WIN_REWARD)["coins"]
        lines.append(
            texts.icon("play", "🏒")
            + "<b>Проверьте её в деле:</b> сыграйте первый матч — он длится минуту. "
            + f"За первую победу — {coins} монет и карта на выбор до 72."
        )
    else:
        lines.append(texts.icon("play", "🏒") + "Проверьте её в деле — найдите соперника.")
    return "\n".join(lines)


async def redeem_and_show(message: Message, sf, user: User, code: str) -> None:
    try:
        async with sf() as session, session.begin():
            fresh = await session.get(User, user.id, with_for_update=True)
            got = await promo.redeem(session, fresh, code, datetime.now(UTC))
            first_match = fresh.wins == 0
    except GameError as exc:
        await show(
            message,
            texts.icon("help", "❓") + escape(exc.message),
            keyboards.back_to_menu(),
            visual="list",
        )
        return
    await show(
        message,
        got_text(got.text, got.slot, first_match),
        keyboards.promo_success(first_match),
        visual="card",
        cards=[await _tile(sf, code)],
    )


async def redeem_waiting(message: Message, sf, user: User) -> bool:
    """Right after the side choice: the code from the start link, if the player came with one.
    Returns True if a code was there (its screen was shown)."""
    async with sf() as session, session.begin():
        code = await promo.take_waiting(session, user.id)
    if code:
        await redeem_and_show(message, sf, user, code)
    return bool(code)


async def _tile(sf, code: str):
    """The Promo card of the code as a picture tile (level 0)."""
    from hockey_bot.db.models import CardTemplate, UserCard
    from hockey_bot.game import cards, economy

    template_id = economy.PROMO_CODES[promo.normalize(code)]["card"]
    async with sf() as session:
        tpl = await session.get(CardTemplate, template_id)
    return cards._owned(UserCard(id=0, template_id=tpl.id, level=0, source=""), tpl)


@router.callback_query(MenuCb.filter(F.action == "promo"))
async def on_menu(query: CallbackQuery, sf, user: User) -> None:
    await query.answer()
    async with sf() as session, session.begin():
        await promo.ask(session, user.id, datetime.now(UTC))
    await show(query, ASK, keyboards.back_to_menu(), visual="list")


class PromoText(Filter):
    """The first text message after «Промокоды» (within promo.INPUT_MINUTES)."""

    async def __call__(self, message: Message, sf=None, user: User | None = None) -> bool:
        if user is None or sf is None or not message.text or message.text.startswith("/"):
            return False
        async with sf() as session:
            return await promo.asking(session, user.id, datetime.now(UTC))


@router.message(F.text, PromoText())
async def on_code_text(message: Message, sf, user: User) -> None:
    async with sf() as session, session.begin():
        await promo.stop_asking(session, user.id)
    await redeem_and_show(message, sf, user, message.text or "")


@router.message(Command("promo"))
async def cmd_promo(message: Message, command: CommandObject, sf, user: User) -> None:
    code = (command.args or "").strip()
    if not code:
        await show(message, HOW, keyboards.back_to_menu(), visual="list")
        return
    await redeem_and_show(message, sf, user, code)
