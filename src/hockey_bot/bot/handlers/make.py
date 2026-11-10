"""FACEOFF MAKE (game/make.py): the contest screen, the template, sending a work, the gallery of
works and the admins' buttons (take down, winner)."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from html import escape

from aiogram import F
from aiogram.filters import Command, Filter
from aiogram.types import (
    BufferedInputFile,
    CallbackQuery,
    FSInputFile,
    InlineKeyboardMarkup,
    InputMediaPhoto,
    Message,
)

from hockey_bot.bot import texts
from hockey_bot.bot.callbacks import MenuCb
from hockey_bot.bot.keyboards import _btn
from hockey_bot.bot.presentation import show
from hockey_bot.bot.routes import RouteTable
from hockey_bot.db.models import MakeEntry, User
from hockey_bot.game import economy, make
from hockey_bot.game.errors import GameError
from hockey_bot.paths import project_root

log = logging.getLogger(__name__)
router = RouteTable("make")
IMAGE_TYPES = ("image/png", "image/jpeg", "image/webp")


def _now() -> datetime:
    return datetime.now(UTC)


# --- texts -----------------------------------------------------------------------------------
def screen_text(v: make.View) -> str:
    head = texts.icon("cards", "🎨") + "<b>FACEOFF MAKE</b>"
    if v.contest is None:
        return "\n".join(
            [
                head,
                "",
                "Конкурсы дизайна от игроков: рисуете свою карточку по нашему шаблону — "
                "лучшая работа становится настоящей картой в игре.",
                "",
                "Сейчас конкурса нет. Новый объявим в канале и здесь.",
            ]
        )
    c = v.contest
    lines = [
        head + f" · «{escape(c['title'])}»",
        "",
        escape(c["task"]),
        "",
        texts.icon("gift", "🎁") + f"Приз: {escape(c['prize'])}.",
    ]
    if c.get("participation_coins"):
        lines.append(
            texts.icon("coin", "🪙")
            + f"За участие — {c['participation_coins']} монет каждому, чья работа в галерее, "
            "после конца конкурса."
        )
    if v.open:
        lines.append(
            texts.icon("history", "⏳")
            + f"Работы до {make.deadline(c)} включительно, итоги {c['result']}."
        )
    elif v.winners:
        names = ", ".join(escape(n) for n in v.winners)
        lines.append(texts.icon("trophy", "🏆") + f"Победитель: <b>{names}</b>.")
    else:
        lines.append(texts.icon("history", "⏳") + f"Приём работ закрыт, итоги {c['result']}.")
    lines += ["", f"Работ прислано: <b>{v.entries}</b>"]
    if v.mine or v.open:
        lines.append(
            texts.icon("check", "✅") + f"Ваших работ: <b>{v.used} из {economy.MAKE_MAX_WORKS}</b>"
        )
    if any(e.status == "winner" for e in v.mine):
        lines.append(texts.icon("trophy", "🏆") + "<b>Ваша работа победила!</b>")
    removed = sum(1 for e in v.mine if e.status == "removed")
    if removed:
        lines.append(texts.icon("dot", "▫️") + f"Снято модератором: {removed}.")
    if v.open:
        lines += [
            "",
            "<b>Как участвовать</b>",
            "1. Скачайте шаблон.",
            "2. Нарисуйте свою версию — в любом редакторе, ИИ тоже можно.",
            "3. Нажмите «Отправить работу» и пришлите картинку.",
            f"До {economy.MAKE_MAX_WORKS} работ на игрока; лишнюю можно удалить в «Мои работы».",
        ]
    return "\n".join(lines)


ASK = (
    texts.icon("cards", "🎨")
    + "<b>Отправьте работу</b>\n\n"
    + "Пришлите картинку: фото или файлом PNG / JPG до 10 МБ. "
    + "Лучше файлом — так не теряется качество. Можно несколько подряд, "
    + f"всего до {economy.MAKE_MAX_WORKS} работ.\n\n"
    + f"Жду картинки {economy.MAKE_INPUT_MINUTES} минут."
)


def accepted_text(contest: dict, used: int) -> str:
    left = economy.MAKE_MAX_WORKS - used
    tail = (
        f"Можно прислать ещё {left} — просто отправьте следующую картинку."
        if left
        else "Это все места. Чтобы прислать другую, удалите одну в «Мои работы»."
    )
    return (
        texts.icon("check", "✅")
        + f"<b>Работа принята!</b> Ваших работ: {used} из {economy.MAKE_MAX_WORKS}.\n\n"
        + f"Конкурс «{escape(contest['title'])}», итоги {contest['result']}. "
        + tail
    )


def entry_caption(contest: dict, index: int, total: int, name: str, status: str) -> str:
    mark = {
        "winner": texts.icon("trophy", "🏆") + "<b>Победитель</b>\n",
        "removed": texts.icon("dot", "▫️") + "Снята модератором\n",
    }.get(status, "")
    return (
        mark
        + f"<b>FACEOFF MAKE · «{escape(contest['title'])}»</b>\n"
        + f"Работа {index + 1} из {total} · {escape(name)}"
    )


def admin_caption(contest: dict, entry: MakeEntry, user: User, used: int) -> str:
    return (
        f"FACEOFF MAKE · «{escape(contest['title'])}»\n"
        + f"Работа #{entry.id} ({used} из {economy.MAKE_MAX_WORKS} у игрока) · "
        + f"{escape(user.display_name)}, tg {user.tg_id}, #{user.id}"
    )


# --- keyboards -------------------------------------------------------------------------------
def screen_kb(v: make.View) -> InlineKeyboardMarkup:
    rows = []
    if v.can_send:
        rows.append([_btn("Отправить работу", MenuCb(action="mk_send"), "cards", "success")])
    if v.open:
        rows.append([_btn("Скачать шаблон", MenuCb(action="mk_tpl"), "packs", "primary")])
    if v.mine:
        rows.append([_btn(f"Мои работы · {len(v.mine)}", MenuCb(action="mk_m_0"), "profile")])
    if v.entries:
        rows.append([_btn(f"Работы участников · {v.entries}", MenuCb(action="mk_g_0"), "top")])
    rows.append([_btn("Меню", MenuCb(action="main"))])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def gallery_kb(
    index: int, total: int, mine: bool = False, delete_id: int | None = None
) -> InlineKeyboardMarkup:
    """Pages of the gallery (all works) or of the player's own works (with «Удалить»)."""
    step = "mk_mn_" if mine else "mk_n_"
    nav = []
    if index > 0:
        nav.append(_btn("‹ Назад", MenuCb(action=f"{step}{index - 1}")))
    if index + 1 < total:
        nav.append(_btn("Дальше ›", MenuCb(action=f"{step}{index + 1}")))
    rows = [nav] if nav else []
    if delete_id is not None:
        rows.append([_btn("Удалить работу", MenuCb(action=f"mk_x_{delete_id}"), None, "danger")])
    rows.append([_btn("FACEOFF MAKE", MenuCb(action="make"), "cards")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_kb(entry_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_btn("Победитель", MenuCb(action=f"mk_win_{entry_id}"), "trophy", "success")],
            [_btn("Снять работу", MenuCb(action=f"mk_del_{entry_id}"), None, "danger")],
        ]
    )


