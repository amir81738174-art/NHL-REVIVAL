"""Squad building challenges («Сборки», like SBC in Ultimate Team).

The player hands in usual cards that meet the conditions and gets a known reward. Nothing is
random: the conditions, the reward and the exact cards handed in are on the screen before he
confirms. Only usual cards (collection "default") that are not in the line and not in an open
trade can be handed in. Autofill takes the cheapest cards that fit, the player confirms.
Every completion is paid once per period through grant_once (keys "sbc:<code>:<period>").
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import CardTemplate, LineupSlot, Trade, TradeItem, User, UserCard
from hockey_bot.game import economy, loot
from hockey_bot.game.errors import AlreadyDone, GameError, NotFound
from hockey_bot.game.ledger import grant_once, lock_user

MSK = timedelta(hours=economy.DAILY_RESET_UTC_OFFSET_HOURS)


@dataclass(frozen=True, slots=True)
class Spec:
    code: str
    title: str
    repeat: str  # once | daily | weekly | monthly
    count: int
    min_each: int | None = None
    min_avg: float | None = None
    same_club: bool = False
    league: str | None = None
    positions: tuple[str, ...] | None = None  # one card per listed position, count = len
    rewards: tuple[tuple[str, object], ...] = ()
    club: str | None = None  # every card from this club (with `league`)
    club_ru: str | None = None
    group: str = "main"  # main | transfers (own list)
    reward_label: str | None = None


def _transfer(template_id: str, name: str, club: str, club_ru: str) -> Spec:
    """«Трансферная сборка»: cards of the player's old club for his Transfers card."""
    return Spec(
        code="trf_" + template_id.rsplit("_", 1)[1].lower(),
        title=f"Трансфер · {name}",
        repeat="once",
        count=economy.TRANSFER_SBC_COUNT,
        league=template_id.split(":")[1][:3],
        club=club,
        club_ru=club_ru,
        group="transfers",
        rewards=(("template", (template_id, 0)),),
        reward_label=f"карта Transfers · {name}",
    )


SPECS: tuple[Spec, ...] = tuple(Spec(**row) for row in economy.SBC) + tuple(
    _transfer(*row) for row in economy.TRANSFER_SBC
)
BY_CODE = {s.code: s for s in SPECS}


@dataclass(frozen=True, slots=True)
class Card:
    id: int
    template_id: str
    name: str
    base_ovr: int
    position: str
    league: str
    club: str
    club_ru: str


def msk_day(now: datetime) -> date:
    return (now + MSK).date()


def period_key(spec: Spec, now: datetime) -> str:
    day = msk_day(now)
    if spec.repeat == "daily":
        return f"sbc:{spec.code}:{day.isoformat()}"
    if spec.repeat == "weekly":
        return f"sbc:{spec.code}:w{(day - timedelta(days=day.weekday())).isoformat()}"
    if spec.repeat == "monthly":
        return f"sbc:{spec.code}:m{day:%Y-%m}"
    return f"sbc:{spec.code}"


def resets_at(spec: Spec, now: datetime) -> datetime | None:
    day = msk_day(now)
    if spec.repeat == "daily":
        nxt = day + timedelta(days=1)
    elif spec.repeat == "weekly":
        nxt = day - timedelta(days=day.weekday()) + timedelta(days=7)
    elif spec.repeat == "monthly":
        nxt = (day.replace(day=28) + timedelta(days=4)).replace(day=1)
    else:
        return None
    return datetime(nxt.year, nxt.month, nxt.day, tzinfo=now.tzinfo) - MSK


def conditions(spec: Spec) -> list[str]:
    out = []
    if spec.positions:
        out.append(f"{spec.count} карт, по одной на позицию")
    else:
        out.append(f"{spec.count} {_cards_word(spec.count)}")
    if spec.league:
        out.append("только " + ("НХЛ" if spec.league == "NHL" else "КХЛ"))
    if spec.club:
        out.append(f"все из клуба «{spec.club_ru}»")
    if spec.same_club:
        out.append("все из одного клуба")
    if spec.min_each:
        out.append(f"каждая OVR {spec.min_each}+")
    if spec.min_avg:
        out.append(f"средний OVR {spec.min_avg:g}+")
    return out


