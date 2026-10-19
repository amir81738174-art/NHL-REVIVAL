"""Inline keyboards of the creators section (hub, pages, panel, tournaments, giveaways)."""

from __future__ import annotations

from datetime import datetime

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from hockey_bot.bot.callbacks import CrCb, MenuCb
from hockey_bot.bot.creator_texts import hhmm, when
from hockey_bot.bot.keyboards import _btn
from hockey_bot.db.models import Creator, Giveaway, Tournament, TournamentEntry
from hockey_bot.game import economy, tournaments

MENU = _btn("Меню", MenuCb(action="main"))
HUB = _btn("Креаторы", MenuCb(action="creators"))


def _kb(rows) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[r for r in rows if r])


def hub(is_creator: bool, applied: bool) -> InlineKeyboardMarkup:
    if is_creator:
        own = [_btn("Панель креатора", CrCb(action="panel"), "trophy", "primary")]
    elif applied:
        own = []
    else:
        own = [_btn("Стать креатором", CrCb(action="apply"), "trophy", "primary")]
    return _kb(
        [
            [
                _btn("Турниры", CrCb(action="tlist"), "challenge", "success"),
                _btn("Розыгрыши", CrCb(action="glist"), "gift", "success"),
            ],
            [_btn("Все креаторы", CrCb(action="list"), "profile")],
            own,
            [MENU],
        ]
    )


def creator_list(rows: list[Creator]) -> InlineKeyboardMarkup:
    return _kb(
        [[_btn(c.handle, CrCb(action="page", ref=c.id), "profile")] for c in rows[:20]]
        + [[HUB, MENU]]
    )


def creator_page(
    creator: Creator, supported: bool, live: list[Tournament], open_giveaways: list[Giveaway]
) -> InlineKeyboardMarkup:
    rows = []
    if not supported:
        rows.append(
            [_btn("Поддержать", CrCb(action="support", ref=creator.id), "trophy", "success")]
        )
    rows.append([InlineKeyboardButton(text="Канал креатора", url=creator.channel_url)])
    rows += [[_btn(t.title, CrCb(action="t", ref=t.id), "challenge")] for t in live[:3]]
    rows += [
        [_btn(f"Розыгрыш · итоги {hhmm(g.ends_at)}", CrCb(action="g", ref=g.id), "gift")]
        for g in open_giveaways[:2]
    ]
    rows.append([_btn("Все креаторы", CrCb(action="list")), MENU])
    return _kb(rows)


def apply_intro(can_apply: bool) -> InlineKeyboardMarkup:
    rows = (
        [[_btn("Подать заявку", CrCb(action="apply_go"), "trophy", "success")]] if can_apply else []
    )
    return _kb(rows + [[HUB, MENU]])


def cancel_input() -> InlineKeyboardMarkup:
    return _kb([[_btn("Отмена", CrCb(action="ask_stop"))]])


def application_admin(app_id: int) -> InlineKeyboardMarkup:
    return _kb(
        [
            [
                _btn("Одобрить", CrCb(action="app_ok", ref=app_id), "check", "success"),
                _btn("Отклонить", CrCb(action="app_no", ref=app_id), None, "danger"),
            ]
        ]
    )


def panel() -> InlineKeyboardMarkup:
    return _kb(
        [
            [_btn("Создать турнир", CrCb(action="tc"), "challenge", "success")],
            [_btn("Создать розыгрыш", CrCb(action="gc"), "gift", "success")],
            [
                _btn("Мои турниры", CrCb(action="tmine")),
                _btn("Мои розыгрыши", CrCb(action="gmine")),
            ],
            [_btn("Пост-приглашение для канала", CrCb(action="invite"), "play", "primary")],
            [_btn("Моя страница", CrCb(action="page_me")), MENU],
        ]
    )


def back_to_panel() -> InlineKeyboardMarkup:
    return _kb([[_btn("Панель креатора", CrCb(action="panel"), "trophy")], [MENU]])


# --- tournaments -------------------------------------------------------------------------------


def tournament_list(
    rows: list[Tournament], back_to_panel_too: bool = False
) -> InlineKeyboardMarkup:
    buttons = [
        [_btn(f"{t.title} · {t.players}/{t.size}", CrCb(action="t", ref=t.id), "challenge")]
        for t in rows
    ]
    tail = [_btn("Панель креатора", CrCb(action="panel"))] if back_to_panel_too else [HUB]
    return _kb(buttons + [tail + [MENU]])


