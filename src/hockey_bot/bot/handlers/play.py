"""Matchmaking, friend challenges and in-match tactic buttons."""

from __future__ import annotations

from datetime import UTC, datetime

from aiogram import F
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from hockey_bot.bot import keyboards, texts
from hockey_bot.bot.callbacks import ChallengeCb, MenuCb, TacticCb
from hockey_bot.bot.keyboards import TACTIC_CODES
from hockey_bot.bot.presentation import show
from hockey_bot.bot.routes import RouteTable
from hockey_bot.db.models import User
from hockey_bot.game import antibot, matchmaking
from hockey_bot.game.errors import AlreadyDone, GameError
from hockey_bot.game.matches import submit_decision
from hockey_bot.sim.types import Tactic

router = RouteTable("play")


def _now() -> datetime:
    return datetime.now(UTC)


async def _check_prompt(target, sf, settings, user: User) -> bool:
    """Show the human check. Returns False when checks are off (no public site)."""
    from hockey_bot.bot.humancheck import send_prompt

    if isinstance(target, CallbackQuery):
        await target.answer()
    return await send_prompt(target.bot, sf, settings, user, force=True)


async def _start_search(target, sf, settings, runner, notifier, user: User, chat_id: int) -> None:
    try:
        async with sf() as session, session.begin():
            result = await matchmaking.join_queue(session, user.id, chat_id, runner.timing, _now())
    except antibot.CheckRequired:
        if not await _check_prompt(target, sf, settings, user):
            await _start_search(target, sf, settings, runner, notifier, user, chat_id)
        return
    except AlreadyDone as exc:
        await _reply(target, exc.message, keyboards.searching())
        return
    except GameError as exc:
        await _reply(target, exc.message, keyboards.back_to_menu())
        return
    if result.match is not None:
        if isinstance(target, CallbackQuery):
            await target.answer("Соперник найден")
        await notifier.match_started(result.match.id)
        runner.wake()
        return
    seconds = int(settings.matchmaking_timeout_seconds)
    await _reply(
        target,
        f"Ищем соперника… (до {seconds} с)\nКак только он найдётся, здесь появится табло матча.",
        keyboards.searching(),
    )


async def _reply(target, text: str, markup) -> None:
    if isinstance(target, CallbackQuery):
        await target.answer()
        await show(target, text, markup)
    else:
        await show(target, text, markup)


@router.message(Command("play"))
async def cmd_play(message: Message, sf, settings, runner, notifier, user: User) -> None:
    await _start_search(message, sf, settings, runner, notifier, user, message.chat.id)


@router.callback_query(MenuCb.filter(F.action == "play"))
async def on_play(query: CallbackQuery, sf, settings, runner, notifier, user: User) -> None:
    await _start_search(query, sf, settings, runner, notifier, user, query.from_user.id)


@router.callback_query(MenuCb.filter(F.action == "cancel_queue"))
async def on_cancel_queue(query: CallbackQuery, sf, user: User) -> None:
    async with sf() as session, session.begin():
        removed = await matchmaking.leave_queue(session, user.id)
    await query.answer("Поиск отменён" if removed else "Поиск уже завершён")
    if removed:
        await show(query, "Поиск соперника отменён.", keyboards.main_menu())


async def _challenge(target, sf, settings, user: User, bot_username: str) -> None:
    try:
        async with sf() as session, session.begin():
            ch = await matchmaking.create_challenge(
                session, user.id, settings.challenge_ttl_minutes, _now()
            )
    except antibot.CheckRequired:
        if not await _check_prompt(target, sf, settings, user):
            await _challenge(target, sf, settings, user, bot_username)
        return
    except GameError as exc:
        await _reply(target, exc.message, keyboards.back_to_menu())
        return
    link = f"https://t.me/{bot_username}?start=ch_{ch.token}"
    text = (
        texts.icon("challenge", "🤝") + "<b>Вызов другу</b>\n\n"
        f"Отправьте другу ссылку:\n{link}\n\n"
        f"Ссылка действует {settings.challenge_ttl_minutes} минут. Матч начнётся, как только друг "
        "примет вызов. Товарищеский матч не меняет очки карт."
    )
    await _reply(target, text, keyboards.challenge_share(link))


@router.message(Command("challenge"))
async def cmd_challenge(message: Message, sf, settings, user: User, bot_username: str) -> None:
    await _challenge(message, sf, settings, user, bot_username)


@router.callback_query(MenuCb.filter(F.action == "challenge"))
async def on_challenge(query: CallbackQuery, sf, settings, user: User, bot_username: str) -> None:
    await _challenge(query, sf, settings, user, bot_username)


@router.callback_query(ChallengeCb.filter())
async def on_accept(
    query: CallbackQuery, callback_data: ChallengeCb, sf, settings, runner, notifier, user: User
) -> None:
    try:
        async with sf() as session, session.begin():
            match = await matchmaking.accept_challenge(
                session, callback_data.token, user.id, runner.timing, _now()
            )
    except antibot.CheckRequired:
        await _check_prompt(query, sf, settings, user)
        return
    except GameError as exc:
        await query.answer(exc.message, show_alert=True)
        return
    await query.answer("Вызов принят")
    await notifier.match_started(match.id)
    runner.wake()


@router.callback_query(TacticCb.filter())
async def on_tactic(
    query: CallbackQuery, callback_data: TacticCb, sf, runner, notifier, user: User
) -> None:
    if callback_data.tactic == "x":
        from hockey_bot.game import economy
        from hockey_bot.game.matches import use_ability

        try:
            async with sf() as session, session.begin():
                code = await use_ability(
                    session, callback_data.match_id, user.id, callback_data.stage, _now()
                )
        except GameError as exc:
            await query.answer(exc.message, show_alert=True)
            return
        await query.answer(
            f"«{economy.ability_title(code)}» включён на этот период. Выберите тактику.",
            show_alert=True,
        )
        await notifier.match_updated(callback_data.match_id)
        return
    tactic_name = TACTIC_CODES.get(callback_data.tactic)
    if tactic_name is None:
        await query.answer("Неизвестная тактика.", show_alert=True)
        return
    try:
        async with sf() as session, session.begin():
            outcome = await submit_decision(
                session,
                callback_data.match_id,
                user.id,
                callback_data.stage,
                Tactic(tactic_name),
                _now(),
                runner.timing.segment_seconds,
            )
    except GameError as exc:
        await query.answer(exc.message)
        return
    await query.answer("Тактика принята Соперник её не видит.")
    if outcome.both_ready:
        runner.wake()  # resolve right away
    else:
        await notifier.match_updated(callback_data.match_id)
