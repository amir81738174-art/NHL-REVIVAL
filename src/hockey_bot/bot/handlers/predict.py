"""Prediction Pass screen: free predictions on real NHL/KHL games."""

from __future__ import annotations

from datetime import UTC, datetime

from aiogram import F
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from hockey_bot.bot import keyboards, texts
from hockey_bot.bot.callbacks import MenuCb, PredCb
from hockey_bot.bot.presentation import show
from hockey_bot.bot.routes import RouteTable
from hockey_bot.db.models import User
from hockey_bot.game import predictions
from hockey_bot.game.errors import GameError

router = RouteTable("predict")
PER_PAGE = 6


async def _screen(sf, user: User, page: int):
    now = datetime.now(UTC)
    async with sf() as session:
        view = await predictions.pass_view(session, user.id, now)
        rows = await predictions.upcoming(session, user.id, now)
    pages = max(1, (len(rows) + PER_PAGE - 1) // PER_PAGE)
    page = min(max(0, page), pages - 1)
    chunk = rows[page * PER_PAGE : (page + 1) * PER_PAGE]
    return texts.predict_text(view, chunk, page, pages), keyboards.predictions(chunk, page, pages)


@router.message(Command("predict"))
async def cmd_predict(message: Message, sf, user: User) -> None:
    text, markup = await _screen(sf, user, 0)
    await show(message, text, markup, visual="predict")


@router.callback_query(MenuCb.filter(F.action == "predict"))
async def on_predict(query: CallbackQuery, sf, user: User) -> None:
    await query.answer()
    text, markup = await _screen(sf, user, 0)
    await show(query, text, markup, visual="predict")


@router.callback_query(PredCb.filter())
async def on_pred(query: CallbackQuery, callback_data: PredCb, sf, user: User) -> None:
    if callback_data.action == "vs":
        await query.answer("Нажмите на команду, которая, по-вашему, победит.")
        return
    if callback_data.action == "pick":
        try:
            async with sf() as session, session.begin():
                match = await predictions.set_pick(
                    session,
                    user.id,
                    callback_data.match_id,
                    callback_data.pick,
                    datetime.now(UTC),
                )
        except GameError as exc:
            await query.answer(exc.message, show_alert=True)
            return
        name = match.home_name if callback_data.pick == "home" else match.away_name
        await query.answer(f"Прогноз: {name}")
    else:
        await query.answer()
    text, markup = await _screen(sf, user, callback_data.page)
    await show(query, text, markup, visual="predict")