# --- the section -----------------------------------------------------------------------------
async def open_screen(target, sf, user: User) -> None:
    async with sf() as session:
        v = await make.view(session, user.id, _now())
    if isinstance(target, CallbackQuery):
        await target.answer()
    await show(target, screen_text(v), screen_kb(v), visual="list")


@router.message(Command("make"))
async def cmd_make(message: Message, sf, user: User) -> None:
    await open_screen(message, sf, user)


@router.callback_query(MenuCb.filter(F.action == "make"))
async def on_make(query: CallbackQuery, sf, user: User) -> None:
    async with sf() as session, session.begin():
        await make.stop_asking(session, user.id)
    await open_screen(query, sf, user)


@router.callback_query(MenuCb.filter(F.action == "mk_tpl"))
async def on_template(query: CallbackQuery) -> None:
    contest = make.current(_now())
    if not make.is_open(contest):
        await query.answer("Сейчас приём работ закрыт.", show_alert=True)
        return
    await query.answer()
    await query.message.answer_document(
        FSInputFile(
            project_root() / "data" / contest["template"], f"{contest['key']}_template.png"
        ),
        caption=f"Шаблон FACEOFF MAKE · «{escape(contest['title'])}», 900×1260.",
    )


@router.callback_query(MenuCb.filter(F.action == "mk_send"))
async def on_send(query: CallbackQuery, sf, user: User) -> None:
    now = _now()
    async with sf() as session, session.begin():
        v = await make.view(session, user.id, now)
        if not v.open:
            await query.answer("Сейчас приём работ закрыт.", show_alert=True)
            return
        if not v.can_send:
            await query.answer(
                f"У вас уже {economy.MAKE_MAX_WORKS} работ. Удалите одну в «Мои работы».",
                show_alert=True,
            )
            return
        await make.ask(session, user.id, now)
    await query.answer()
    cancel = InlineKeyboardMarkup(inline_keyboard=[[_btn("Отмена", MenuCb(action="make"))]])
    await show(query, ASK, cancel, visual="list")


