"""«Альбом» (game/album.py): pages of clubs and collections, rewards for full pages."""

from __future__ import annotations

from html import escape

from aiogram import F
from aiogram.filters import Command
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message

from hockey_bot.bot import texts
from hockey_bot.bot.callbacks import MenuCb
from hockey_bot.bot.keyboards import _btn
from hockey_bot.bot.presentation import show
from hockey_bot.bot.routes import RouteTable
from hockey_bot.bot.soon import gate
from hockey_bot.db.models import User
from hockey_bot.game import album, economy

router = RouteTable("album")
gate(
    router,
    album.is_open,
    "«Альбом» откроется",
    economy.ALBUM_OPEN_AT,
    lambda a: a == "album" or a.startswith("alb_"),
    ("album",),
)
PER_SCREEN = 8  # page buttons on one screen of a section


def _mark(page: album.Page) -> str:
    return texts.icon("check", "✅") if page.done else ""


def home_text(
    all_pages: list[album.Page],
    ready: int,
    got: list[str],
    cards: list[tuple[str, bool, bool]] = (),
) -> str:
    lines = [texts.icon("cards", "📒") + "<b>Альбом</b>", ""]
    lines.append(
        "Собирай страницы: все карты клуба или коллекции. За полную страницу — награда, "
        "один раз и навсегда."
    )
    lines.append("")
    for code, title in album.SECTIONS.items():
        part = [p for p in all_pages if p.section == code]
        done = sum(1 for p in part if p.done)
        lines.append(f"<b>{title}</b>: {done} из {len(part)} страниц")
    club, league = (
        album.reward_text(economy.ALBUM_CLUB_REWARD),
        album.reward_text(economy.ALBUM_LEAGUE_REWARD),
    )
    lines += [
        "",
        f"Страница клуба — {club}. Все клубы лиги — {league}. "
        "Страница коллекции — монеты по её размеру.",
    ]
    if cards:
        lines += ["", texts.icon("trophy", "🏆") + "<b>Эксклюзивы альбома</b>"]
        for label, done, claimed in cards:
            mark = texts.icon("check", "✅") if claimed else ("· " if not done else "")
            note = " — получено" if claimed else (" — забери!" if done else "")
            lines.append(f"{mark}{escape(label)}{note}")
    if ready:
        lines += ["", texts.icon("gift", "🎁") + f"Готово к получению: <b>{ready}</b>"]
    if got:
        lines += ["", texts.icon("check", "✅") + "Получено:", *(escape(g) for g in got)]
    return "\n".join(lines)


