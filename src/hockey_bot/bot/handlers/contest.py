"""Partner contest screen (game/contest.py): conditions, subscription check, tickets."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from aiogram import F
from aiogram.filters import Command
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from hockey_bot.bot import texts
from hockey_bot.bot.callbacks import MenuCb
from hockey_bot.bot.keyboards import _btn
from hockey_bot.bot.presentation import show
from hockey_bot.bot.routes import RouteTable
from hockey_bot.db.models import User
from hockey_bot.game import contest, social
from hockey_bot.game.errors import GameError

router = RouteTable("contest")
C = contest.C


def _end() -> str:
    return (contest.END + timedelta(hours=3)).strftime("%d.%m в %H:%M МСК")


async def subscribed(bot, tg_id: int) -> dict[str, bool]:
    """Chat -> is the player in it (the bot must be an admin of each channel)."""
    out = {}
    for _, chat in C["chats"]:
        try:
            member = await bot.get_chat_member(chat, tg_id)
            out[chat] = member.status in social.MEMBER_STATUSES or bool(
                getattr(member, "is_member", False)
            )
        except Exception:
            out[chat] = False
    return out


def screen_text(user: User, subs: dict[str, bool], entry: contest.Entry, now: datetime) -> str:
    ok, no = texts.icon("check", "✅"), texts.icon("dot", "▫️")
    lines = [
        texts.icon("gift", "🎁") + f"<b>{C['title']}</b>",
        "",
        f"Приз — <b>{C['prize_title']}</b>, {C['winners']} победителя. "
        + f"Итоги {_end()}, бот выберет победителей сам.",
        "",
        "<b>Условия</b>",
    ]
    for title, chat in C["chats"]:
        lines.append((ok if subs.get(chat) else no) + f"подписка на {title} ({chat})")
    played = user.matches_played >= C["min_matches"]
    lines.append(
        (ok if played else no)
        + f"{C['min_matches']} матча в боте"
        + ("" if played else f" (сыграно {user.matches_played})")
    )
    lines.append("")
    if entry.joined:
        tail = (
            f" Ещё {entry.to_next} матч(а) — и +1 билет."
            if entry.to_next is not None
            else " Это максимум."
        )
        lines.append(
            texts.icon("trophy", "🏆")
            + f"<b>Вы участвуете</b> · билетов: <b>{entry.tickets}</b>."
            + tail
        )
    elif not contest.is_open(now):
        lines.append("Розыгрыш сейчас не идёт.")
    lines.append(
        f"Каждые {C['matches_per_ticket']} матчей после входа — +1 билет "
        + f"(до {C['max_tickets']}): больше билетов — больше шанс."
    )
    return "\n".join(lines)


def screen_kb(subs: dict[str, bool], joined: bool) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=f"Подписаться: {title}", url=f"https://t.me/{chat[1:]}")]
        for title, chat in C["chats"]
        if not subs.get(chat)
    ]
    if not joined:
        rows.append([_btn("Участвую", MenuCb(action="contest_join"), "gift", "success")])
    rows.append(
        [
            _btn("Найти соперника", MenuCb(action="play"), "play"),
            _btn("Меню", MenuCb(action="main")),
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def open_screen(target, sf, user: User, bot, note: str = "") -> None:
    now = datetime.now(UTC)
    subs = await subscribed(bot, user.tg_id)
    async with sf() as session:
        fresh = await session.get(User, user.id)
        entry = await contest.entry(session, fresh)
    text = screen_text(fresh, subs, entry, now)
    if note:
        text = note + "\n\n" + text
    await show(target, text, screen_kb(subs, entry.joined), visual="list")


@router.message(Command("contest"))
async def cmd_contest(message: Message, sf, user: User) -> None:
    await open_screen(message, sf, user, message.bot)


@router.callback_query(MenuCb.filter(F.action == "contest"))
async def on_contest(query: CallbackQuery, sf, user: User) -> None:
    await query.answer()
    await open_screen(query, sf, user, query.bot)


@router.callback_query(MenuCb.filter(F.action == "contest_join"))
async def on_join(query: CallbackQuery, sf, user: User) -> None:
    subs = await subscribed(query.bot, user.tg_id)
    missing = [title for title, chat in C["chats"] if not subs.get(chat)]
    if missing:
        await query.answer("Не вижу подписки: " + ", ".join(missing), show_alert=True)
        await open_screen(query, sf, user, query.bot)
        return
    try:
        async with sf() as session, session.begin():
            fresh = await session.get(User, user.id, with_for_update=True)
            await contest.join(session, fresh, datetime.now(UTC))
    except GameError as exc:
        await query.answer(exc.message, show_alert=True)
        await open_screen(query, sf, user, query.bot)
        return
    await query.answer("Вы в розыгрыше!")
    await open_screen(query, sf, user, query.bot)


def win_text(place: int) -> str:
    return (
        texts.icon("trophy", "🏆")
        + f"<b>{C['title']}: вы выиграли!</b>\n\n"
        + f"Карта <b>{C['card_title']}</b> уже в коллекции.\n\n"
        + "Обмотку в игре Puck выдаёт лига FPHL: напиши админу "
        + f"{C['partner_admin']} и пришли этот экран."
    )