class MakePicture(Filter):
    """A picture (photo, or an image file) right after «Отправить работу»."""

    async def __call__(self, message: Message, sf=None, user: User | None = None) -> bool:
        if user is None or sf is None:
            return False
        if not message.photo and not (
            message.document and (message.document.mime_type or "").startswith("image/")
        ):
            return False
        async with sf() as session:
            return await make.asking(session, user.id, _now())


@router.message(MakePicture())
async def on_picture(message: Message, sf, user: User, settings=None) -> None:
    back = InlineKeyboardMarkup(inline_keyboard=[[_btn("FACEOFF MAKE", MenuCb(action="make"))]])
    if message.photo:
        photo_id = file_id = message.photo[-1].file_id
    else:
        doc = message.document
        if doc.mime_type not in IMAGE_TYPES:
            await message.answer("Нужна картинка PNG, JPG или WebP.", reply_markup=back)
            return
        if (doc.file_size or 0) > economy.MAKE_MAX_BYTES:
            await message.answer(
                "Файл больше 10 МБ — сожмите его и пришлите снова.", reply_markup=back
            )
            return
        # the file stays as it is (full quality); a photo copy is what the bot shows
        data = await message.bot.download(doc.file_id)
        copy = await message.answer_photo(
            BufferedInputFile(data.read(), "work.png"), caption="Ваша работа"
        )
        photo_id, file_id = copy.photo[-1].file_id, doc.file_id
    try:
        async with sf() as session, session.begin():
            fresh = await session.get(User, user.id, with_for_update=True)
            entry, used = await make.submit(session, fresh, photo_id, file_id, _now())
            if used >= economy.MAKE_MAX_WORKS:  # all places taken: pictures are not works now
                await make.stop_asking(session, user.id)
            else:  # more pictures may follow: the waiting time starts again
                await make.ask(session, user.id, _now())
            contest = make.by_key(entry.contest)
            entry_id = entry.id
            caption = admin_caption(contest, entry, fresh, used)
    except GameError as exc:
        await message.answer(texts.icon("help", "❓") + escape(exc.message), reply_markup=back)
        return
    log.info("make entry", extra={"entry_id": entry_id, "user_id": user.id})
    await show(message, accepted_text(contest, used), back, visual="list")
    for admin_id in getattr(settings, "admin_ids", ()) or ():
        try:
            await message.bot.send_photo(
                admin_id, photo_id, caption=caption, reply_markup=admin_kb(entry_id)
            )
        except Exception:
            log.warning("make admin notice failed", exc_info=True)


# --- the gallery -----------------------------------------------------------------------------
async def _gallery_page(sf, index: int, owner: User | None = None):
    """A page of all works, or of the owner's own works when `owner` is given."""
    now = _now()
    contest = make.current(now)
    if contest is None:
        return None
    async with sf() as session:
        if owner is None:
            works = await make.gallery(session, contest["key"])
        else:
            own = await make.mine_of(session, contest["key"], owner.id)
            works = [(e, owner.display_name) for e in own]
    if not works:
        return None
    index = max(0, min(index, len(works) - 1))
    entry, name = works[index]
    caption = entry_caption(contest, index, len(works), name, entry.status)
    deletable = owner is not None and entry.status == "active" and make.is_open(contest, now)
    markup = gallery_kb(index, len(works), owner is not None, entry.id if deletable else None)
    return entry.photo_id, caption, markup


@router.callback_query(MenuCb.filter(F.action.startswith("mk_g_")))
async def on_gallery(query: CallbackQuery, callback_data: MenuCb, sf) -> None:
    page = await _gallery_page(sf, int(callback_data.action[5:]))
    if page is None:
        await query.answer("Работ пока нет.", show_alert=True)
        return
    await query.answer()
    photo, caption, markup = page
    await query.message.answer_photo(photo, caption=caption, reply_markup=markup)