def tournament(
    t: Tournament, entry: TournamentEntry | None, is_owner: bool
) -> InlineKeyboardMarkup:
    rows = []
    if t.status in tournaments.OPEN:
        if entry is None:
            if t.players < t.size:
                rows.append(
                    [_btn("Участвовать", CrCb(action="tjoin", ref=t.id), "play", "success")]
                )
        else:
            if t.status == "checkin" and entry.confirmed_at is None:
                rows.append(
                    [_btn("Подтвердить участие", CrCb(action="tok", ref=t.id), "check", "success")]
                )
            elif t.status == "checkin":
                rows.append([_btn("Обновить состав", CrCb(action="tok", ref=t.id), "lineup")])
            rows.append([_btn("Выйти из турнира", CrCb(action="tleave", ref=t.id))])
        rows.append([_btn("Состав", MenuCb(action="lineup"), "lineup")])
    else:
        rows.append([_btn("Сетка", CrCb(action="tbr", ref=t.id), "challenge", "primary")])
    if is_owner:
        if t.status in tournaments.OPEN:
            rows.append(
                [
                    _btn("Пост для канала", CrCb(action="tpost", ref=t.id), "play", "primary"),
                    _btn("Название", CrCb(action="tname", ref=t.id)),
                ]
            )
            rows.append([_btn("Отменить турнир", CrCb(action="tcancel", ref=t.id), None, "danger")])
        elif t.status == "finished":
            rows.append([_btn("Пост с итогами", CrCb(action="tres", ref=t.id), "play", "primary")])
    rows.append(
        [_btn("Обновить", CrCb(action="t", ref=t.id)), _btn("Турниры", CrCb(action="tlist")), MENU]
    )
    return _kb(rows)


def bracket(t: Tournament) -> InlineKeyboardMarkup:
    return _kb(
        [
            [_btn("Обновить сетку", CrCb(action="tbr", ref=t.id), "challenge")],
            [_btn("Турнир", CrCb(action="t", ref=t.id)), MENU],
        ]
    )


def checkin(t_id: int) -> InlineKeyboardMarkup:
    return _kb(
        [
            [_btn("Подтвердить участие", CrCb(action="tok", ref=t_id), "check", "success")],
            [_btn("Турнир", CrCb(action="t", ref=t_id))],
        ]
    )


def to_tournament(t_id: int, bracket_first: bool = True) -> InlineKeyboardMarkup:
    first = _btn("Сетка", CrCb(action="tbr", ref=t_id), "challenge", "primary")
    return _kb(
        [[first], [_btn("Турнир", CrCb(action="t", ref=t_id)), MENU]]
        if bracket_first
        else [[_btn("Турнир", CrCb(action="t", ref=t_id)), MENU]]
    )


def create_size() -> InlineKeyboardMarkup:
    return _kb(
        [
            [
                _btn(f"{n} игроков", CrCb(action="tc_rule", val=str(n)), "challenge")
                for n in economy.TOURNAMENT_SIZES
            ]
        ]
        + [[_btn("Панель креатора", CrCb(action="panel"))]]
    )


def create_rule(size: int) -> InlineKeyboardMarkup:
    labels = {"open": "Открытый", "ovr75": "До OVR 75", "nhl": "Только НХЛ", "khl": "Только КХЛ"}
    rows = [
        [
            _btn(labels[code], CrCb(action="tc_time", val=f"{size}|{code}"))
            for code in ("open", "ovr75")
        ],
        [
            _btn(labels[code], CrCb(action="tc_time", val=f"{size}|{code}"))
            for code in ("nhl", "khl")
        ],
    ]
    return _kb(rows + [[_btn("Назад", CrCb(action="tc"))]])


