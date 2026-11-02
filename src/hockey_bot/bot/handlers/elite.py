"""«Элита FACEOFF»: the event screen, the avatar check, «Отметиться», the shop and the goals.

The avatar is downloaded here (network stays out of game/) and judged by elite.is_pink; every
claim and purchase first makes sure the last pink check is fresh (elite.fresh), else checks again.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from html import escape

from aiogram import Bot, F
from aiogram.filters import Command
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message

from hockey_bot.bot import texts
from hockey_bot.bot.callbacks import EliteCb, MenuCb
from hockey_bot.bot.keyboards import _btn
from hockey_bot.bot.presentation import show
from hockey_bot.bot.routes import RouteTable
from hockey_bot.db.models import User
from hockey_bot.game import economy, elite
from hockey_bot.game.errors import GameError

log = logging.getLogger(__name__)
router = RouteTable("elite")

NO_AVATAR = (
    "Бот не видит вашу аву. Проверьте, что она стоит, и что фото профиля открыто: "
    "Настройки → Конфиденциальность → Фотографии профиля → «Все». Потом нажмите ещё раз."
)
NOT_PINK = "Ава не розовая. Поставьте розовую аву и нажмите «Проверить аву» ещё раз."


def _msk(ts: datetime) -> str:
    return (ts + timedelta(hours=3)).strftime("%d.%m %H:%M")


async def fetch_avatar(bot: Bot, tg_id: int) -> bytes | None:
    """The current profile photo (the smallest size, 160 px), or None if it cannot be seen."""
    try:
        photos = await bot.get_user_profile_photos(tg_id, limit=1)
        if not photos.total_count or not photos.photos:
            return None
        stream = await bot.download(photos.photos[0][0].file_id)
        return stream.read() if stream else None
    except Exception:  # privacy, a deleted photo, a network hiccup: «cannot see it»
        log.info("elite avatar unavailable", exc_info=True)
        return None


async def recheck(bot: Bot, sf, user: User) -> tuple[elite.Checked | None, str | None]:
    """Download and judge the avatar, record the check. Returns (result, error text)."""
    data = await fetch_avatar(bot, user.tg_id)
    if data is None:
        return None, NO_AVATAR
    try:
        pink = elite.is_pink(data)
    except Exception:
        log.info("elite avatar unreadable", exc_info=True)
        return None, NO_AVATAR
    try:
        async with sf() as session, session.begin():
            fresh = await session.get(User, user.id)
            got = await elite.check(session, fresh, pink, datetime.now(UTC))
    except GameError as exc:
        return None, exc.message
    return got, None if got.pink else NOT_PINK


async def _ensure_fresh(query: CallbackQuery, sf, user: User) -> bool:
    """A fresh pink check before a claim; answers the press itself when it fails."""
    async with sf() as session:
        m = await elite.member(session, user.id)
    if elite.fresh(m, datetime.now(UTC)):
        return True
    if m is None:
        await query.answer("Сначала вступите в элиту: «Проверить аву».", show_alert=True)
        return False
    _, error = await recheck(query.bot, sf, user)
    if error:
        await query.answer(error, show_alert=True)
        return False
    return True


def goal_line(need: int, title: str, reached: bool, claimed: bool) -> str:
    mark = "получено" if claimed else ("взята — заберите" if reached else "")
    return f"• {need} в элите — {title}" + (f" · {mark}" if mark else "")


def screen_text(view: dict) -> str:
    h = texts.heart()
    now = view["now"]
    lines = [
        h + f" <b>{economy.ELITE_TITLE}</b> · до {_msk(elite.END)} МСК",
        "",
        "Розовая ава — знак элиты комьюнити. Поставьте её, нажмите «Проверить аву» "
        "и сразу заберите карту Элиты.",
        "",
    ]
    m = view["member"]
    if m is None:
        lines.append("Вы ещё не в элите.")
    elif not m.pink:
        lines.append(
            "Ава больше не розовая: сердечки за матчи не идут, лавка и награды закрыты. "
            "Верните аву и проверьте её."
        )
    else:
        place = view["place"]
        lines.append(
            f"Вы в элите · <b>{m.hearts}</b> {h} · заработано {m.earned}"
            + (f" · {place} место" if place else "")
        )
    lines += ["", f"<b>Нас в элите: {view['count']}</b>"]
    for need, _kind, _value, title in economy.ELITE_GOALS:
        lines.append(goal_line(need, title, need in view["reached"], need in view["claimed"]))
    if elite.is_active(now):
        lines += [
            "",
            f"<b>Как получить {h}</b>",
            f"• победа над человеком — {economy.ELITE_HEARTS_PVP_WIN}, "
            f"поражение — {economy.ELITE_HEARTS_PVP_LOSS}",
            f"• матч с ботом — {economy.ELITE_HEARTS_BOT}",
            f"• «Отметиться» раз в день — {economy.ELITE_HEARTS_DAILY} (бот смотрит аву)",
        ]
    lines += ["", "<b>Лавка элиты</b>"]
    for g in view["goods"]:
        lines.append(f"• {g.title} — {g.price} {h} · осталось {g.left} из {g.limit}")
    if not elite.is_active(now):
        lines.append(f"Лавка и цели открыты до {_msk(elite.CLOSE)} МСК, потом {h} сгорают.")
    lines += [
        "",
        f"<b>Топ по {h}</b> (заработанным, тратить не страшно): 1 место — "
        f"{economy.ELITE_TOP[1][2]}, 2–5 — {economy.ELITE_TOP[2][2]}, "
        f"6–{economy.ELITE_TOP_SIZE} — {economy.ELITE_TOP[6][2]}.",
    ]
    if view["top"]:
        lines.append("")
        lines += [f"{p.place}. {escape(p.name)} — {p.hearts}" for p in view["top"][:5]]
    return "\n".join(lines)


def screen_kb(view: dict) -> InlineKeyboardMarkup:
    now, m = view["now"], view["member"]
    rows = []
    if elite.is_active(now) and (m is None or not elite.fresh(m, now)):
        rows.append([_btn("Проверить аву", EliteCb(action="check"), "check", "success")])
    if m is not None and elite.is_active(now) and m.daily_on != elite.msk_day(now):
        rows.append(
            [
                _btn(
                    f"Отметиться: +{economy.ELITE_HEARTS_DAILY}",
                    EliteCb(action="daily"),
                    "gift",
                    "success",
                )
            ]
        )
    if m is not None:
        for need, _kind, _value, title in economy.ELITE_GOALS:
            if need in view["reached"] and need not in view["claimed"]:
                rows.append([_btn(f"Забрать: {title}", EliteCb(action="goal", n=need), "gift")])
        for g in view["goods"]:
            if g.left and m.hearts >= g.price:
                rows.append(
                    [_btn(f"{g.title} · {g.price} сердец", EliteCb(action="buy", code=g.code))]
                )
    rows += [
        [_btn("Найти соперника", MenuCb(action="play"), "play")],
        [_btn("Меню", MenuCb(action="main"))],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def _view(sf, user: User) -> dict:
    now = datetime.now(UTC)
    async with sf() as session:
        return {
            "now": now,
            "member": await elite.member(session, user.id),
            "count": await elite.count(session),
            "reached": await elite.reached_goals(session),
            "claimed": await elite.claimed_goals(session, user.id),
            "goods": await elite.goods(session, user.id),
            "top": await elite.top(session),
            "place": await elite.place_of(session, user.id),
        }


async def open_screen(target, sf, user: User, note: str = "") -> None:
    view = await _view(sf, user)
    text = (note + "\n\n" if note else "") + screen_text(view)
    await show(target, text, screen_kb(view), visual="list")


@router.callback_query(MenuCb.filter(F.action == "elite"))
async def on_screen(query: CallbackQuery, sf, user: User) -> None:
    await query.answer()
    await open_screen(query, sf, user)


@router.message(Command("elite"))
async def cmd_screen(message: Message, sf, user: User) -> None:
    await open_screen(message, sf, user)


def joined_note(got: elite.Checked) -> str:
    h = texts.heart()
    note = h + " <b>Добро пожаловать в элиту!</b>"
    if got.card:
        note += f"\nКарта Элиты: {escape(got.card)} — уже в коллекции."
    if got.goals:
        note += "\n" + goals_reached_line(got.goals)
    return note


def goals_reached_line(goals: list[int]) -> str:
    titles = {need: title for need, _k, _v, title in economy.ELITE_GOALS}
    return "Цель взята: " + "; ".join(f"{n} в элите — {titles[n]}" for n in goals)


@router.callback_query(EliteCb.filter(F.action == "check"))
async def on_check(query: CallbackQuery, sf, user: User) -> None:
    got, error = await recheck(query.bot, sf, user)
    if error:
        await query.answer(error, show_alert=True)
        return
    await query.answer("Ава розовая!")
    note = joined_note(got) if got.joined else texts.heart() + " Ава розовая — вы в элите."
    await open_screen(query, sf, user, note)


@router.callback_query(EliteCb.filter(F.action == "daily"))
async def on_daily(query: CallbackQuery, sf, user: User) -> None:
    if not await _ensure_fresh(query, sf, user):
        return
    try:
        async with sf() as session, session.begin():
            got = await elite.daily(session, await session.get(User, user.id), datetime.now(UTC))
    except GameError as exc:
        await query.answer(exc.message, show_alert=True)
        return
    await query.answer(f"+{got} сердец!")
    await open_screen(query, sf, user, f"<b>+{got}</b> {texts.heart()} за розовую аву сегодня.")


async def _show_got(query: CallbackQuery, sf, user: User, got) -> None:
    if isinstance(got, str):
        await open_screen(query, sf, user, texts.icon("gift", "🎁") + f"<b>{escape(got)}</b>")
        return
    from hockey_bot.bot.handlers.coinpacks import opened_kb, opened_text

    async with sf() as session:
        coins = (await session.get(User, user.id)).coins
    await show(query, opened_text(got, coins), opened_kb(got.kind), visual="pack", cards=got.cards)


@router.callback_query(EliteCb.filter(F.action == "buy"))
async def on_buy(query: CallbackQuery, callback_data: EliteCb, sf, user: User) -> None:
    if not await _ensure_fresh(query, sf, user):
        return
    try:
        async with sf() as session, session.begin():
            fresh = await session.get(User, user.id)
            got = await elite.buy(session, fresh, callback_data.code, datetime.now(UTC))
    except GameError as exc:
        await query.answer(exc.message, show_alert=True)
        return
    await query.answer("Куплено!")
    await _show_got(query, sf, user, got)


@router.callback_query(EliteCb.filter(F.action == "goal"))
async def on_goal(query: CallbackQuery, callback_data: EliteCb, sf, user: User) -> None:
    if not await _ensure_fresh(query, sf, user):
        return
    try:
        async with sf() as session, session.begin():
            fresh = await session.get(User, user.id)
            got = await elite.claim_goal(session, fresh, callback_data.n, datetime.now(UTC))
    except GameError as exc:
        await query.answer(exc.message, show_alert=True)
        return
    await query.answer("Награда получена!")
    await _show_got(query, sf, user, got)


def goal_notice(goals: list[int]) -> str:
    return (
        texts.heart()
        + f" <b>{economy.ELITE_TITLE}: {goals_reached_line(goals)}</b>\n\n"
        + "Заберите награду на экране ивента, пока на аве розовое."
    )


def top_notice(place: int, hearts: int, prize: str) -> str:
    return (
        texts.icon("trophy", "🏆")
        + f"<b>{economy.ELITE_TITLE}: {place} место!</b>\n\n"
        + f"{hearts} сердец за три дня. Награда — {escape(prize)}: она уже у вас "
        + "(карта на выбор ждёт в «Магазине»)."
    )
