"""Start, side choice, main menu, profile, rating, history, event, rules."""

from __future__ import annotations

from aiogram import F
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hockey_bot.bot import keyboards, texts
from hockey_bot.bot.callbacks import MenuCb, SideCb
from hockey_bot.bot.routes import RouteTable
from hockey_bot.db.models import User
from hockey_bot.game import cards, packs, stats, users
from hockey_bot.game.errors import GameError
from hockey_bot.game.events import event_view, get_active_event
from hockey_bot.game.matchmaking import get_challenge

router = RouteTable("common")


async def show(
    target: Message | CallbackQuery, text: str, markup: InlineKeyboardMarkup | None = None
) -> None:
    """Edit the screen for button presses, send a new message for commands.

    Match boards are never overwritten: pressing "Меню" under a final board sends a new message.
    """
    if isinstance(target, CallbackQuery):
        msg = target.message
        if isinstance(msg, Message) and not (msg.text or "").startswith("🏒 Матч"):
            try:
                await msg.edit_text(text, reply_markup=markup)
                return
            except TelegramBadRequest as exc:
                if "not modified" in str(exc):
                    return
        if isinstance(msg, Message):
            await msg.answer(text, reply_markup=markup)
        return
    await target.answer(text, reply_markup=markup)


def main_menu_text(user: User) -> str:
    side = users.SIDE_NAMES.get(user.side or "", "—")
    return (
        f"🏒 <b>Главное меню</b>\n\n{texts.name(user)} · {side} · рейтинг {user.rating} · "
        f"{user.coins} 🪙\n\nВыберите действие:"
    )


async def challenge_prompt(
    message: Message, sf: async_sessionmaker[AsyncSession], token: str
) -> None:
    async with sf() as session:
        challenge = await get_challenge(session, token)
        creator = await session.get(User, challenge.creator_id) if challenge else None
    if challenge is None or creator is None or challenge.status != "open":
        await message.answer(
            "Этот вызов уже недействителен.", reply_markup=keyboards.back_to_menu()
        )
        return
    await message.answer(
        f"🤝 <b>{texts.name(creator)}</b> вызывает вас на товарищеский матч!",
        reply_markup=keyboards.accept_challenge(token),
    )


@router.message(CommandStart())
async def cmd_start(message: Message, command: CommandObject, user: User, sf) -> None:
    payload = (command.args or "").strip()
    token = payload[3:] if payload.startswith("ch_") else ""
    if user.side is None:
        await message.answer(texts.WELCOME, reply_markup=keyboards.choose_side(token))
        return
    if token:
        await challenge_prompt(message, sf, token)
        return
    await message.answer(main_menu_text(user), reply_markup=keyboards.main_menu())


@router.callback_query(SideCb.filter())
async def on_side(query: CallbackQuery, callback_data: SideCb, user: User, sf) -> None:
    try:
        async with sf() as session, session.begin():
            result = await users.choose_side(session, user.id, callback_data.side)
    except GameError as exc:
        await query.answer(exc.message, show_alert=True)
        return
    await query.answer("Сторона выбрана!")
    side = users.SIDE_NAMES[result.side]
    text = (
        f"✅ Вы играете за <b>{side}</b>.\n\n🎁 <b>Стартовое звено</b>:\n"
        + "\n".join(f"• {line}" for line in result.card_names)
        + f"\n\n+{result.coins} 🪙 на старт. Заходите в «Состав», а потом — в бой!"
    )
    await show(query, text, keyboards.main_menu())
    if callback_data.token and isinstance(query.message, Message):
        await challenge_prompt(query.message, sf, callback_data.token)


@router.message(Command("menu"))
async def cmd_menu(message: Message, user: User) -> None:
    await message.answer(main_menu_text(user), reply_markup=keyboards.main_menu())


@router.callback_query(MenuCb.filter(F.action == "main"))
async def on_menu(query: CallbackQuery, sf, user: User) -> None:
    async with sf() as session:
        fresh = await session.get(User, user.id)
    await query.answer()
    await show(query, main_menu_text(fresh or user), keyboards.main_menu())


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    await message.answer(texts.HELP, reply_markup=keyboards.back_to_menu())


@router.callback_query(MenuCb.filter(F.action == "help"))
async def on_help(query: CallbackQuery) -> None:
    await query.answer()
    await show(query, texts.HELP, keyboards.back_to_menu())


async def _profile_text(sf, user: User) -> str:
    async with sf() as session:
        fresh = await session.get(User, user.id)
        rank = await stats.rank_of(session, fresh)
        n_cards = await cards.count_cards(session, user.id)
        n_packs = len(await packs.list_unopened(session, user.id))
    return texts.profile_text(fresh, rank, n_cards, n_packs)


@router.message(Command("profile"))
async def cmd_profile(message: Message, sf, user: User) -> None:
    await message.answer(await _profile_text(sf, user), reply_markup=keyboards.back_to_menu())


@router.callback_query(MenuCb.filter(F.action == "profile"))
async def on_profile(query: CallbackQuery, sf, user: User) -> None:
    await query.answer()
    await show(query, await _profile_text(sf, user), keyboards.back_to_menu())


async def _top_text(sf, user: User) -> str:
    async with sf() as session:
        fresh = await session.get(User, user.id)
        rows = await stats.leaderboard(session, 10)
        rank = await stats.rank_of(session, fresh)
    return texts.leaderboard_text(rows, fresh, rank)


@router.message(Command("top"))
async def cmd_top(message: Message, sf, user: User) -> None:
    await message.answer(await _top_text(sf, user), reply_markup=keyboards.back_to_menu())


@router.callback_query(MenuCb.filter(F.action == "top"))
async def on_top(query: CallbackQuery, sf, user: User) -> None:
    await query.answer()
    await show(query, await _top_text(sf, user), keyboards.back_to_menu())


async def _history_text(sf, user: User) -> str:
    async with sf() as session:
        rows = await stats.history(session, user.id, 10)
    return texts.history_text(rows)


@router.message(Command("history"))
async def cmd_history(message: Message, sf, user: User) -> None:
    await message.answer(await _history_text(sf, user), reply_markup=keyboards.back_to_menu())


@router.callback_query(MenuCb.filter(F.action == "history"))
async def on_history(query: CallbackQuery, sf, user: User) -> None:
    await query.answer()
    await show(query, await _history_text(sf, user), keyboards.back_to_menu())


async def _event_text(sf, user: User) -> str:
    async with sf() as session:
        event = await get_active_event(session)
        if event is None:
            return "⚡ Событие сейчас не проводится."
        view = await event_view(session, user.id, event)
    return texts.event_text(view, user.side)


@router.message(Command("event"))
async def cmd_event(message: Message, sf, user: User) -> None:
    await message.answer(await _event_text(sf, user), reply_markup=keyboards.back_to_menu())


@router.callback_query(MenuCb.filter(F.action == "event"))
async def on_event(query: CallbackQuery, sf, user: User) -> None:
    await query.answer()
    await show(query, await _event_text(sf, user), keyboards.back_to_menu())