def home_kb(ready: int) -> InlineKeyboardMarkup:
    rows = []
    if ready:
        rows.append(
            [_btn(f"Забрать награды · {ready}", MenuCb(action="alb_claim"), "gift", "success")]
        )
    rows += [
        [
            _btn("Клубы НХЛ", MenuCb(action="alb_s_nhl_0"), "cards"),
            _btn("Клубы КХЛ", MenuCb(action="alb_s_khl_0"), "cards"),
        ],
        [_btn("Коллекции", MenuCb(action="alb_s_col_0"), "cards")],
        [_btn("Задания", MenuCb(action="tasks")), _btn("Меню", MenuCb(action="main"))],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def section_text(section: str, part: list[album.Page]) -> str:
    done = sum(1 for p in part if p.done)
    lines = [
        texts.icon("cards", "📒") + f"<b>Альбом · {album.SECTIONS[section]}</b>",
        f"Собрано страниц: {done} из {len(part)}",
        "",
    ]
    for p in part:
        lines.append(f"{_mark(p)}{escape(p.title)} — {p.owned}/{p.total}")
    return "\n".join(lines)


def section_kb(section: str, part: list[album.Page], screen: int) -> InlineKeyboardMarkup:
    pages_n = max(1, -(-len(part) // PER_SCREEN))
    screen = max(0, min(screen, pages_n - 1))
    chunk = list(enumerate(part))[screen * PER_SCREEN : (screen + 1) * PER_SCREEN]
    buttons = [
        _btn(f"{p.title} {p.owned}/{p.total}", MenuCb(action=f"alb_p_{section}_{i}"))
        for i, p in chunk
    ]
    rows = [buttons[i : i + 2] for i in range(0, len(buttons), 2)]
    if pages_n > 1:
        rows.append(
            [
                _btn("◀", MenuCb(action=f"alb_s_{section}_{(screen - 1) % pages_n}")),
                _btn(f"{screen + 1}/{pages_n}", MenuCb(action=f"alb_s_{section}_{screen}")),
                _btn("▶", MenuCb(action=f"alb_s_{section}_{(screen + 1) % pages_n}")),
            ]
        )
    rows.append(
        [_btn("Альбом", MenuCb(action="album"), "cards"), _btn("Меню", MenuCb(action="main"))]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def page_text(page: album.Page) -> str:
    reward = album.reward_text(album.reward_of(page))
    state = (
        "награда получена"
        if page.claimed
        else ("награда ждёт в «Альбоме»" if page.done else f"награда: {reward}")
    )
    lines = [
        texts.icon("cards", "📒") + f"<b>{escape(page.title)}</b> · {page.owned}/{page.total}",
        state[0].upper() + state[1:] + ".",
        "",
    ]
    for t, have in page.cards:
        mark = texts.icon("check", "✅") if have else "· "
        lines.append(f"{mark}{escape(t.last_name.title())} {t.base_ovr} · {t.position}")
    if not page.done:
        lines += ["", "Недостающие карты — в магазине, сборках, обменах и наградах ивентов."]
    return "\n".join(lines)


async def _home(target, sf, user: User, got: list[str] | None = None) -> None:
    from hockey_bot.db.models import CardTemplate

    async with sf() as session:
        all_pages = await album.pages(session, user.id)
        ready = await album.ready_count(session, user.id)
        claimed = await album._claimed(session, user.id)
        cards = []
        for _code, title, card_id, done, have in album.milestones(all_pages, claimed):
            t = await session.get(CardTemplate, card_id)
            name = f"{t.last_name.title()} {t.base_ovr}" if t else "эксклюзив"
            cards.append((f"{title}: {name}", done, have))
    text = home_text(all_pages, ready, got or [], cards)
    await show(target, text, home_kb(ready), visual=None)


@router.message(Command("album"))
async def cmd_album(message: Message, sf, user: User) -> None:
    await _home(message, sf, user)


@router.callback_query(MenuCb.filter(F.action == "album"))
async def on_album(query: CallbackQuery, sf, user: User) -> None:
    await query.answer()
    await _home(query, sf, user)


@router.callback_query(MenuCb.filter(F.action == "alb_claim"))
async def on_claim(query: CallbackQuery, sf, user: User) -> None:
    async with sf() as session, session.begin():
        fresh = await session.get(User, user.id)
        got = await album.claim(session, fresh)
    await query.answer("Награды получены" if got else "Нечего забирать")
    await _home(query, sf, user, got)


@router.callback_query(MenuCb.filter(F.action.startswith("alb_s_")))
async def on_section(query: CallbackQuery, callback_data: MenuCb, sf, user: User) -> None:
    section, _, screen = callback_data.action[6:].partition("_")
    if section not in album.SECTIONS or not screen.isdigit():
        await query.answer()
        return
    async with sf() as session:
        part = [p for p in await album.pages(session, user.id) if p.section == section]
    await query.answer()
    await show(
        query, section_text(section, part), section_kb(section, part, int(screen)), visual=None
    )


@router.callback_query(MenuCb.filter(F.action.startswith("alb_p_")))
async def on_page(query: CallbackQuery, callback_data: MenuCb, sf, user: User) -> None:
    section, _, index = callback_data.action[6:].partition("_")
    async with sf() as session:
        part = [p for p in await album.pages(session, user.id) if p.section == section]
    if section not in album.SECTIONS or not index.isdigit() or int(index) >= len(part):
        await query.answer("Страница не найдена.", show_alert=True)
        return
    page = part[int(index)]
    screen = int(index) // PER_SCREEN
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                _btn(album.SECTIONS[section], MenuCb(action=f"alb_s_{section}_{screen}"), "cards"),
                _btn("Альбом", MenuCb(action="album")),
            ]
        ]
    )
    await query.answer()
    await show(query, page_text(page), kb, visual=None)
