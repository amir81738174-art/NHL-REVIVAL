"""Predictions on real games are closed (the payment provider treats them as betting)."""

from __future__ import annotations

from aiogram import F
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from hockey_bot.bot.callbacks import MenuCb, PredCb
from hockey_bot.bot.routes import RouteTable

router = RouteTable("predict")
PER_PAGE = 6


CLOSED = (
    "Прогнозы закрыты. Все прогнозы, которые вы уже сделали, рассчитаются и принесут награды. "
    "Вместо прогнозов теперь «Оформление» — в «Магазине»."
)


@router.message(Command("predict"))
async def cmd_predict(message: Message) -> None:
    await message.answer(CLOSED)


@router.callback_query(MenuCb.filter(F.action == "predict"))
async def on_predict(query: CallbackQuery) -> None:
    await query.answer(CLOSED, show_alert=True)


@router.callback_query(PredCb.filter())
async def on_pred(query: CallbackQuery) -> None:
    await query.answer(CLOSED, show_alert=True)
