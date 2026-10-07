"""Credits: the road of cards, choosing the target, taking the card."""

from __future__ import annotations

from aiogram import F
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from hockey_bot.bot import keyboards, texts
from hockey_bot.bot.callbacks import MenuCb
from hockey_bot.bot.presentation import show
from hockey_bot.bot.routes import RouteTable
from hockey_bot.db.models import User, UserCard
from hockey_bot.game import credits
from hockey_bot.game.cards import _owned
from hockey_bot.game.errors import GameError

router = RouteTable("credits")


async def _screen(target, sf, user: User, note: str = "", page: int | None = None) -> None:
    async with sf() as session, session.begin():
        fresh = await session.get(User, user.id, with_for_update=True)
        await credits.sync(session, fresh)
        view = await credits.view(session, fresh, page)
    text = texts.credits_text(view)
    if note:
        text = note + "\n\n" + text
    if isinstance(target, CallbackQuery):
        await target.answer()
    # the target first, then the cards of this page
    road = ([view.target] if view.target else []) + [c for _, c in view.shown]
    cards = [
        _owned(UserCard(id=0, template_id=c.template.id, level=0, source=""), c.template)
        for c in road
    ]
    await show(target, text, keyboards.credits(view), visual="credits", cards=cards)


@router.message(Command("credits"))
async def cmd_credits(message: Message, sf, user: User) -> None:
    await _screen(message, sf, user)


@router.callback_query(MenuCb.filter(F.action == "credits"))
async def on_credits(query: CallbackQuery, sf, user: User) -> None:
    await _screen(query, sf, user)


@router.callback_query(MenuCb.filter(F.action.startswith("cr_p_")))
async def on_page(query: CallbackQuery, callback_data: MenuCb, sf, user: User) -> None:
    try:
        page = int(callback_data.action[5:])
    except ValueError:
        page = 0
    await _screen(query, sf, user, page=page)


@router.callback_query(MenuCb.filter(F.action.startswith("cr_t_")))
async def on_target(query: CallbackQuery, callback_data: MenuCb, sf, user: User) -> None:
    try:
        async with sf() as session, session.begin():
            fresh = await session.get(User, user.id, with_for_update=True)
            road = await credits.road(session, user.id)
            idx = int(callback_data.action[5:])
            if not 0 <= idx < len(road):
                raise GameError("Этой карты нет на дороге.")
            card = await credits.choose(session, fresh, road[idx].template.id)
    except (GameError, ValueError) as exc:
        await query.answer(getattr(exc, "message", "Не получилось."), show_alert=True)
        return
    t = card.template
    await _screen(
        query, sf, user, f"Цель: {credits.name(t.last_name)} {t.base_ovr}.", idx // credits.PAGE
    )


@router.callback_query(MenuCb.filter(F.action == "cr_claim"))
async def on_claim(query: CallbackQuery, sf, user: User) -> None:
    try:
        async with sf() as session, session.begin():
            fresh = await session.get(User, user.id, with_for_update=True)
            card = await credits.claim(session, fresh)
    except GameError as exc:
        await query.answer(exc.message, show_alert=True)
        return
    await query.answer("Карта ваша")
    await show(
        query,
        texts.icon("cards", "🃏")
        + f"<b>Карта за кредиты</b>\n\n{credits.name(card.first_name)} {credits.name(card.last_name)} {card.base_ovr}",
        keyboards.credits_done(),
        visual="card",
        cards=[card],
    )