def reward_text(spec: Spec) -> str:
    from hockey_bot.game.packs import pack_name

    if spec.reward_label:
        return spec.reward_label
    parts: list[str] = []
    counts: dict[str, int] = {}
    for kind, value in spec.rewards:
        if kind == "coins":
            text = f"{value} монет"
        elif kind == "pack":
            text = pack_name(str(value))
        else:
            text = pack_name(f"pick:{value}")
        if text not in counts:
            parts.append(text)
        counts[text] = counts.get(text, 0) + 1
    return " + ".join(f"{counts[t]} × {t}" if counts[t] > 1 else t for t in parts)


def _cards_word(n: int) -> str:
    if n % 10 == 1 and n % 100 != 11:
        return "любая карта"
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return "любые карты"
    return "любых карт"


async def usable_cards(session: AsyncSession, user_id: int) -> list[Card]:
    """Usual cards that may be handed in: not in the line and not in an open trade."""
    in_line = select(LineupSlot.user_card_id).where(LineupSlot.user_id == user_id)
    in_trade = (
        select(TradeItem.card_id)
        .join(Trade, Trade.id == TradeItem.trade_id)
        .where(Trade.status.in_(("invited", "open", "proposed")))
    )
    rows = (
        await session.execute(
            select(UserCard.id, CardTemplate)
            .join(CardTemplate, CardTemplate.id == UserCard.template_id)
            .where(
                UserCard.user_id == user_id,
                CardTemplate.collection == "default",
                UserCard.id.not_in(in_line),
                UserCard.id.not_in(in_trade),
            )
        )
    ).all()
    cards = [
        Card(
            card_id,
            t.id,
            f"{t.first_name.title()} {t.last_name.title()}",
            t.base_ovr,
            t.position,
            t.league,
            t.club,
            t.club_ru,
        )
        for card_id, t in rows
    ]
    return sorted(cards, key=lambda c: (c.base_ovr, c.id))


def _fits(slot: str, position: str) -> bool:
    return position == slot or (position == "D" and slot in ("LD", "RD"))


def check(spec: Spec, cards: list[Card]) -> str | None:
    """None if these cards complete the challenge, otherwise the reason."""
    if len(cards) != spec.count or len({c.id for c in cards}) != len(cards):
        return f"Нужно ровно {spec.count} разных карт."
    if spec.league and any(c.league != spec.league for c in cards):
        return "Карты не из той лиги."
    if spec.club and any(c.club != spec.club for c in cards):
        return f"Все карты должны быть из клуба «{spec.club_ru}»."
    if spec.same_club and len({(c.league, c.club) for c in cards}) != 1:
        return "Все карты должны быть из одного клуба."
    if spec.min_each and any(c.base_ovr < spec.min_each for c in cards):
        return f"Каждая карта должна быть OVR {spec.min_each}+."
    if spec.min_avg and sum(c.base_ovr for c in cards) / len(cards) < spec.min_avg - 1e-9:
        return f"Средний OVR должен быть {spec.min_avg:g}+."
    if spec.positions:
        free = list(cards)
        for slot in spec.positions:
            match = next((c for c in free if _fits(slot, c.position)), None)
            if match is None:
                return f"Нет карты на позицию {slot}."
            free.remove(match)
    return None


def _fill(spec: Spec, pool: list[Card]) -> list[Card] | None:
    """Cheapest cards of the pool for the challenge (sum of OVR as low as possible, greedy)."""
    pool = [c for c in pool if not spec.min_each or c.base_ovr >= spec.min_each]
    slots = list(spec.positions) if spec.positions else [None] * spec.count
    chosen: list[Card] = []
    for slot in slots:
        card = next(
            (c for c in pool if c not in chosen and (slot is None or _fits(slot, c.position))),
            None,
        )
        if card is None:
            return None
        chosen.append(card)
    if spec.min_avg:
        need = spec.min_avg * len(chosen)
        while sum(c.base_ovr for c in chosen) < need - 1e-9:
            best = None  # the smallest raise of any slot
            for i, slot in enumerate(slots):
                cur = chosen[i]
                up = next(
                    (
                        c
                        for c in pool
                        if c not in chosen
                        and c.base_ovr > cur.base_ovr
                        and (slot is None or _fits(slot, c.position))
                    ),
                    None,
                )
                if up is not None and (
                    best is None or up.base_ovr - cur.base_ovr < best[1].base_ovr - best[2]
                ):
                    best = (i, up, cur.base_ovr)
            if best is None:
                return None
            chosen[best[0]] = best[1]
    return chosen if check(spec, chosen) is None else None