@router.callback_query(MenuCb.filter(F.action.startswith("mk_m_")))
async def on_mine(query: CallbackQuery, callback_data: MenuCb, sf, user: User) -> None:
    page = await _gallery_page(sf, int(callback_data.action[5:]), user)
    if page is None:
        await query.answer("У вас пока нет работ.", show_alert=True)
        return
    await query.answer()
    photo, caption, markup = page
    await query.message.answer_photo(photo, caption=caption, reply_markup=markup)


@router.callback_query(MenuCb.filter(F.action.startswith("mk_n_")))
async def on_gallery_nav(query: CallbackQuery, callback_data: MenuCb, sf) -> None:
    await _flip(query, await _gallery_page(sf, int(callback_data.action[5:])))


@router.callback_query(MenuCb.filter(F.action.startswith("mk_mn_")))
async def on_mine_nav(query: CallbackQuery, callback_data: MenuCb, sf, user: User) -> None:
    await _flip(query, await _gallery_page(sf, int(callback_data.action[6:]), user))


@router.callback_query(MenuCb.filter(F.action.startswith("mk_x_")))
async def on_delete_own(query: CallbackQuery, callback_data: MenuCb, sf, user: User) -> None:
    """The author deletes his work (owner and contest stage re-checked in make.delete_own)."""
    try:
        async with sf() as session, session.begin():
            await make.delete_own(session, user.id, int(callback_data.action[5:]), _now())
    except GameError as exc:
        await query.answer(exc.message, show_alert=True)
        return
    page = await _gallery_page(sf, 0, user)
    if page is None:
        await query.answer("Работа удалена")
        await query.message.edit_reply_markup(reply_markup=None)
        await open_screen(query.message, sf, user)
        return
    await _flip(query, page, "Работа удалена")


async def _flip(query: CallbackQuery, page, note: str | None = None) -> None:
    if page is None:
        await query.answer("Работ пока нет.", show_alert=True)
        return
    await query.answer(note)
    photo, caption, markup = page
    try:
        await query.message.edit_media(
            InputMediaPhoto(media=photo, caption=caption, parse_mode="HTML"), reply_markup=markup
        )
    except Exception:  # an old message that cannot be edited: a new one
        await query.message.answer_photo(photo, caption=caption, reply_markup=markup)


# --- admins ----------------------------------------------------------------------------------
def _is_admin(query_or_message, settings) -> bool:
    return bool(settings) and query_or_message.from_user.id in settings.admin_ids


async def _notify(bot, tg_id: int, text: str) -> None:
    try:
        await bot.send_message(tg_id, text)
    except Exception:
        log.warning("make player notice failed", exc_info=True)


async def remove_entry(bot, sf, admin_tg_id: int, entry_id: int) -> str:
    async with sf() as session, session.begin():
        entry = await make.remove(session, admin_tg_id, entry_id)
        author = await session.get(User, entry.user_id)
        contest = make.by_key(entry.contest)
    await _notify(
        bot,
        author.tg_id,
        texts.icon("help", "❓")
        + f"Ваша работа в конкурсе FACEOFF MAKE «{escape(contest['title'])}» снята модератором.",
    )
    return f"Работа #{entry_id} снята."


async def choose_winner(bot, sf, admin_tg_id: int, entry_id: int) -> str:
    async with sf() as session, session.begin():
        entry, author, fresh = await make.pick_winner(session, admin_tg_id, entry_id)
        contest = make.by_key(entry.contest)
        file_id = entry.file_id
    if not fresh:
        return f"Работа #{entry_id} уже победитель."
    await _notify(
        bot,
        author.tg_id,
        texts.icon("trophy", "🏆")
        + f"<b>Ваша работа победила в конкурсе FACEOFF MAKE «{escape(contest['title'])}»!</b>\n\n"
        + f"Приз: {escape(contest['prize'])}. Мы напишем вам, когда карта будет готова.",
    )
    try:  # the original file in full quality, to draw the prize card
        await bot.send_document(admin_tg_id, file_id, caption=f"Оригинал работы #{entry_id}")
    except Exception:
        log.info("make original is a photo", extra={"entry_id": entry_id})
    return (
        f"Работа #{entry_id} — победитель. Автор: {escape(author.display_name)}, "
        f"tg {author.tg_id}. Ему отправлено уведомление."
    )


