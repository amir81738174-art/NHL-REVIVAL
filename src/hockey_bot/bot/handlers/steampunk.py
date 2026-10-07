"""Event «Steampunk»: main screen, pack for gears, equipment, craft, early access bundle."""

from __future__ import annotations

from datetime import UTC, datetime

from aiogram import F
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from hockey_bot.bot import keyboards, texts
from hockey_bot.bot.callbacks import MenuCb
from hockey_bot.bot.presentation import show
from hockey_bot.bot.routes import RouteTable
from hockey_bot.db.models import CardTemplate, User, UserCard
from hockey_bot.game import economy
from hockey_bot.game import steampunk as sp
from hockey_bot.game.cards import _owned, get_lineup
from hockey_bot.game.errors import GameError

router = RouteTable("steampunk")


async def _answer(target, text: str | None = None, alert: bool = False) -> None:
    if isinstance(target, CallbackQuery):
        await target.answer(text, show_alert=alert)


async def _main(target, sf, user: User, note: str = "") -> None:
    now = datetime.now(UTC)
    if not sp.is_visible(now):
        await _answer(target, "Ивент «Стимпанк» сейчас не идёт.", True)
        if isinstance(target, Message):
            await target.answer("Ивент «Стимпанк» сейчас не идёт.")
        return
    async with sf() as session, session.begin():
        view = await sp.view(session, user.id, now)
    await _answer(target)
    text = texts.steampunk_text(view, now)
    if note:
        text = note + "\n\n" + text
    await show(
        target,
        text,
        keyboards.steampunk(view.active, sp.bundle_state(now)),
        visual="steampunk",
    )


@router.message(Command("steampunk", "sp"))
async def cmd_sp(message: Message, sf, user: User) -> None:
    await _main(message, sf, user)


@router.callback_query(MenuCb.filter(F.action == "sp"))
async def on_sp(query: CallbackQuery, sf, user: User) -> None:
    await _main(query, sf, user)


@router.callback_query(MenuCb.filter(F.action == "sp_bp"))
async def on_blueprint(query: CallbackQuery, sf, user: User) -> None:
    try:
        async with sf() as session, session.begin():
            await sp.buy_blueprint(session, await session.get(User, user.id), datetime.now(UTC))
    except GameError as exc:
        await query.answer(exc.message, show_alert=True)
        return
    await query.answer("+1 чертёж")
    await _main(query, sf, user, "Куплен чертёж.")


@router.callback_query(MenuCb.filter(F.action == "sp_card"))
async def on_card(query: CallbackQuery, sf, user: User) -> None:
    from hockey_bot.bot.handlers.collection import _choose_screen

    try:
        async with sf() as session, session.begin():
            pack_id = await sp.buy_card(
                session, await session.get(User, user.id), datetime.now(UTC)
            )
    except GameError as exc:
        await query.answer(exc.message, show_alert=True)
        return
    await query.answer("Выберите карту")
    await _choose_screen(query, sf, user, pack_id, "", 0)


@router.callback_query(MenuCb.filter(F.action.startswith("sp_buy_")))
async def on_buy_gear(query: CallbackQuery, callback_data: MenuCb, sf, user: User) -> None:
    code = callback_data.action[7:]
    try:
        async with sf() as session, session.begin():
            got = await sp.buy_gear(
                session, await session.get(User, user.id), code, datetime.now(UTC)
            )
    except GameError as exc:
        await query.answer(exc.message, show_alert=True)
        return
    await query.answer("Куплено")
    await _item(query, sf, user, code, got)


async def _gear(query: CallbackQuery, sf, user: User) -> None:
    async with sf() as session, session.begin():
        view = await sp.view(session, user.id, datetime.now(UTC))
    await show(
        query,
        texts.steampunk_gear_text(view),
        keyboards.steampunk_gear(view.items),
        visual="sp_gear",
    )


@router.callback_query(MenuCb.filter(F.action == "sp_gear"))
async def on_gear(query: CallbackQuery, sf, user: User) -> None:
    await query.answer()
    await _gear(query, sf, user)


async def _item(query: CallbackQuery, sf, user: User, code: str, note: str = "") -> None:
    async with sf() as session, session.begin():
        view = await sp.view(session, user.id, datetime.now(UTC))
    item = next(((c, t, card) for c, t, card in view.items if c == code), None)
    if item is None:
        await _gear(query, sf, user)
        return
    _, tier, card = item
    text = texts.steampunk_item_text(code, tier, card)
    if note:
        text = note + "\n\n" + text
    await show(query, text, keyboards.steampunk_item(code, tier, bool(card)), visual="sp_gear")


