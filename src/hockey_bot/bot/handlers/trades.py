"""Card trades: the owner offers one or more cards by link, a friend ticks his cards and
proposes, the owner accepts or declines. Several mid cards for one top card is fine."""

from __future__ import annotations

import logging
from datetime import UTC, datetime

from aiogram import F
from aiogram.filters import Command, CommandObject
from aiogram.types import BufferedInputFile, CallbackQuery, Message

from hockey_bot.bot import keyboards, texts
from hockey_bot.bot.callbacks import TradeCb
from hockey_bot.bot.presentation import show
from hockey_bot.bot.rendering import render, rich_caption
from hockey_bot.bot.routes import RouteTable
from hockey_bot.db.models import User
from hockey_bot.game import economy, trades
from hockey_bot.game.errors import GameError

router = RouteTable("trades")
log = logging.getLogger(__name__)
HEAD = "<b>Обмен</b>\n\n"


def _rules() -> str:
    return (
        f"До {economy.TRADE_MAX_CARDS} карточек с каждой стороны. Карточку можно отдать через "
        f"{economy.TRADE_MIN_MATCHES} сыгранных матчей после её получения, не из состава; "
        "эксклюзивы NHL Make не обмениваются. Уровень и опыт переходят вместе с карточкой, "
        "очки карты обнуляются."
    )


def _list(cards: list) -> str:
    return "\n".join(f"• {texts.card_line(c)}" for c in cards) or "—"


async def _send_photo(bot, chat_id: int, text: str, cards: list, markup=None) -> None:
    try:
        image = await render(text, "trade", cards)
        cap, mode = rich_caption(text)
        if image:
            await bot.send_photo(
                chat_id,
                BufferedInputFile(image, filename="trade.jpg"),
                caption=cap,
                parse_mode=mode,
                reply_markup=markup,
            )
        else:
            await bot.send_message(chat_id, text, reply_markup=markup)
    except Exception:
        log.warning("trade notify failed", exc_info=True)


async def _owner_screen(target, sf, user: User, trade_id: int) -> None:
    async with sf() as session:
        v = await trades.view(session, trade_id)
        mine = await trades.tradable_cards(session, await session.get(User, user.id))
    if v.partner is not None:
        step = (
            f"Предложение отправлено игроку {texts.name(v.partner)} — ждём, что он предложит "
            "взамен. Свои карточки можно менять, пока он не ответил."
        )
    else:
        step = (
            "Отметьте ещё карточки, если нужно, и пришлите сообщением <b>Telegram ID</b> "
            "игрока, с которым хотите поменяться (он есть у него в профиле), например "
            "<code>123456789</code>."
        )
    text = (
        texts.icon("cards", "🃏")
        + HEAD
        + f"<b>Вы отдаёте</b> ({len(v.give)}/{economy.TRADE_MAX_CARDS}):\n{_list(v.give)}\n\n"
        + step
    )
    chosen = {c.id for c in v.give}
    cards = {c.id: c for c in mine + v.give}.values()
    await show(
        target,
        text,
        keyboards.trade_offer(v.trade.id, list(cards), chosen),
        visual="trade",
        cards=v.give,
    )


async def _partner_view(sf, user_id: int, trade_id: int):
    """(text, markup, cards) of the screen the addressed player sees."""
    async with sf() as session:
        v = await trades.view(session, trade_id)
        mine = await trades.tradable_cards(session, await session.get(User, user_id))
    head = (
        texts.icon("cards", "🃏")
        + "<b>Вам предлагают обмен</b>\n\n"
        + f"{texts.name(v.owner)} отдаёт:\n{_list(v.give)}\n\n"
    )
    if not mine and not v.take:
        text = head + "У вас пока нет карточек для обмена.\n\n" + _rules()
        return text, keyboards.back_to_menu(), v.give
    text = (
        head + f"<b>Вы даёте</b> ({len(v.take)}/{economy.TRADE_MAX_CARDS}):\n{_list(v.take)}\n\n"
        "Отметьте свои карточки и нажмите «Предложить обмен».\n\n" + _rules()
    )
    chosen = {c.id for c in v.take}
    cards = {c.id: c for c in mine + v.take}.values()
    return text, keyboards.trade_pick(v.trade.id, list(cards), chosen), v.give + v.take


async def _address(message: Message, sf, user: User, raw: str) -> None:
    raw = raw.strip()
    if not raw.isdigit():
        await message.answer("Пришлите Telegram ID числом, например: /trade 123456789")
        return
    try:
        async with sf() as session, session.begin():
            trade, target = await trades.address(
                session, user.id, int(raw), datetime.now(UTC), None
            )
    except GameError as exc:
        await message.answer(exc.message)
        return
    await _owner_screen(message, sf, user, trade.id)
    text, markup, cards = await _partner_view(sf, target.id, trade.id)
    await _send_photo(message.bot, target.tg_id, text, cards, markup)