def create_time(size: int, rule: str, choices: list[datetime]) -> InlineKeyboardMarkup:
    buttons = [
        _btn(
            when(at).replace(" МСК", ""),
            CrCb(action="tc_ok", ref=int(at.timestamp()) // 60, val=f"{size}|{rule}"),
        )
        for at in choices
    ]
    rows = [buttons[i : i + 2] for i in range(0, len(buttons), 2)]
    return _kb(rows + [[_btn("Назад", CrCb(action="tc_rule", val=str(size)))]])


def create_confirm(size: int, rule: str, minute: int) -> InlineKeyboardMarkup:
    return _kb(
        [
            [
                _btn(
                    "Создать турнир",
                    CrCb(action="tc_go", ref=minute, val=f"{size}|{rule}"),
                    "check",
                    "success",
                )
            ],
            [
                _btn("Назад", CrCb(action="tc_time", val=f"{size}|{rule}")),
                _btn("Панель креатора", CrCb(action="panel")),
            ],
        ]
    )


# --- giveaways ---------------------------------------------------------------------------------


def giveaway_list(rows: list[Giveaway], back_to_panel_too: bool = False) -> InlineKeyboardMarkup:

    buttons = [
        [
            _btn(
                f"{g.prize_label} · {hhmm(g.ends_at)}",
                CrCb(action="g", ref=g.id),
                "gift",
            )
        ]
        for g in rows
    ]
    tail = [_btn("Панель креатора", CrCb(action="panel"))] if back_to_panel_too else [HUB]
    return _kb(buttons + [tail + [MENU]])


def giveaway(g: Giveaway, joined: bool, is_owner: bool) -> InlineKeyboardMarkup:
    rows = []
    if g.status == "open" and not joined and not is_owner:
        rows.append([_btn("Участвовать", CrCb(action="gjoin", ref=g.id), "gift", "success")])
    if is_owner:
        if g.status == "open":
            rows.append(
                [_btn("Пост для канала", CrCb(action="gpost", ref=g.id), "play", "primary")]
            )
            if g.entries == 0:
                rows.append(
                    [_btn("Отменить розыгрыш", CrCb(action="gcancel", ref=g.id), None, "danger")]
                )
        elif g.status == "drawn":
            rows.append([_btn("Пост с итогами", CrCb(action="gres", ref=g.id), "play", "primary")])
    rows.append(
        [
            _btn("Обновить", CrCb(action="g", ref=g.id)),
            _btn("Розыгрыши", CrCb(action="glist")),
            MENU,
        ]
    )
    return _kb(rows)


def create_prize() -> InlineKeyboardMarkup:
    rows = [
        [_btn(spec["title"], CrCb(action="gc_n", val=code), "gift")]
        for code, spec in economy.GIVEAWAY_PRIZES.items()
    ]
    rows.append(
        [
            _btn("Свои монеты", CrCb(action="gc_coins"), "coin", "primary"),
            _btn("Свои карты", CrCb(action="gc_cards"), "cards", "primary"),
        ]
    )
    return _kb(rows + [[_btn("Панель креатора", CrCb(action="panel"))]])


def create_own_coins() -> InlineKeyboardMarkup:
    buttons = [
        _btn(f"{each} монет", CrCb(action="gc_n", val=f"own_coins={each}"))
        for each in economy.GIVEAWAY_OWN_COINS_CHOICES
    ]
    rows = [buttons[i : i + 3] for i in range(0, len(buttons), 3)]
    return _kb(rows + [[_btn("Назад", CrCb(action="gc"))]])


def create_own_cards(
    page_cards, selected_ids: set[int], page: int, pages: int
) -> InlineKeyboardMarkup:
    rows = [
        [
            InlineKeyboardButton(
                text=("✓ " if c.id in selected_ids else "") + f"{c.short_name} · {c.ovr}",
                callback_data=CrCb(action="gc_card", ref=c.id, val=str(page)).pack(),
            )
        ]
        for c in page_cards
    ]
    nav = []
    if page > 0:
        nav.append(_btn("‹ Назад", CrCb(action="gc_cards", ref=page - 1)))
    if page + 1 < pages:
        nav.append(_btn("Дальше ›", CrCb(action="gc_cards", ref=page + 1)))
    if nav:
        rows.append(nav)
    if selected_ids:
        rows.append(
            [
                _btn(
                    f"Разыграть {len(selected_ids)} · выбрать время",
                    CrCb(action="gc_h", val=f"own_cards|{len(selected_ids)}"),
                    "gift",
                    "success",
                )
            ]
        )
    return _kb(rows + [[_btn("К призам", CrCb(action="gc"))]])


def create_winners(prize: str) -> InlineKeyboardMarkup:
    if prize.startswith("own_coins="):
        top = max(economy.GIVEAWAY_WINNER_CHOICES)
        back = CrCb(action="gc_coins")
    else:
        top = economy.GIVEAWAY_PRIZES[prize]["max_winners"]
        back = CrCb(action="gc")
    buttons = [
        _btn(str(n), CrCb(action="gc_h", val=f"{prize}|{n}"))
        for n in economy.GIVEAWAY_WINNER_CHOICES
        if n <= top
    ]
    return _kb([buttons, [_btn("Назад", back)]])


def create_duration(prize: str, count: int) -> InlineKeyboardMarkup:
    names = {1: "1 час", 6: "6 часов", 24: "24 часа", 72: "3 дня"}
    buttons = [
        _btn(names.get(h, f"{h} ч"), CrCb(action="gc_go", ref=h, val=f"{prize}|{count}"))
        for h in economy.GIVEAWAY_DURATIONS_HOURS
    ]
    back = CrCb(action="gc_cards") if prize == "own_cards" else CrCb(action="gc_n", val=prize)
    return _kb([buttons[:2], buttons[2:], [_btn("Назад", back)]])


def won_prize() -> InlineKeyboardMarkup:
    return _kb([[_btn("Магазин", MenuCb(action="packs"), "packs", "success"), MENU]])


def to_pass() -> InlineKeyboardMarkup:
    return _kb([[_btn("FACEOFF Pass", MenuCb(action="pass"), "pass", "success"), MENU]])


def to_panel() -> InlineKeyboardMarkup:
    return _kb([[_btn("Открыть панель креатора", CrCb(action="panel"), "trophy", "success")]])
