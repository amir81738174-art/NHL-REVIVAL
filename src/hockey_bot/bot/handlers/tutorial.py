"""Tutorial: the current step, its reward, skip (/tutorial and the menu button)."""

from __future__ import annotations

from aiogram import F
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from hockey_bot.bot import keyboards, texts
from hockey_bot.bot.callbacks import MenuCb
from hockey_bot.bot.presentation import show
from hockey_bot.bot.routes import RouteTable
from hockey_bot.db.models import User
from hockey_bot.game import tutorial
from hockey_bot.game.errors import GameError

router = RouteTable("tutorial")


async def menu_label(sf, user: User) -> str | None:
    """Label of the tutorial button in the main menu, None when the tutorial is not offered."""
    async with sf() as session:
        fresh = await session.get(User, user.id)
        view = await tutorial.view(session, fresh or user)
    if view is None:
        return None
    total = len(tutorial.STEPS)
    if view.done:
        return f"Обучение · награда за шаг {view.step + 1}"
    return f"Обучение · шаг {view.step + 1} из {total}"


async def show_step(target, sf, user: User, note: str = "") -> None:
    async with sf() as session:
        fresh = await session.get(User, user.id)
        view = await tutorial.view(session, fresh or user)
    await show(target, texts.tutorial_text(view, note), keyboards.tutorial(view), visual="list")


@router.message(Command("tutorial"))
async def cmd_tutorial(message: Message, sf, user: User) -> None:
    await show_step(message, sf, user)


@router.callback_query(MenuCb.filter(F.action == "tut"))
async def on_tutorial(query: CallbackQuery, sf, user: User) -> None:
    await query.answer()
    await show_step(query, sf, user)


@router.callback_query(MenuCb.filter(F.action == "tut_claim"))
async def on_claim(query: CallbackQuery, sf, user: User) -> None:
    try:
        async with sf() as session, session.begin():
            fresh = await session.get(User, user.id, with_for_update=True)
            _, reward = await tutorial.claim(session, fresh)
    except GameError as exc:
        await query.answer(exc.message, show_alert=True)
        return
    await query.answer(f"Награда: {reward}")
    await show_step(query, sf, user, texts.icon("gift", "🎁") + f"Награда за шаг: {reward}")


@router.callback_query(MenuCb.filter(F.action == "tut_skip"))
async def on_skip(query: CallbackQuery, sf, user: User) -> None:
    async with sf() as session, session.begin():
        await tutorial.skip(session, user.id)
    await query.answer("Обучение пропущено")
    await show(
        query,
        texts.icon("help", "❓")
        + "Обучение пропущено. Правила всегда под рукой: меню → «Правила».",
        keyboards.main_menu(),
        visual="list",
    )
