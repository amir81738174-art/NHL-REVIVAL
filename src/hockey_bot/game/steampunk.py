"""Event «Steampunk» 16.11–30.11: gears, blueprints, equipment and craft.

Gears come from the first 25 rewarded matches of a Moscow day (win 5, loss 2, +«Шестерня удачи»).
They buy the Steampunk pack (slot 1: blueprint or a piece of equipment, slot 2: a card that is
Steampunk only with a chance) and upgrade equipment. Blueprints come only from the pack and a
mythic daily trophy. Three cards are crafted from blueprints + gears, once each, untradable.

Equipment is worn on cards of the line (2 pieces, one per card) and works for the whole line.
When the event ends gears, blueprints and equipment burn: nothing of them is read any more.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from uuid import uuid4

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import (
    CardTemplate,
    LineupSlot,
    RewardGrant,
    SteamGear,
    SteamWallet,
    User,
    UserCard,
)
from hockey_bot.game import economy, loot
from hockey_bot.game.errors import GameError, NotFound
from hockey_bot.game.ledger import grant_once
from hockey_bot.game.packs import grant_pack

MSK = timedelta(hours=economy.DAILY_RESET_UTC_OFFSET_HOURS)
COLLECTION = "steampunk"
GEAR_ORDER = tuple(economy.SP_GEAR)


def start() -> datetime:
    return datetime.fromisoformat(economy.SP_START)


def end() -> datetime:
    return datetime.fromisoformat(economy.SP_END)


def is_active(now: datetime | None = None) -> bool:
    return start() <= (now or datetime.now(UTC)) < end()


def bundle_state(now: datetime | None = None) -> str:
    """soon | on | over for the «Ранний доступ» bundle."""
    now = now or datetime.now(UTC)
    a, b = (datetime.fromisoformat(x) for x in economy.SP_BUNDLE_SALE)
    return "soon" if now < a else ("on" if now < b else "over")


def is_visible(now: datetime | None = None) -> bool:
    """The menu shows the event from the bundle sale until the end."""
    return bundle_state(now) == "on"


def msk_day(now: datetime) -> date:
    return (now + MSK).date()


def gear_name(code: str) -> str:
    return economy.SP_GEAR[code][0]


def gear_effect(code: str, tier: int) -> str:
    _, text, values = economy.SP_GEAR[code]
    value = values[tier - 1]
    return text.format(int(value) if value == int(value) else value)


def gear_title(code: str, tier: int) -> str:
    return f"{gear_name(code)} · {economy.SP_TIER_NAMES[tier]}"


# --- wallet ---------------------------------------------------------------------------------
async def wallet(session: AsyncSession, user_id: int, lock: bool = False) -> SteamWallet:
    await session.execute(
        insert(SteamWallet)
        .values(user_id=user_id)
        .on_conflict_do_nothing(index_elements=["user_id"])
    )
    stmt = select(SteamWallet).where(SteamWallet.user_id == user_id)
    if lock:
        stmt = stmt.with_for_update()
    return (await session.scalars(stmt.execution_options(populate_existing=True))).one()


async def _spend(session: AsyncSession, user_id: int, gears: int = 0, blueprints: int = 0) -> None:
    w = await wallet(session, user_id, lock=True)
    if w.gears < gears:
        raise GameError(f"Не хватает шестерёнок: нужно {gears}, у вас {w.gears}.")
    if w.blueprints < blueprints:
        raise GameError(f"Не хватает чертежей: нужно {blueprints}, у вас {w.blueprints}.")
    w.gears -= gears
    w.blueprints -= blueprints


async def _add(session: AsyncSession, user_id: int, gears: int = 0, blueprints: int = 0) -> None:
    await wallet(session, user_id)
    await session.execute(
        update(SteamWallet)
        .where(SteamWallet.user_id == user_id)
        .values(gears=SteamWallet.gears + gears, blueprints=SteamWallet.blueprints + blueprints)
    )


# --- earning --------------------------------------------------------------------------------
async def on_match(
    session: AsyncSession, user: User, match_id: int, won: bool, now: datetime
) -> dict | None:
    """Gears for one rewarded match (first 25 of a Moscow day). None outside the event."""
    if not is_active(now) or user.is_bot:
        return None
    if not await grant_once(session, user.id, f"sp:m:{match_id}"):
        return None
    w = await wallet(session, user.id, lock=True)
    today = msk_day(now)
    if w.day != today:
        w.day, w.day_matches = today, 0
    if w.day_matches >= economy.SP_GEAR_MATCHES_PER_DAY:
        return {"gears": 0, "left": 0}
    w.day_matches += 1
    gears = economy.SP_GEARS_WIN if won else economy.SP_GEARS_LOSS
    luck = (await worn_codes(session, user.id)).get("lucky_gear")
    if luck:
        gears = round(gears * (1 + economy.SP_GEAR["lucky_gear"][2][luck - 1] / 100))
    w.gears += gears
    return {"gears": gears, "left": economy.SP_GEAR_MATCHES_PER_DAY - w.day_matches}


async def on_mythic_trophy(
    session: AsyncSession, user: User, key: str, now: datetime
) -> str | None:
    if not is_active(now) or not await grant_once(session, user.id, f"sp:bp:{key}"):
        return None
    await _add(session, user.id, blueprints=economy.SP_MYTHIC_BLUEPRINTS)
    return f"+{economy.SP_MYTHIC_BLUEPRINTS} чертёж (Стимпанк)"


# --- pack -----------------------------------------------------------------------------------
async def buy_pack(session: AsyncSession, user: User, now: datetime) -> int:
    if not is_active(now):
        raise GameError("Стимпанк-пак продаётся только во время ивента.")
    await _spend(session, user.id, gears=economy.SP_PACK_PRICE)
    pack_id = await grant_pack(session, user.id, "steampunk", f"sp:buy:{uuid4().hex}")
    assert pack_id is not None
    return pack_id


def _roll(rng: random.Random, table) -> object:
    roll = rng.random() * sum(w for _, w in table)
    for value, weight in table:
        if roll < weight:
            return value
        roll -= weight
    return table[-1][0]


async def drop_gear(session: AsyncSession, user_id: int, code: str, tier: int) -> str:
    """A new piece, a better tier of an owned one, or gears for a duplicate."""
    item = await session.scalar(
        select(SteamGear)
        .where(SteamGear.user_id == user_id, SteamGear.code == code)
        .with_for_update()
    )
    if item is None:
        session.add(SteamGear(user_id=user_id, code=code, tier=tier))
        await session.flush()
        return f"Снаряжение: {gear_title(code, tier)}"
    if tier > item.tier:
        item.tier = tier
        return f"Снаряжение: {gear_title(code, tier)} (улучшение)"
    await _add(session, user_id, gears=economy.SP_DUPLICATE_GEARS)
    return f"Повтор: {gear_name(code)} → {economy.SP_DUPLICATE_GEARS} шестерёнок"


async def open_slot(session: AsyncSession, user_id: int, rng: random.Random, now: datetime) -> str:
    """Slot 1 of the Steampunk pack."""
    if not is_active(now):
        return "Чертежи и снаряжение сгорели вместе с ивентом"
    if rng.random() < economy.SP_PACK_BLUEPRINT_CHANCE:
        await _add(session, user_id, blueprints=1)
        return "Чертёж"
    code = rng.choice(GEAR_ORDER)
    tier = int(_roll(rng, economy.SP_GEAR_TIER_ODDS))  # type: ignore[arg-type]
    return await drop_gear(session, user_id, code, tier)


async def pick_card(
    session: AsyncSession, rng: random.Random, pack_templates: list[CardTemplate], pick_default
) -> CardTemplate:
    """Slot 2: a Steampunk card only with a chance, otherwise TOTW or a usual card."""
    col = str(_roll(rng, economy.SP_PACK_CARD_ODDS))
    if col != "default":
        pool = list(
            (
                await session.scalars(
                    select(CardTemplate)
                    .where(CardTemplate.collection == col, CardTemplate.enabled.is_(True))
                    .order_by(CardTemplate.id)
                )
            ).all()
        )
        if pool:
            return rng.choice(pool)
    return pick_default(rng, pack_templates)


# --- equipment ------------------------------------------------------------------------------
async def items(session: AsyncSession, user_id: int) -> list[SteamGear]:
    rows = (await session.scalars(select(SteamGear).where(SteamGear.user_id == user_id))).all()
    return sorted(rows, key=lambda g: GEAR_ORDER.index(g.code) if g.code in GEAR_ORDER else 99)


async def worn(session: AsyncSession, user_id: int) -> dict[int, str]:
    """user_card_id -> "code:tier" for pieces worn on the player's own cards."""
    rows = (
        await session.execute(
            select(SteamGear.user_card_id, SteamGear.code, SteamGear.tier)
            .join(UserCard, UserCard.id == SteamGear.user_card_id)
            .where(SteamGear.user_id == user_id, UserCard.user_id == user_id)
        )
    ).all()
    return {cid: f"{code}:{tier}" for cid, code, tier in rows}


