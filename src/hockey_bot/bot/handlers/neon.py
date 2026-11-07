"""«Neon Coast: Большой куш» (game/neon.py): the screen, laundering, contracts, the shop, the
shared goal and the top."""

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
from hockey_bot.game import economy, neon
from hockey_bot.game.errors import GameError

router = RouteTable("neon")


def _now() -> datetime:
    return datetime.now(UTC)


def _msk(ts: datetime) -> str:
    return (ts + timedelta(hours=3)).strftime("%d.%m %H:%M")


def _back(*extra: list) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            *extra,
            [
                _btn("Neon Coast", MenuCb(action="neon"), "event"),
                _btn("Меню", MenuCb(action="main")),
            ],
        ]
    )


# --- texts -----------------------------------------------------------------------------------
RULES = (
    "Победа в рейтинговом или турнирном матче — грязный кэш и +1 звезда розыска. "
    "Чем больше звёзд, тем больше кэша за победу: "
    + " → ".join(str(c) for c in economy.NEON_WIN_CASH)
    + f". Поражение на {economy.NEON_ARREST_STARS}+ звёздах — арест: половина грязного кэша "
    "сгорает. «Отмыть» — и кэш чистый, его можно тратить, а звёзды обнуляются. "
    f"Победы над ботом поднимают розыск максимум до {economy.NEON_BOT_MAX_STARS} звёзд."
)


def screen_text(now: datetime, p, place: int | None, total: int, done_today: list[str]) -> str:
    head = texts.icon("event", "🌴") + f"<b>{economy.NEON_TITLE}</b>"
    if now < neon.START:
        return f"{head}\n\nНачнётся {_msk(neon.START)} МСК."
    lines = [head]
    lines.append(
        f"до {_msk(neon.END)} МСК"
        if neon.is_active(now)
        else "Ивент завершён: магазин открыт сутки"
    )
    lines.append("")
    stars = p.stars if p else 0
    lines += [
        f"Розыск: <b>{neon.stars_line(stars)}</b>",
        texts.icon("coin", "💵")
        + f"Грязный кэш: <b>{p.dirty if p else 0}</b> · чистый: <b>{p.clean if p else 0}</b>",
        f"Отмыто за ивент: {p.laundered if p else 0}" + (f" · {place} место" if place else ""),
    ]
    if p and p.stars >= economy.NEON_ARREST_STARS and p.dirty:
        lines.append(
            f"Осторожно: поражение сейчас — арест, сгорит {int(p.dirty * economy.NEON_ARREST_SHARE)}."
        )
    if neon.is_active(now):
        day = neon.msk_day(now)
        lines += [
            "",
            texts.icon("check", "✅") + "<b>Контракты дня</b> (+"
            f"{economy.NEON_CONTRACT_CASH} чистого за каждый)",
        ]
        for code in neon.contracts_of(day):
            mark = "✓ " if code in done_today else "· "
            lines.append(mark + economy.NEON_CONTRACTS[code])
    lines += ["", f"<b>Большое ограбление</b>: на сервере отмыто {total}"]
    for need, _kind, _value, title in economy.NEON_GOALS:
        lines.append(("✓ " if total >= need else "· ") + f"{need} — {title}")
    lines += ["", RULES]
    return "\n".join(lines)


