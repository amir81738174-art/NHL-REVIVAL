"""«Сборки»: list of challenges, the cards autofill would hand in, confirmation."""

from __future__ import annotations

from datetime import UTC, datetime
from html import escape

from aiogram import F
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from hockey_bot.bot import keyboards, texts
from hockey_bot.bot.callbacks import MenuCb, SbcCb
from hockey_bot.bot.presentation import show
from hockey_bot.bot.routes import RouteTable
from hockey_bot.db.models import User
from hockey_bot.game import economy, sbc
from hockey_bot.game.errors import GameError

router = RouteTable("sbc")
REPEAT = {
    "once": "один раз",
    "daily": "каждый день",
    "weekly": "каждую неделю",
    "monthly": "каждый месяц",
}


def _left(until: datetime | None, now: datetime) -> str:
    if until is None:
        return ""
    minutes = max(0, int((until - now).total_seconds() // 60))
    days, rest = divmod(minutes, 24 * 60)
    return f"{days} д {rest // 60} ч" if days else f"{rest // 60} ч {rest % 60} мин"


def list_text(rows: list[sbc.Row], now: datetime) -> str:
    main = [r for r in rows if r.spec.group == "main"]
    lines = [
        texts.icon("cards", "🃏") + "<b>Сборки</b>",
        "Сдайте ненужные карты и получите карту получше. Что сдаёте и что получаете, "
        "видно до подтверждения. Карты из состава не берутся.",
        "",
    ]
    for r in main:
        if r.done:
            mark = "✅"
            state = f"сделано · снова через {_left(r.resets, now)}" if r.resets else "сделано"
        else:
            mark = "🟢" if r.ready else "▫️"
            state = "можно собрать" if r.ready else "не хватает карт"
        lines.append(f"{mark} <b>{escape(r.spec.title)}</b> · {REPEAT[r.spec.repeat]}")
        lines.append(f"   {', '.join(sbc.conditions(r.spec))} → {sbc.reward_text(r.spec)}")
        lines.append(f"   {state}")
    trf = [r for r in rows if r.spec.group == "transfers"]
    if trf:
        lines += [
            "",
            texts.icon("cards", "🔁")
            + f"<b>Трансферные сборки</b> · {sum(r.done for r in trf)}/{len(trf)} сделано: "
            f"{economy.TRANSFER_SBC_COUNT} обычные карты прежнего клуба игрока → его карта "
            "Transfers. Кнопка «Трансферы» ниже.",
        ]
    return "\n".join(lines)


def transfers_text(rows: list[sbc.Row]) -> str:
    trf = [r for r in rows if r.spec.group == "transfers"]
    lines = [
        texts.icon("cards", "🔁") + "<b>Трансферные сборки</b>",
        f"Сдайте {economy.TRANSFER_SBC_COUNT} обычные карты клуба, из которого ушёл игрок, — "
        "и получите его карту Transfers (OVR 72–76). Каждая сборка — один раз.",
        "",
    ]
    for r in trf:
        if r.done:
            mark = texts.icon("check", "✅")
        else:
            mark = texts.icon("play", "🟢") if r.ready else texts.icon("dot", "▫️")
        lines.append(
            f"{mark}<b>{escape(r.spec.title.split(' · ', 1)[1])}</b> ← "
            f"{economy.TRANSFER_SBC_COUNT} карты «{escape(r.spec.club_ru or '')}»"
        )
    return "\n".join(lines)


def _label(r: sbc.Row) -> str:
    mark = "✅ " if r.done else ("🟢 " if r.ready else "")
    return f"{mark}{r.spec.title}"


async def _show_list(target, sf, user: User, group: str = "main") -> None:
    now = datetime.now(UTC)
    async with sf() as session:
        rows = await sbc.overview(session, user.id, now)
    shown = [
        (r.spec.code, _label(r), r.ready and not r.done) for r in rows if r.spec.group == group
    ]
    if group == "transfers":
        await show(target, transfers_text(rows), keyboards.sbc_list(shown, back=True), visual="sbc")
        return
    trf = [r for r in rows if r.spec.group == "transfers"]
    ready = sum(r.ready and not r.done for r in trf)
    label = (
        f"Трансферы · {sum(r.done for r in trf)}/{len(trf)}"
        + (f" · можно {ready}" if ready else "")
        if trf
        else None
    )
    await show(target, list_text(rows, now), keyboards.sbc_list(shown, label), visual="sbc")


@router.message(Command("sbc"))
async def cmd_sbc(message: Message, sf, user: User) -> None:
    await _show_list(message, sf, user)


@router.callback_query(MenuCb.filter(F.action == "sbc"))
async def on_menu(query: CallbackQuery, sf, user: User) -> None:
    await query.answer()
    await _show_list(query, sf, user)


async def _show_detail(query: CallbackQuery, sf, user: User, code: str, note: str = "") -> None:
    now = datetime.now(UTC)
    try:
        async with sf() as session:
            spec, cards, done = await sbc.proposal(session, user.id, code, now)
    except GameError as exc:
        await query.answer(exc.message, show_alert=True)
        return
    lines = ([note, ""] if note else []) + [
        texts.icon("cards", "🃏") + f"<b>{escape(spec.title)}</b> · {REPEAT[spec.repeat]}",
        "Условия: " + ", ".join(sbc.conditions(spec)),
        "Награда: " + sbc.reward_text(spec),
        "",
    ]
    h = None
    if done:
        until = sbc.resets_at(spec, now)
        lines.append("✅ Уже сделано." + (f" Снова через {_left(until, now)}." if until else ""))
    elif cards is None:
        lines.append(
            "Не хватает подходящих карт. Карты на выбор и трофеи дня дают новые — "
            "или поменяйтесь с друзьями."
        )
    else:
        avg = sum(c.base_ovr for c in cards) / len(cards)
        lines.append(
            f"Будут сданы ({len(cards)}, средний OVR {avg:.1f}) — самые дешёвые подходящие:"
        )
        for c in cards:
            lines.append(f"• {c.base_ovr} · {escape(c.name)} · {c.position} · {escape(c.club_ru)}")
        h = sbc.selection_hash(cards)
    await show(
        query,
        "\n".join(lines),
        keyboards.sbc_detail(spec.code, h, transfers=spec.group == "transfers"),
        visual="list",
    )


@router.callback_query(SbcCb.filter())
async def on_sbc(query: CallbackQuery, callback_data: SbcCb, sf, user: User) -> None:
    cb = callback_data
    if cb.action in ("list", "tlist"):
        await query.answer()
        await _show_list(query, sf, user, "transfers" if cb.action == "tlist" else "main")
        return
    if cb.action == "view":
        await query.answer()
        await _show_detail(query, sf, user, cb.code)
        return
    now = datetime.now(UTC)
    try:
        async with sf() as session, session.begin():
            spec, cards, rewards = await sbc.complete(session, user, cb.code, cb.h, now)
    except GameError as exc:
        await query.answer(exc.message, show_alert=True)
        await _show_detail(query, sf, user, cb.code)
        return
    await query.answer("Сборка сдана!")
    note = (
        f"🎉 <b>{escape(spec.title)}</b>: сдано {len(cards)} карт.\n"
        f"Награда: {escape(', '.join(rewards))}"
    )
    await _show_detail(query, sf, user, cb.code, note)
