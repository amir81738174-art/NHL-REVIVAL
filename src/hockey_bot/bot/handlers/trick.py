"""«Trick or Treating» (31.10): the street screen, a knock on the next door, the ghost match, top."""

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
from hockey_bot.game import antibot, trick
from hockey_bot.game.errors import GameError

router = RouteTable("trick")


async def _screen(target, sf, user: User, note: str | None = None) -> None:
    now = datetime.now(UTC)
    async with sf() as session:
        view = await trick.view(session, user, now)
    text = texts.trick_text(view, now)
    if note:
        text = note + "\n\n" + text
    if isinstance(target, CallbackQuery):
        await target.answer()
    await show(target, text, keyboards.trick(view), visual="screen")


@router.message(Command("trick"))
async def cmd_trick(message: Message, sf, user: User) -> None:
    await _screen(message, sf, user)


@router.callback_query(MenuCb.filter(F.action == "trick"))
async def on_trick(query: CallbackQuery, sf, user: User) -> None:
    await _screen(query, sf, user)


@router.callback_query(MenuCb.filter(F.action == "trick_knock"))
async def on_knock(query: CallbackQuery, sf, user: User) -> None:
    try:
        async with sf() as session, session.begin():
            fresh = await session.get(User, user.id)
            got = await trick.knock(session, fresh, datetime.now(UTC))
    except GameError as exc:
        await query.answer(exc.message, show_alert=True)
        return
    note = texts.trick_knock_text(got)
    await query.answer(texts.trick_knock_alert(got), show_alert=True)
    await _screen(query, sf, user, note=note)


@router.callback_query(MenuCb.filter(F.action == "trick_fight"))
async def on_fight(query: CallbackQuery, sf, settings, runner, notifier, user: User) -> None:
    now = datetime.now(UTC)
    try:
        async with sf() as session, session.begin():
            match = await trick.start_match(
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
    await query.answer("Призраки выходят на лёд")
    await show(query, texts.trick_fight_text(), None, visual="screen")
    await notifier.match_started(match.id)
    runner.wake()


@router.callback_query(MenuCb.filter(F.action == "trick_top"))
async def on_top(query: CallbackQuery, sf, user: User) -> None:
    async with sf() as session:
        rows = await trick.ranking(session, 10)
        names = {
            u.id: u.display_name for u in [await session.get(User, uid) for uid, _ in rows] if u
        }
    lines = [texts.icon("top", "🏆") + "<b>Trick or Treating · топ по конфетам</b>", ""]
    lines += [
        f"{i}. {escape(names.get(uid, '—'))} — {c}" + (" ← вы" if uid == user.id else "")
        for i, (uid, c) in enumerate(rows, 1)
    ] or ["Пока никто не собрал конфет."]
    await query.answer()
    await show(query, "\n".join(lines), keyboards.trick_back(), visual="screen")
