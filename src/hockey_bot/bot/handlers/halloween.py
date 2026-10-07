"""Halloween event «Haunted Ice»: boss screen, boss fights, daily chest, damage leaderboard."""

from __future__ import annotations

import random
from datetime import UTC, datetime
from html import escape

from aiogram import F
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from hockey_bot.bot import keyboards, texts
from hockey_bot.bot.callbacks import MenuCb
from hockey_bot.bot.presentation import show
from hockey_bot.bot.routes import RouteTable
from hockey_bot.db.models import User
from hockey_bot.game import antibot, halloween
from hockey_bot.game.errors import GameError

router = RouteTable("halloween")


async def _screen(target, sf, user: User, note: str | None = None) -> None:
    now = datetime.now(UTC)
    async with sf() as session, session.begin():
        view = await halloween.view(session, user, now)
    text = texts.halloween_text(view)
    if note:
        text = note + "\n\n" + text
    if isinstance(target, CallbackQuery):
        await target.answer()
    await show(
        target,
        text,
        keyboards.halloween(view.state == "active", view.chest_ready, halloween.bundle_state(now)),
        visual="halloween",
    )


@router.message(Command("halloween", "hw"))
async def cmd_hw(message: Message, sf, user: User) -> None:
    await _screen(message, sf, user)


@router.callback_query(MenuCb.filter(F.action == "hw"))
async def on_hw(query: CallbackQuery, sf, user: User) -> None:
    await _screen(query, sf, user)


@router.callback_query(MenuCb.filter(F.action == "hw_chest"))
async def on_chest(query: CallbackQuery, sf, user: User) -> None:
    try:
        async with sf() as session, session.begin():
            fresh = await session.get(User, user.id)
            got = await halloween.open_chest(session, fresh, datetime.now(UTC))
    except GameError as exc:
        await query.answer(exc.message, show_alert=True)
        return
    await query.answer(f"Сундук: {got}", show_alert=True)
    await _screen(query, sf, user, note=texts.icon("packs", "🎁") + f"Из сундука: {got}")


@router.callback_query(MenuCb.filter(F.action == "hw_top"))
async def on_top(query: CallbackQuery, sf, user: User) -> None:
    now = datetime.now(UTC)
    async with sf() as session:
        act = halloween.act_at(now)
        if halloween.is_final(now):
            rows = await halloween.final_ranking(session, 10)
            title = "Ночь Мёртвых · урон по Королю Тумана"
        else:
            rows = await halloween.act_ranking(session, act.number if act else 1, 10)
            title = f"Урон по боссу · акт {act.number if act else 1}"
        names = {
            u.id: u.display_name for u in [await session.get(User, uid) for uid, _ in rows] if u
        }
    lines = [f"<b>{title}</b>", ""] + [
        f"{i}. {escape(names.get(uid, '—'))} — {dmg}" + (" ← вы" if uid == user.id else "")
        for i, (uid, dmg) in enumerate(rows, 1)
    ]
    if not rows:
        lines.append("Пока никто не нанёс урона.")
    await query.answer()
    await show(query, "\n".join(lines), keyboards.halloween(True, False), visual="screen")


@router.callback_query(MenuCb.filter(F.action == "hw_fight"))
async def on_fight(query: CallbackQuery, sf, settings, runner, notifier, user: User) -> None:
    now = datetime.now(UTC)
    try:
        async with sf() as session, session.begin():
            match = await halloween.start_boss_match(
                session, user.id, runner.timing, now, random.SystemRandom()
            )
    except antibot.CheckRequired:
        from hockey_bot.bot.humancheck import send_prompt

        await query.answer()
        await send_prompt(query.bot, sf, settings, user, force=True)
        return
    except GameError as exc:
        await query.answer(exc.message, show_alert=True)
        return
    name, ovr, _ = halloween.boss_now(now)
    await query.answer("Бой начинается")
    await show(query, texts.hw_boss_text(name, ovr), None, visual="hw_boss")
    await notifier.match_started(match.id)
    runner.wake()


@router.callback_query(MenuCb.filter(F.action == "hw_bundle"))
async def on_bundle(query: CallbackQuery) -> None:
    await query.answer()
    await show(
        query,
        texts.halloween_bundle_text(halloween.bundle_state()),
        keyboards.halloween_bundle(),
        visual="screen",
    )


@router.callback_query(MenuCb.filter(F.action == "hw_buy"))
async def on_buy(query: CallbackQuery) -> None:
    await query.answer("Оплата будет доступна позже.", show_alert=True)