@router.callback_query(MenuCb.filter(F.action.startswith("mk_del_")))
async def on_remove(query: CallbackQuery, callback_data: MenuCb, sf, settings=None) -> None:
    if not _is_admin(query, settings):
        await query.answer("Только для администраторов.", show_alert=True)
        return
    try:
        note = await remove_entry(query.bot, sf, query.from_user.id, int(callback_data.action[7:]))
    except GameError as exc:
        await query.answer(exc.message, show_alert=True)
        return
    await query.answer(note)
    await query.message.edit_reply_markup(reply_markup=None)


@router.callback_query(MenuCb.filter(F.action.startswith("mk_win_")))
async def on_winner(query: CallbackQuery, callback_data: MenuCb, sf, settings=None) -> None:
    if not _is_admin(query, settings):
        await query.answer("Только для администраторов.", show_alert=True)
        return
    try:
        note = await choose_winner(query.bot, sf, query.from_user.id, int(callback_data.action[7:]))
    except GameError as exc:
        await query.answer(exc.message, show_alert=True)
        return
    await query.answer("Победитель выбран")
    await query.message.answer(note)


@router.message(Command("make_entries"))
async def cmd_entries(message: Message, sf, settings=None) -> None:
    if not _is_admin(message, settings):
        return
    contest = make.current(_now())
    if contest is None:
        await message.answer("Конкурса FACEOFF MAKE сейчас нет.")
        return
    async with sf() as session:
        works = await make.gallery(session, contest["key"])
    lines = [f"FACEOFF MAKE · «{escape(contest['title'])}»: работ {len(works)}", ""]
    lines += [
        f"#{e.id} · {escape(name)}{' · победитель' if e.status == 'winner' else ''}"
        for e, name in works[-60:]
    ]
    lines += [
        "",
        "/make_win &lt;id&gt; — победитель, /make_del &lt;id&gt; — снять работу",
        "/make_zip — все работы одним архивом",
    ]
    await message.answer("\n".join(lines))


@router.message(Command("make_zip"))
async def cmd_zip(message: Message, sf, settings=None) -> None:
    """Every work of the contest in one ZIP (originals + a contact sheet), for the admins."""
    from aiogram.types import BufferedInputFile

    from hockey_bot.bot.make_zip import build

    if not _is_admin(message, settings):
        return
    contest = make.current(_now()) or economy.MAKE_CONTESTS[-1]
    async with sf() as session:
        works = await make.gallery(session, contest["key"])
    if not works:
        await message.answer("Работ пока нет.")
        return
    await message.answer(f"Собираю архив: работ {len(works)}…")
    parts, packed, failed = await build(message.bot, [(e.id, name, e.file_id) for e, name in works])
    for i, data in enumerate(parts, start=1):
        suffix = f"_part{i}" if len(parts) > 1 else ""
        caption = f"FACEOFF MAKE · «{escape(contest['title'])}» · работ {packed}"
        if len(parts) > 1:
            caption += f" · часть {i} из {len(parts)}"
        if failed and i == 1:
            caption += f" · не скачалось: {failed}"
        await message.answer_document(
            BufferedInputFile(data, f"faceoff_make_{contest['key']}{suffix}.zip"),
            caption=caption,
        )


@router.message(Command("make_win", "make_del"))
async def cmd_decide(message: Message, sf, settings=None) -> None:
    if not _is_admin(message, settings):
        return
    command, _, arg = (message.text or "").partition(" ")
    if not arg.strip().lstrip("#").isdigit():
        await message.answer("Формат: /make_win &lt;id&gt; или /make_del &lt;id&gt;")
        return
    entry_id = int(arg.strip().lstrip("#"))
    action = choose_winner if command.startswith("/make_win") else remove_entry
    try:
        note = await action(message.bot, sf, message.from_user.id, entry_id)
    except GameError as exc:
        note = exc.message
    await message.answer(note)


def part_notice(title: str, coins: int) -> str:
    return (
        texts.icon("coin", "🪙")
        + f"<b>FACEOFF MAKE · «{escape(title)}»: +{coins} монет за участие</b>\n\n"
        + "Спасибо за работу! Итоги конкурса — в разделе FACEOFF MAKE."
    )