async def worn_codes(session: AsyncSession, user_id: int) -> dict[str, int]:
    """Pieces that work now: worn on a card that plays in the line."""
    rows = (
        await session.execute(
            select(SteamGear.code, SteamGear.tier)
            .join(LineupSlot, LineupSlot.user_card_id == SteamGear.user_card_id)
            .where(SteamGear.user_id == user_id, LineupSlot.user_id == user_id)
        )
    ).all()
    return {code: tier for code, tier in rows}


async def _item(session: AsyncSession, user_id: int, code: str) -> SteamGear:
    item = await session.scalar(
        select(SteamGear)
        .where(SteamGear.user_id == user_id, SteamGear.code == code)
        .with_for_update()
    )
    if item is None:
        raise NotFound("У вас нет этого снаряжения.")
    return item


async def equip(session: AsyncSession, user_id: int, code: str, user_card_id: int) -> None:
    """Wear a piece on a card of the line. A card wears one piece; 2 pieces at most."""
    if not is_active():
        raise GameError("Ивент закончился, снаряжение сгорело.")
    in_line = await session.scalar(
        select(LineupSlot.slot).where(
            LineupSlot.user_id == user_id, LineupSlot.user_card_id == user_card_id
        )
    )
    if in_line is None:
        raise GameError("Снаряжение надевают только на карточку из состава.")
    item = await _item(session, user_id, code)
    others = [g for g in await items(session, user_id) if g.id != item.id and g.user_card_id]
    for g in others:
        if g.user_card_id == user_card_id:
            g.user_card_id = None  # the card puts the old piece off
    line = set(
        (
            await session.scalars(
                select(LineupSlot.user_card_id).where(LineupSlot.user_id == user_id)
            )
        ).all()
    )
    worn_now = [g for g in others if g.user_card_id in line]
    if len(worn_now) >= economy.SP_GEAR_SLOTS:
        raise GameError(f"В составе уже {economy.SP_GEAR_SLOTS} снаряжения. Сначала снимите одно.")
    item.user_card_id = user_card_id
    await session.flush()