@router.callback_query(MenuCb.filter(F.action.startswith("sp_g_")))
async def on_item(query: CallbackQuery, callback_data: MenuCb, sf, user: User) -> None:
    await query.answer()
    await _item(query, sf, user, callback_data.action[5:])


@router.callback_query(MenuCb.filter(F.action.startswith("sp_on_")))
async def on_choose(query: CallbackQuery, callback_data: MenuCb, sf, user: User) -> None:
    code = callback_data.action[6:]
    async with sf() as session:
        lineup = await get_lineup(session, user.id)
    await query.answer()
    await show(
        query,
        texts.icon("lineup", "🏒") + f"<b>{sp.gear_name(code)}</b>\n\nНа какую карточку надеть?",
        keyboards.steampunk_cards(code, lineup),
        visual="lineup",
        cards=list(lineup.items()),
    )


@router.callback_query(MenuCb.filter(F.action.startswith("sp_w_")))
async def on_wear(query: CallbackQuery, callback_data: MenuCb, sf, user: User) -> None:
    code, _, card_id = callback_data.action[5:].rpartition("_")
    try:
        async with sf() as session, session.begin():
            await sp.equip(session, user.id, code, int(card_id))
    except (GameError, ValueError) as exc:
        await query.answer(getattr(exc, "message", "Не получилось."), show_alert=True)
        return
    await query.answer("Надето")
    await _item(query, sf, user, code)


@router.callback_query(MenuCb.filter(F.action.startswith("sp_off_")))
async def on_off(query: CallbackQuery, callback_data: MenuCb, sf, user: User) -> None:
    code = callback_data.action[7:]
    try:
        async with sf() as session, session.begin():
            await sp.unequip(session, user.id, code)
    except GameError as exc:
        await query.answer(exc.message, show_alert=True)
        return
    await query.answer("Снято")
    await _item(query, sf, user, code)


@router.callback_query(MenuCb.filter(F.action.startswith("sp_up_")))
async def on_upgrade(query: CallbackQuery, callback_data: MenuCb, sf, user: User) -> None:
    code = callback_data.action[6:]
    try:
        async with sf() as session, session.begin():
            tier = await sp.upgrade(session, user.id, code)
    except GameError as exc:
        await query.answer(exc.message, show_alert=True)
        return
    await query.answer("Улучшено")
    await _item(query, sf, user, code, f"Улучшено: {sp.gear_title(code, tier)}")


async def _craft(query: CallbackQuery, sf, user: User, note: str = "") -> None:
    async with sf() as session, session.begin():
        view = await sp.view(session, user.id, datetime.now(UTC))
        cards = []
        for tid, *_ in economy.SP_CRAFT:
            tpl = await session.get(CardTemplate, tid)
            if tpl is not None:
                cards.append(_owned(UserCard(id=0, template_id=tid, level=0, source=""), tpl))
    text = texts.steampunk_craft_text(view)
    if note:
        text = note + "\n\n" + text
    await show(query, text, keyboards.steampunk_craft(view.crafted), visual="sp_craft", cards=cards)


@router.callback_query(MenuCb.filter(F.action == "sp_craft"))
async def on_craft_screen(query: CallbackQuery, sf, user: User) -> None:
    await query.answer()
    await _craft(query, sf, user)


@router.callback_query(MenuCb.filter(F.action.startswith("sp_c_")))
async def on_craft(query: CallbackQuery, callback_data: MenuCb, sf, user: User) -> None:
    try:
        async with sf() as session, session.begin():
            fresh = await session.get(User, user.id, with_for_update=True)
            got = await sp.craft(session, fresh, int(callback_data.action[5:]))
    except (GameError, ValueError) as exc:
        await query.answer(getattr(exc, "message", "Не получилось."), show_alert=True)
        return
    await query.answer("Карта собрана")
    await _craft(query, sf, user, f"Собрано: {got}")


@router.callback_query(MenuCb.filter(F.action == "sp_bundle"))
async def on_bundle(query: CallbackQuery, sf, user: User) -> None:
    await query.answer()
    await show(
        query,
        texts.steampunk_bundle_text(sp.bundle_state()),
        keyboards.steampunk_bundle(),
        visual="steampunk",
    )


@router.callback_query(MenuCb.filter(F.action == "sp_buy"))
async def on_buy(query: CallbackQuery) -> None:
    await query.answer("Оплата будет доступна позже.", show_alert=True)
