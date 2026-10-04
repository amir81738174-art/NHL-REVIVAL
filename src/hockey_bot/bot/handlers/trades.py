"""Card trades: offer by link, the friend picks a card, the owner accepts or declines."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from html import escape

from aiogram import F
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
PREFIX = "tr_"


def _rules() -> str:
    return (
        f"Обмен один на один. Карточку можно отдать через {economy.TRADE_MIN_MATCHES} "
        "сыгранных матчей после её получения, не из состава; эксклюзивы NHL Make не "
        f"обмениваются. Не больше {economy.TRADES_PER_DAY} обменов в день. Уровень и опыт "
        "переходят вместе с карточкой, очки карты обнуляются."
    )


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


async def offer_prompt(message: Message, sf, user: User, token: str) -> None:
    now = datetime.now(UTC)
    try:
        async with sf() as session:
            trade, card, owner = await trades.offer_view(session, token, now)
            fresh = await session.get(User, user.id)
            mine = await trades.tradable_cards(session, fresh or user)
    except GameError as exc:
        await message.answer(exc.message, reply_markup=keyboards.back_to_menu())
        return
    if trade.from_user_id == user.id:
        await message.answer("Это ваше предложение — отправьте ссылку другу.")
        return
    head = (
        texts.icon("cards", "🃏")
        + f"<b>Обмен</b>\n\n{texts.name(owner)} предлагает: {texts.card_line(card)}\n\n"
    )
    if not mine:
        text = head + "У вас пока нет карточек для обмена.\n\n" + _rules()
        await show(message, text, keyboards.back_to_menu(), visual="trade", cards=[card])
        return
    text = head + "Выберите, что дадите взамен:\n\n" + _rules()
    await show(message, text, keyboards.trade_pick(trade.id, mine), visual="trade", cards=[card])


@router.callback_query(TradeCb.filter(F.action == "offer"))
async def on_offer(query: CallbackQuery, callback_data: TradeCb, sf, user: User, bot_username: str):
    try:
        async with sf() as session, session.begin():
            trade = await trades.create_offer(
                session, user.id, callback_data.card_id, datetime.now(UTC)
            )
            _, card = await trades._owned_card(session, trade.from_card_id)
    except GameError as exc:
        await query.answer(exc.message, show_alert=True)
        return
    await query.answer()
    link = f"https://t.me/{bot_username}?start={PREFIX}{trade.token}"
    text = (
        texts.icon("cards", "🃏") + f"<b>Обмен</b>\n\nВы отдаёте: {texts.card_line(card)}\n\n"
        f"Отправьте ссылку другу — он выберет карточку взамен, а вы решите, соглашаться ли.\n"
        f"Ссылка действует {economy.TRADE_OFFER_HOURS} ч:\n{link}"
    )
    await show(query, text, keyboards.trade_offer(link, trade.id), visual="trade", cards=[card])


@router.callback_query(TradeCb.filter(F.action == "pick"))
async def on_pick(query: CallbackQuery, callback_data: TradeCb, sf, user: User) -> None:
    try:
        async with sf() as session, session.begin():
            trade = await trades.propose(
                session, user.id, callback_data.trade_id, callback_data.card_id, datetime.now(UTC)
            )
            _, give = await trades._owned_card(session, trade.from_card_id)
            _, get = await trades._owned_card(session, callback_data.card_id)
            owner = await session.get(User, trade.from_user_id)
            partner = await session.get(User, user.id)
    except GameError as exc:
        await query.answer(exc.message, show_alert=True)
        return
    await query.answer("Предложение отправлено")
    await show(
        query,
        texts.icon("cards", "🃏") + f"<b>Обмен</b>\n\nВы предложили {texts.card_line(get)} "
        f"за {texts.card_line(give)}.\nЖдём ответа {texts.name(owner)}.",
        keyboards.back_to_menu(),
        visual="trade",
        cards=[get, give],
    )
    text = (
        texts.icon("cards", "🃏")
        + f"<b>Предложение обмена</b>\n\n{texts.name(partner)} даёт {texts.card_line(get)}\n"
        f"за вашу {texts.card_line(give)}"
    )
    await _send_photo(query.bot, owner.tg_id, text, [give, get], keyboards.trade_decide(trade.id))


@router.callback_query(TradeCb.filter(F.action.in_({"yes", "no"})))
async def on_decide(query: CallbackQuery, callback_data: TradeCb, sf, user: User) -> None:
    accept = callback_data.action == "yes"
    try:
        async with sf() as session, session.begin():
            trade, give, get = await trades.decide(
                session, user.id, callback_data.trade_id, accept, datetime.now(UTC)
            )
            partner = await session.get(User, trade.to_user_id)
    except GameError as exc:
        await query.answer(exc.message, show_alert=True)
        return
    await query.answer("Обмен состоялся" if accept else "Отказано")
    if accept:
        mine = f"Обмен состоялся: вы получили {texts.card_line(get)}."
        theirs = f"Обмен состоялся: вы получили {texts.card_line(give)}."
    else:
        mine = "Вы отказались от обмена."
        theirs = f"Обмен отклонён: {texts.card_line(give)} осталась у владельца."
    await show(
        query,
        texts.icon("cards", "🃏") + mine,
        keyboards.back_to_menu(),
        visual="trade",
        cards=[get] if accept else [give, get],
    )
    await _send_photo(
        query.bot,
        partner.tg_id,
        texts.icon("cards", "🃏") + theirs,
        [give] if accept else [get],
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
    await show(query, escape("Обмен отменён."), keyboards.back_to_menu(), visual=None)