async def unequip(session: AsyncSession, user_id: int, code: str) -> None:
    item = await _item(session, user_id, code)
    item.user_card_id = None
    await session.flush()


async def upgrade(session: AsyncSession, user_id: int, code: str) -> int:
    if not is_active():
        raise GameError("Ивент закончился, снаряжение сгорело.")
    item = await _item(session, user_id, code)
    cost = economy.SP_UPGRADE_COST.get(item.tier)
    if cost is None:
        raise GameError("Это снаряжение уже золотое.")
    await _spend(session, user_id, gears=cost)
    item.tier += 1
    return item.tier


# --- craft ----------------------------------------------------------------------------------
async def crafted(session: AsyncSession, user_id: int) -> set[str]:
    keys = (
        await session.scalars(
            select(RewardGrant.source_key).where(
                RewardGrant.user_id == user_id, RewardGrant.source_key.like("sp:craft:%")
            )
        )
    ).all()
    return {k[len("sp:craft:") :] for k in keys}


async def craft(session: AsyncSession, user: User, index: int) -> str:
    if not is_active():
        raise GameError("Крафт работает только во время ивента.")
    if not 0 <= index < len(economy.SP_CRAFT):
        raise NotFound("Нет такой карты.")
    template, blueprints, gears, _ = economy.SP_CRAFT[index]
    if template in await crafted(session, user.id):
        raise GameError("Эту карту вы уже собрали.")
    await _spend(session, user.id, gears=gears, blueprints=blueprints)
    if not await grant_once(session, user.id, f"sp:craft:{template}"):
        raise GameError("Эту карту вы уже собрали.")
    got = await loot.grant(session, user, "template", (template, 0), f"sp:craft:{template}")
    return got.text if got else template


# --- «Ранний доступ» ------------------------------------------------------------------------
async def grant_bundle(
    session: AsyncSession, user: User, key: str, rng: random.Random | None = None
) -> list[str]:
    """3 different Steampunk pack cards + 2 Steampunk packs. Paid once per key."""
    if not await grant_once(session, user.id, f"sp:bundle:{key}"):
        return []
    rng = rng or random.SystemRandom()
    pool = list(
        (
            await session.scalars(
                select(CardTemplate.id)
                .where(CardTemplate.collection == COLLECTION, CardTemplate.enabled.is_(True))
                .order_by(CardTemplate.id)
            )
        ).all()
    )
    out = []
    for i, tid in enumerate(rng.sample(pool, min(economy.SP_BUNDLE_CARDS, len(pool)))):
        got = await loot.grant(session, user, "template", (tid, 0), f"sp:bundle:{key}:c{i}")
        if got:
            out.append(got.text)
    for i in range(economy.SP_BUNDLE_PACKS):
        await grant_pack(session, user.id, "steampunk", f"sp:bundle:{key}:p{i}")
    out.append(f"{economy.SP_BUNDLE_PACKS} стимпанк-пака — откройте в «Паки» с 16.11")
    return out


# --- screen ---------------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class View:
    active: bool
    gears: int
    blueprints: int
    today: int  # rewarded matches with gears today
    items: list[tuple[str, int, str | None]]  # code, tier, name of the card wearing it
    crafted: set[str]


async def view(session: AsyncSession, user_id: int, now: datetime) -> View:
    w = await wallet(session, user_id)
    names = {}
    pieces = await items(session, user_id)
    ids = [g.user_card_id for g in pieces if g.user_card_id]
    if ids:
        rows = (
            await session.execute(
                select(UserCard.id, CardTemplate.last_name)
                .join(CardTemplate, CardTemplate.id == UserCard.template_id)
                .where(UserCard.id.in_(ids), UserCard.user_id == user_id)
            )
        ).all()
        names = {cid: last.title() for cid, last in rows}
    return View(
        active=is_active(now),
        gears=w.gears,
        blueprints=w.blueprints,
        today=w.day_matches if w.day == msk_day(now) else 0,
        items=[(g.code, g.tier, names.get(g.user_card_id)) for g in pieces],
        crafted=await crafted(session, user_id),
    )
