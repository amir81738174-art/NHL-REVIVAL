"""«Кузня» (game/forge.py): the shop of the pass season for runes and coins."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from html import escape

from aiogram import F
from aiogram.filters import Command
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message

from hockey_bot.bot import texts
from hockey_bot.bot.callbacks import MenuCb
from hockey_bot.bot.keyboards import _btn
from hockey_bot.bot.presentation import show
from hockey_bot.bot.routes import RouteTable
from hockey_bot.db.models import User
from hockey_bot.game import forge
from hockey_bot.game.errors import GameError

router = RouteTable("forge")


def screen_text(v: forge.View, user: User, note: str = "") -> str:
    head = texts.icon("gift", "⚒") + "<b>Кузня</b>"
    if v.season is None:
        return head + "\n\nКузня открыта во время сезона FACEOFF Pass. Новый сезон скоро."
    burn = (v.season.ends_at + timedelta(hours=3)).strftime("%d.%m")
    lines = [
        head + f" · сезон «{escape(v.season.title)}»",
        "",
        f"Руны: <b>{v.runes}</b> · монеты: <b>{user.coins}</b>",
        f"Руны дают уровни пасса: бесплатный +10, Pass+ ещё +20, бонусный уровень +30. "
        f"Сгорают {burn}.",
        "",
    ]
    for g in v.goods:
        price = f"{g.runes} рун" + (f" или {g.coins} монет" if g.coins else "")
        lines.append(f"<b>{escape(g.title)}</b> — {price} · осталось {g.left} из {g.limit}")
    if note:
        lines += ["", note]
    return "\n".join(lines)


def screen_kb(v: forge.View) -> InlineKeyboardMarkup:
    rows = []
    for g in v.goods:
        if not g.left:
            continue
        row = [_btn(f"{g.title} · {g.runes} рун", MenuCb(action=f"fg_{g.code}_r"), "gift")]
        if g.coins:
            row = [
                _btn(f"{g.runes} рун", MenuCb(action=f"fg_{g.code}_r"), "gift", "success"),
                _btn(f"{g.coins} монет", MenuCb(action=f"fg_{g.code}_c"), "coin"),
            ]
            rows.append([_btn(g.title, MenuCb(action="forge"))])
        rows.append(row)
    rows.append(
        [_btn("FACEOFF Pass", MenuCb(action="pass"), "pass"), _btn("Меню", MenuCb(action="main"))]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def open_screen(target, sf, user: User, note: str = "") -> None:
    async with sf() as session:
        fresh = await session.get(User, user.id)
        v = await forge.view(session, user.id, datetime.now(UTC))
    if isinstance(target, CallbackQuery):
        await target.answer()
    await show(target, screen_text(v, fresh or user, note), screen_kb(v), visual="list")


@router.message(Command("forge"))
async def cmd_forge(message: Message, sf, user: User) -> None:
    await open_screen(message, sf, user)


@router.callback_query(MenuCb.filter(F.action == "forge"))
async def on_forge(query: CallbackQuery, sf, user: User) -> None:
    await open_screen(query, sf, user)


@router.callback_query(MenuCb.filter(F.action.startswith("fg_")))
async def on_buy(query: CallbackQuery, callback_data: MenuCb, sf, user: User) -> None:
    code, _, cur = callback_data.action[3:].rpartition("_")
    currency = {"r": "runes", "c": "coins"}.get(cur, "")
    try:
        async with sf() as session, session.begin():
            fresh = await session.get(User, user.id)
            got = await forge.buy(session, fresh, code, currency, datetime.now(UTC))
    except GameError as exc:
        await query.answer(exc.message, show_alert=True)
        return
    note = texts.icon("check", "✅") + f"Получено: {escape(got)}"
    await open_screen(query, sf, user, note)
