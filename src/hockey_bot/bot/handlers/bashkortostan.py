"""Event «Земля Салавата»: progress to Marat Khusnutdinov (25 wins) and the claim."""

from __future__ import annotations

from datetime import UTC, datetime

from aiogram import F
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from hockey_bot.bot import keyboards, texts
from hockey_bot.bot.callbacks import MenuCb
from hockey_bot.bot.presentation import show
from hockey_bot.bot.routes import RouteTable
from hockey_bot.db.models import User
from hockey_bot.game import bashkortostan
from hockey_bot.game.errors import GameError

router = RouteTable("bashkortostan")


async def _screen(target, sf, user: User, note: str | None = None) -> None:
    async with sf() as session:
        view = await bashkortostan.view(session, user, datetime.now(UTC))
    text = texts.bashkortostan_event_text(view)
    if note:
        text = note + "\n\n" + text
    if isinstance(target, CallbackQuery):
        await target.answer()
    await show(target, text, keyboards.bashkortostan(view), visual="bashkortostan")


@router.message(Command("salavat"))
async def cmd_salavat(message: Message, sf, user: User) -> None:
    await _screen(message, sf, user)


@router.callback_query(MenuCb.filter(F.action == "bs"))
async def on_screen(query: CallbackQuery, sf, user: User) -> None:
    await _screen(query, sf, user)


@router.callback_query(MenuCb.filter(F.action == "bs_claim"))
async def on_claim(query: CallbackQuery, sf, user: User) -> None:
    # the server re-checks the goal and the one-time grant; a repeated press gets an alert
    try:
        async with sf() as session, session.begin():
            fresh = await session.get(User, user.id, with_for_update=True)
            got = await bashkortostan.claim(session, fresh, datetime.now(UTC))
    except GameError as exc:
        await query.answer(exc.message, show_alert=True)
        return
    await _screen(query, sf, user, f"Получено: {got}")
