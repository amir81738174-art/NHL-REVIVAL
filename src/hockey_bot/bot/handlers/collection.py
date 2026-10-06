"""Lineup, collection, card upgrades/quick sell and packs."""

from __future__ import annotations

from datetime import UTC, datetime

from aiogram import F
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message
from sqlalchemy import select

from hockey_bot.bot import keyboards, texts
from hockey_bot.bot.callbacks import CardCb, CardsCb, MenuCb, PackCb, PickCb, SlotCb
from hockey_bot.bot.presentation import show
from hockey_bot.bot.routes import RouteTable
from hockey_bot.db.models import LineupSlot, User
from hockey_bot.game import cards, economy, packs, quests, trades
from hockey_bot.game.errors import GameError

router = RouteTable("collection")
PER_PAGE = 6


async def _need_side(target, user: User) -> bool:
    if user.side is None:
        if isinstance(target, CallbackQuery):
            await target.answer("Сначала выберите сторону: /start", show_alert=True)
        else:
            await target.answer("Сначала выберите сторону: /start")
        return True
    return False


async def _lineup_screen(sf, user_id: int):
    async with sf() as session:
        lineup = await cards.get_lineup(session, user_id)
    return (
        texts.lineup_text(lineup, cards.lineup_strength(lineup)),
        keyboards.lineup(lineup),
        [(slot, lineup.get(slot)) for slot in texts.SLOT_NAMES],
    )


@router.message(Command("lineup"))
async def cmd_lineup(message: Message, sf, user: User) -> None:
    if await _need_side(message, user):
        return
    text, markup, lineup = await _lineup_screen(sf, user.id)
    await show(message, text, markup, visual="lineup", cards=lineup)


@router.callback_query(MenuCb.filter(F.action == "lineup"))
async def on_lineup(query: CallbackQuery, sf, user: User) -> None:
    if await _need_side(query, user):
        return
    await query.answer()
    text, markup, lineup = await _lineup_screen(sf, user.id)
    await show(query, text, markup, visual="lineup", cards=lineup)


@router.callback_query(SlotCb.filter())
async def on_slot(query: CallbackQuery, callback_data: SlotCb, sf, user: User) -> None:
    slot, page = callback_data.slot, max(0, callback_data.page)
    async with sf() as session:
        current = (await cards.get_lineup(session, user.id)).get(slot)
        items, total = await cards.list_cards(
            session, user.id, page * PER_PAGE, PER_PAGE, for_slot=slot
        )
    await query.answer()
    title = texts.SLOT_NAMES.get(slot, slot)
    text = f"<b>{slot} · {title}</b>\nВыберите игрока. Подходящие позиции — в начале списка."
    await show(
        query,
        text,
        keyboards.slot_candidates(
            slot, items, page, total, PER_PAGE, current.id if current else None
        ),
        visual="candidates",
        cards=items,
    )


@router.callback_query(PickCb.filter())
async def on_pick(query: CallbackQuery, callback_data: PickCb, sf, user: User) -> None:
    try:
        async with sf() as session, session.begin():
            await cards.set_slot(session, user.id, callback_data.slot, callback_data.card_id)
    except GameError as exc:
        await query.answer(exc.message, show_alert=True)
        return
    await query.answer("Состав обновлён")
    text, markup, lineup = await _lineup_screen(sf, user.id)
    await show(query, text, markup, visual="lineup", cards=lineup)