def autofill(spec: Spec, cards: list[Card]) -> list[Card] | None:
    pool = [
        c
        for c in cards
        if (not spec.league or c.league == spec.league) and (not spec.club or c.club == spec.club)
    ]
    if not spec.same_club:
        return _fill(spec, pool)
    best = None
    for club in sorted({(c.league, c.club) for c in pool}):
        got = _fill(spec, [c for c in pool if (c.league, c.club) == club])
        if got and (best is None or sum(c.base_ovr for c in got) < sum(c.base_ovr for c in best)):
            best = got
    return best


def selection_hash(cards: list[Card]) -> str:
    raw = ",".join(str(c.id) for c in sorted(cards, key=lambda c: c.id))
    return hashlib.sha256(raw.encode()).hexdigest()[:10]


@dataclass(frozen=True, slots=True)
class Row:
    spec: Spec
    done: bool
    ready: bool  # the player has the cards right now
    resets: datetime | None


async def done_keys(session: AsyncSession, user_id: int) -> set[str]:
    from hockey_bot.db.models import RewardGrant

    return set(
        (
            await session.scalars(
                select(RewardGrant.source_key).where(
                    RewardGrant.user_id == user_id, RewardGrant.source_key.like("sbc:%")
                )
            )
        ).all()
    )


def is_open(spec: Spec, now: datetime) -> bool:
    """The LIVE challenge opens with the LIVE collection (economy.LIVE_START)."""
    from hockey_bot.game import live

    return spec.code != "live" or live.is_open(now)


async def overview(session: AsyncSession, user_id: int, now: datetime) -> list[Row]:
    cards = await usable_cards(session, user_id)
    keys = await done_keys(session, user_id)
    return [
        Row(
            s,
            period_key(s, now) in keys,
            autofill(s, cards) is not None,
            resets_at(s, now),
        )
        for s in SPECS
        if is_open(s, now)
    ]


async def proposal(
    session: AsyncSession, user_id: int, code: str, now: datetime
) -> tuple[Spec, list[Card] | None, bool]:
    """(challenge, cards autofill would hand in or None, already done this period)."""
    spec = BY_CODE.get(code)
    if spec is None or not is_open(spec, now):
        raise NotFound("Такой сборки нет.")
    done = period_key(spec, now) in await done_keys(session, user_id)
    return spec, autofill(spec, await usable_cards(session, user_id)), done


async def complete(
    session: AsyncSession, user: User, code: str, expected: str, now: datetime
) -> tuple[Spec, list[Card], list[str]]:
    """Hand in the proposed cards (must still be the same selection) and pay the reward once."""
    user = await lock_user(session, user.id)
    spec, cards, done = await proposal(session, user.id, code, now)
    if done:
        raise AlreadyDone("Эта сборка уже сделана. Новая откроется по таймеру.")
    if cards is None:
        raise GameError("Не хватает подходящих карт для этой сборки.")
    if selection_hash(cards) != expected:
        raise GameError("Карты изменились, откройте сборку заново.")
    key = period_key(spec, now)
    if not await grant_once(session, user.id, key, {"cards": [c.template_id for c in cards]}):
        raise AlreadyDone("Эта сборка уже сделана.")
    await session.execute(
        delete(UserCard).where(UserCard.user_id == user.id, UserCard.id.in_([c.id for c in cards]))
    )
    texts = []
    for i, (kind, value) in enumerate(spec.rewards):
        got = await loot.grant(session, user, kind, value, f"{key}:{i}")
        if got is not None:
            texts.append(got.text)
    await session.flush()
    return spec, cards, texts