@router.message(Command("trade"))
async def cmd_trade(message: Message, command: CommandObject, sf, user: User) -> None:
    await _address(message, sf, user, command.args or "")


@router.message(F.text.regexp(r"^\s*\d{3,15}\s*$"))
async def on_tg_id(message: Message, sf, user: User) -> None:
    """A bare number right after «Обменять» is the trade partner's Telegram ID."""
    async with sf() as session:
        draft = await trades.draft_of(session, user.id, datetime.now(UTC))
    if draft is None:
        await message.answer(
            "Чтобы предложить обмен, откройте карточку в коллекции и нажмите «Обменять».",
            reply_markup=keyboards.back_to_menu(),
        )
        return
    await _address(message, sf, user, message.text or "")


@router.callback_query(TradeCb.filter(F.action == "offer"))
async def on_offer(query: CallbackQuery, callback_data: TradeCb, sf, user: User) -> None:
    try:
        async with sf() as session, session.begin():
            trade = await trades.create_offer(
                session, user.id, callback_data.card_id, datetime.now(UTC)
            )
    except GameError as exc:
        await query.answer(exc.message, show_alert=True)
        return
    await query.answer()
    await _owner_screen(query, sf, user, trade.id)


@router.callback_query(TradeCb.filter(F.action.in_({"give", "take"})))
async def on_toggle(query: CallbackQuery, callback_data: TradeCb, sf, user: User) -> None:
    try:
        async with sf() as session, session.begin():
            added = await trades.toggle(
                session, user.id, callback_data.trade_id, callback_data.card_id, datetime.now(UTC)
            )
    except GameError as exc:
        await query.answer(exc.message, show_alert=True)
        return
    await query.answer("Добавлено" if added else "Убрано")
    if callback_data.action == "give":
        await _owner_screen(query, sf, user, callback_data.trade_id)
    else:
        text, markup, cards = await _partner_view(sf, user.id, callback_data.trade_id)
        await show(query, text, markup, visual="trade", cards=cards)


@router.callback_query(TradeCb.filter(F.action == "send"))
async def on_send(query: CallbackQuery, callback_data: TradeCb, sf, user: User) -> None:
    try:
        async with sf() as session, session.begin():
            trade = await trades.propose(
                session, user.id, callback_data.trade_id, datetime.now(UTC)
            )
            v = await trades.view(session, trade.id)
    except GameError as exc:
        await query.answer(exc.message, show_alert=True)
        return
    await query.answer("Предложение отправлено")
    await show(
        query,
        texts.icon("cards", "🃏") + HEAD + f"Вы даёте:\n{_list(v.take)}\n\nЗа:\n{_list(v.give)}\n\n"
        f"Ждём ответа {texts.name(v.owner)}.",
        keyboards.back_to_menu(),
        visual="trade",
        cards=v.give + v.take,
    )
    text = (
        texts.icon("cards", "🃏")
        + "<b>Предложение обмена</b>\n\n"
        + f"{texts.name(v.partner)} даёт:\n{_list(v.take)}\n\nЗа ваши:\n{_list(v.give)}"
    )
    await _send_photo(
        query.bot, v.owner.tg_id, text, v.give + v.take, keyboards.trade_decide(trade.id)
    )


@router.callback_query(TradeCb.filter(F.action.in_({"yes", "no"})))
async def on_decide(query: CallbackQuery, callback_data: TradeCb, sf, user: User) -> None:
    accept = callback_data.action == "yes"
    try:
        async with sf() as session, session.begin():
            v = await trades.decide(
                session, user.id, callback_data.trade_id, accept, datetime.now(UTC)
            )
    except GameError as exc:
        await query.answer(exc.message, show_alert=True)
        return
    await query.answer("Обмен состоялся" if accept else "Отказано")
    if accept:
        mine = f"Обмен состоялся. Вы получили:\n{_list(v.take)}"
        theirs = f"Обмен состоялся. Вы получили:\n{_list(v.give)}"
    else:
        mine = "Вы отказались от обмена."
        theirs = f"{texts.name(v.owner)} отказался от обмена."
    await show(
        query,
        texts.icon("cards", "🃏") + mine,
        keyboards.back_to_menu(),
        visual="trade",
        cards=v.take if accept else v.give + v.take,
    )
    await _send_photo(
        query.bot,
        v.partner.tg_id,
        texts.icon("cards", "🃏") + theirs,
        v.give if accept else v.take,
        keyboards.back_to_menu(),
    )


@router.callback_query(TradeCb.filter(F.action == "cancel"))
async def on_cancel(query: CallbackQuery, callback_data: TradeCb, sf, user: User) -> None:
    try:
        async with sf() as session, session.begin():
            await trades.cancel(session, user.id, callback_data.trade_id)
    except GameError as exc:
        await query.answer(exc.message, show_alert=True)
        return
    await query.answer("Обмен отменён")
    await show(query, "Обмен отменён.", keyboards.back_to_menu(), visual=None)