async def _cards_screen(sf, user_id: int, page: int):
    async with sf() as session:
        items, total = await cards.list_cards(session, user_id, page * PER_PAGE, PER_PAGE)
    pages = max(1, (total + PER_PAGE - 1) // PER_PAGE)
    text = (
        texts.icon("cards", "🃏")
        + f"<b>Коллекция</b> · {total} карточек · стр. {page + 1}/{pages}\nВыберите карточку."
    )
    return text, keyboards.cards_page(items, page, total, PER_PAGE), items


@router.message(Command("cards"))
async def cmd_cards(message: Message, sf, user: User) -> None:
    text, markup, items = await _cards_screen(sf, user.id, 0)
    await show(message, text, markup, visual="collection", cards=items)


@router.callback_query(CardsCb.filter())
async def on_cards(query: CallbackQuery, callback_data: CardsCb, sf, user: User) -> None:
    await query.answer()
    text, markup, items = await _cards_screen(sf, user.id, max(0, callback_data.page))
    await show(query, text, markup, visual="collection", cards=items)


async def _in_lineup(session, card_id: int) -> bool:
    return (
        await session.scalar(select(LineupSlot).where(LineupSlot.user_card_id == card_id))
        is not None
    )


@router.callback_query(CardCb.filter())
async def on_card(query: CallbackQuery, callback_data: CardCb, sf, user: User) -> None:
    action = callback_data.action
    try:
        if action == "upg":
            async with sf() as session, session.begin():
                card = await cards.upgrade_card(
                    session, user.id, callback_data.card_id, callback_data.level
                )
                await quests.track(session, user, datetime.now(UTC), {"upgrades": 1})
            await query.answer(f"Карточка улучшена до +{card.level}")
        elif action == "sellok":
            async with sf() as session, session.begin():
                price = await cards.quick_sell(session, user.id, callback_data.card_id)
            await query.answer(f"Продано за {price} монет")
            text, markup, items = await _cards_screen(sf, user.id, 0)
            await show(query, text, markup, visual="collection", cards=items)
            return
        async with sf() as session:
            card = await cards.get_card(session, user.id, callback_data.card_id)
            in_lineup = await _in_lineup(session, card.id)
            owner = await session.get(User, user.id)
        reason = trades.lock_reason(card, (owner or user).matches_played)
        trade_note = reason or ("уберите из состава" if in_lineup else "доступен")
        can_trade = reason is None and not in_lineup
    except GameError as exc:
        await query.answer(exc.message, show_alert=True)
        return
    if action == "top":
        from hockey_bot.game import career

        if not career.is_open():
            await query.answer("Скоро!", show_alert=True)
            return
        await query.answer()
        async with sf() as session:
            rows = await career.card_leaderboard(session, card.template_id, 10)
            me = await session.get(User, user.id)
        await show(
            query,
            texts.card_top_text(f"{card.name} · {card.ovr}", rows, me),
            keyboards.InlineKeyboardMarkup(
                inline_keyboard=[
                    [keyboards._btn("К карточке", CardCb(card_id=card.id, action="view"))],
                    [keyboards._btn("Рейтинги", MenuCb(action="top"), "top")],
                ]
            ),
            visual="top",
        )
        return
    if action == "sell":
        await query.answer()
        async with sf() as session:
            needed = await quests.quests_with_card(
                session, user.id, card.template_id, datetime.now(UTC)
            )
        warning = ""
        if needed:
            names = "; ".join(quests.title(q) for q in needed)
            warning = (
                f"\nЭтот игрок нужен для квеста: {names}. "
                "После продажи квест заменится другим, прогресс сбросится."
            )
        await show(
            query,
            texts.card_details(card, in_lineup) + warning + "\n\nПродать эту карточку?",
            keyboards.confirm_sell(card),
            visual="card",
            cards=[card],
        )
        return
    if action == "view":
        await query.answer()
    await show(
        query,
        texts.card_details(card, in_lineup, trade_note),
        keyboards.card_actions(card, in_lineup, can_trade),
        visual="card",
        cards=[card],
    )


async def _packs_screen(sf, user_id: int):
    async with sf() as session:
        unopened = await packs.list_unopened(session, user_id)
        user = await session.get(User, user_id)
    lines = [texts.icon("packs", "📦") + "<b>Паки</b>", ""]
    if unopened:
        lines.append(f"Неоткрытых паков: <b>{len(unopened)}</b>")
    else:
        lines.append("Неоткрытых паков нет.")
    lines.append(
        f"Одна карточка — {economy.SINGLE_PACK_PRICE} монет, пак из 3 карточек — "
        f"{economy.STANDARD_PACK_PRICE} монет. Баланс: {user.coins} монет"
    )
    lines.append(
        f"Каждая {economy.GUARANTEE_EVERY_CARDS}-я карточка из паков — гарантированно "
        f"{economy.GUARANTEE_MIN_OVR}+ на самую слабую позицию вашего звена."
    )
    state = packs.cap_hit_sale_state(datetime.now(UTC))
    if state == "on":
        lines.append(
            f"\n<b>Пак Cap Hit</b> — {economy.CAP_HIT_PACK_PRICE_RUB} ₽ до 2 ноября: 5 карточек, "
            "первая — гарантированно Cap Hit, остальные — Team of the Week, обычные "
            "или ещё Cap Hit."
        )
    elif state == "soon":
        lines.append("\nС 19 октября в магазине — <b>пак Cap Hit</b> с самыми дорогими игроками.")
    rows = [(p.id, packs.PACK_NAMES.get(p.pack_type, p.pack_type)) for p in unopened[:5]]
    return "\n".join(lines), keyboards.packs(rows, can_buy=True, cap_hit=state)


@router.message(Command("packs"))
async def cmd_packs(message: Message, sf, user: User) -> None:
    text, markup = await _packs_screen(sf, user.id)
    await show(message, text, markup, visual="packs")


@router.callback_query(MenuCb.filter(F.action == "packs"))
async def on_packs(query: CallbackQuery, sf, user: User) -> None:
    await query.answer()
    text, markup = await _packs_screen(sf, user.id)
    await show(query, text, markup, visual="packs")


@router.callback_query(PackCb.filter())
async def on_pack(query: CallbackQuery, callback_data: PackCb, sf, user: User) -> None:
    try:
        if callback_data.action == "buy":
            async with sf() as session, session.begin():
                pack_id = await packs.buy_pack_with_coins(
                    session, user.id, callback_data.key, callback_data.kind
                )
            async with sf() as session, session.begin():
                opened = await packs.open_pack(session, user.id, pack_id)
                await quests.track(session, user, datetime.now(UTC), {"packs": 1})
        elif callback_data.action == "caphit":
            state = packs.cap_hit_sale_state(datetime.now(UTC))
            await query.answer(
                "Пак Cap Hit появится 19 октября."
                if state == "soon"
                else "Покупка пака Cap Hit будет доступна позже.",
                show_alert=True,
            )
            return
        elif callback_data.action == "open":
            async with sf() as session, session.begin():
                opened = await packs.open_pack(session, user.id, callback_data.pack_id)
                await quests.track(session, user, datetime.now(UTC), {"packs": 1})
        else:
            await query.answer()
            return
    except GameError as exc:
        await query.answer(exc.message, show_alert=True)
        return
    await query.answer("Пак открыт")
    await show(
        query,
        texts.pack_opened(opened.cards, opened.guaranteed_id, opened.extras),
        keyboards.packs([], can_buy=False),
        visual="pack",
        cards=sorted(opened.cards, key=lambda c: -c.ovr),
    )