def screen_kb(now: datetime, p) -> InlineKeyboardMarkup:
    rows = []
    if neon.is_active(now) and p and p.dirty:
        rows.append([_btn(f"Отмыть {p.dirty} кэша", MenuCb(action="neo_wash"), "coin", "success")])
    if neon.is_open(now):
        rows.append(
            [
                _btn("Магазин", MenuCb(action="neo_shop"), "shop", "primary"),
                _btn("Ограбление", MenuCb(action="neo_goals"), "gift"),
            ]
        )
        rows.append(
            [
                _btn("Топ", MenuCb(action="neo_top"), "top"),
                _btn("Карта миссии", MenuCb(action="neo_map"), "cards"),
            ]
        )
    rows.append(
        [_btn("Играть", MenuCb(action="play"), "play"), _btn("Меню", MenuCb(action="main"))]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def open_screen(target, sf, user: User) -> None:
    now = _now()
    async with sf() as session:
        p = await neon.player(session, user.id)
        place = await neon.place_of(session, user.id)
        total = await neon.total(session)
    done = list(p.contracts_done or []) if p and p.contracts_day == neon.msk_day(now) else []
    if isinstance(target, CallbackQuery):
        await target.answer()
    await show(target, screen_text(now, p, place, total, done), screen_kb(now, p), visual="list")


async def _fail(query: CallbackQuery, exc: GameError) -> None:
    await query.answer(exc.message, show_alert=True)


@router.message(Command("neon"))
async def cmd_neon(message: Message, sf, user: User) -> None:
    await open_screen(message, sf, user)


@router.callback_query(MenuCb.filter(F.action == "neon"))
async def on_neon(query: CallbackQuery, sf, user: User) -> None:
    await open_screen(query, sf, user)


@router.callback_query(MenuCb.filter(F.action == "neo_wash"))
async def on_wash(query: CallbackQuery, sf, user: User) -> None:
    try:
        async with sf() as session, session.begin():
            cash = await neon.launder(session, await session.get(User, user.id), _now())
    except GameError as exc:
        await _fail(query, exc)
        return
    await query.answer(f"Отмыто {cash} кэша. Розыск снят.", show_alert=True)
    await open_screen(query, sf, user)


# --- the shop --------------------------------------------------------------------------------
@router.callback_query(MenuCb.filter(F.action == "neo_shop"))
async def on_shop(query: CallbackQuery, sf, user: User) -> None:
    async with sf() as session:
        p = await neon.player(session, user.id)
        goods = await neon.goods(session, user.id)
    lines = [
        texts.icon("shop", "🛒") + "<b>Магазин Neon Coast</b>",
        f"Чистый кэш: <b>{p.clean if p else 0}</b>",
        "",
    ]
    buttons = []
    for g in goods:
        state = f"{g.price} · осталось {g.left}" if g.left else "куплено"
        lines.append(f"{escape(g.title)} — {state}")
        if g.left:
            buttons.append([_btn(f"{g.title} · {g.price}", MenuCb(action=f"neo_b_{g.code}"))])
    await query.answer()
    await show(query, "\n".join(lines), _back(*buttons), visual="list")


@router.callback_query(MenuCb.filter(F.action.startswith("neo_b_")))
async def on_buy(query: CallbackQuery, callback_data: MenuCb, sf, user: User) -> None:
    code = callback_data.action[6:]
    try:
        async with sf() as session, session.begin():
            got = await neon.buy(session, await session.get(User, user.id), code, _now())
    except GameError as exc:
        await _fail(query, exc)
        return
    await query.answer(f"Куплено: {got}"[:190], show_alert=True)
    await on_shop(query, sf, user)


# --- the shared goal -------------------------------------------------------------------------
@router.callback_query(MenuCb.filter(F.action == "neo_goals"))
async def on_goals(query: CallbackQuery, sf, user: User) -> None:
    async with sf() as session:
        total = await neon.total(session)
        reached = await neon.reached_goals(session)
        claimed = await neon.claimed_goals(session, user.id)
        p = await neon.player(session, user.id)
    lines = [
        texts.icon("gift", "🎁") + "<b>Большое ограбление</b>",
        f"Весь сервер отмыл: <b>{total}</b> кэша. Награду каждой ступени получает каждый, "
        f"кто сам отмыл от {economy.NEON_MIN_LAUNDERED} (у вас {p.laundered if p else 0}).",
        "",
    ]
    buttons = []
    for need, _kind, _value, title in economy.NEON_GOALS:
        mark = "получено" if need in claimed else ("взята — заберите" if need in reached else "")
        lines.append(f"• {need} — {title}" + (f" · {mark}" if mark else ""))
        if need in reached and need not in claimed:
            buttons.append(
                [_btn(f"Забрать: {title}", MenuCb(action=f"neo_g_{need}"), "gift", "success")]
            )
    await query.answer()
    await show(query, "\n".join(lines), _back(*buttons), visual="list")


@router.callback_query(MenuCb.filter(F.action.regexp(r"^neo_g_\d+$")))
async def on_goal(query: CallbackQuery, callback_data: MenuCb, sf, user: User) -> None:
    need = int(callback_data.action[6:])
    try:
        async with sf() as session, session.begin():
            got = await neon.claim_goal(session, await session.get(User, user.id), need, _now())
    except GameError as exc:
        await _fail(query, exc)
        return
    text = got if isinstance(got, str) else "награда получена"
    await query.answer(f"Получено: {text}"[:190], show_alert=True)
    await on_goals(query, sf, user)


# --- the top and the Mission Map card ----------------------------------------------------------
@router.callback_query(MenuCb.filter(F.action == "neo_top"))
async def on_top(query: CallbackQuery, sf, user: User) -> None:
    async with sf() as session:
        rows = await neon.top(session)
        place = await neon.place_of(session, user.id)
    lines = [texts.icon("top", "🏆") + "<b>Топ по отмытому кэшу</b>", ""]
    if not rows:
        lines.append("Пока никто ничего не отмыл. Будьте первым!")
    for r in rows:
        lines.append(f"{r.place}. {escape(r.name)} — {r.laundered}")
    if place and place > len(rows):
        lines.append(f"…\nВы — {place} место")
    lines += ["", "<b>Награды</b>"]
    lines += [
        "1 место — " + economy.NEON_TOP[1][2],
        "2–3 места — " + economy.NEON_TOP[2][2],
        f"4–{economy.NEON_TOP_SIZE} места — " + economy.NEON_TOP[4][2],
    ]
    await query.answer()
    await show(query, "\n".join(lines), _back(), visual="list")


@router.callback_query(MenuCb.filter(F.action == "neo_map"))
async def on_map(query: CallbackQuery, sf, user: User) -> None:
    async with sf() as session:
        p = await neon.player(session, user.id)
    done = p.contracts_total if p else 0
    need = economy.NEON_MAP_CONTRACTS
    text = (
        texts.icon("cards", "🗺")
        + "<b>Карта миссии: Ахо 82</b>\n\n"
        + f"Выполните {need} контрактов за ивент — и карта Neon Coast · Mission Map ваша. "
        + f"Выполнено: <b>{min(done, need)} из {need}</b>."
    )
    buttons = []
    if done >= need:
        buttons.append([_btn("Забрать карту", MenuCb(action="neo_mapgo"), "gift", "success")])
    await query.answer()
    await show(query, text, _back(*buttons), visual="list")


@router.callback_query(MenuCb.filter(F.action == "neo_mapgo"))
async def on_map_claim(query: CallbackQuery, sf, user: User) -> None:
    try:
        async with sf() as session, session.begin():
            got = await neon.claim_map(session, await session.get(User, user.id), _now())
    except GameError as exc:
        await _fail(query, exc)
        return
    await query.answer(f"Карта ваша: {got}"[:190], show_alert=True)
    await open_screen(query, sf, user)


# --- notices from the runner -------------------------------------------------------------------
def goal_notice(goals: list[int]) -> str:
    titles = {need: title for need, _k, _v, title in economy.NEON_GOALS}
    got = "\n".join(f"• {need} — {titles.get(need, '')}" for need in goals)
    return (
        texts.icon("gift", "🎁")
        + "<b>Большое ограбление: ступень взята!</b>\n\n"
        + got
        + "\n\nЗаберите награду: Neon Coast → «Ограбление»."
    )


def top_notice(place: int, cash: int, prize: str) -> str:
    return (
        texts.icon("trophy", "🏆")
        + f"<b>{economy.NEON_TITLE}: итоги</b>\n\n"
        + f"Вы на <b>{place} месте</b> — отмыто {cash} кэша.\nНаграда: {escape(prize)}."
    )
