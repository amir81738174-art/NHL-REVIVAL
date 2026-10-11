"""Cards to choose: granting, buying with coins (idempotent) and picking.

There is no chance anywhere (the payment provider allows none). A «pack» row is the right to take
cards yourself: N picks from a collection, optionally up to a base OVR. The player sees every
card before taking it. Pack rows keep their old shape: `contents` lists the cards taken so far,
the row becomes «opened» when all its picks are used.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import CardTemplate, Pack, Product, Purchase, User, UserCard
from hockey_bot.game import economy
from hockey_bot.game.cards import OwnedCard, add_card
from hockey_bot.game.errors import AlreadyDone, Forbidden, GameError, NotFound
from hockey_bot.game.ledger import change_coins

COLLECTION_TITLES = {
    "first_line": "First Line",
    "totw": "Team of the Week",
    "prediction_pass": "Prediction Pass",
    "first_ice": "Первый лёд",
    "nhl_make": "FACEOFF Make",
    "newsmaker": "Newsmaker",
    "cap_hit": "Cap Hit",
    "haunted_ice": "Haunted Ice",
    "haunted_ice_legend": "Haunted Ice · Легенда",
    "career": "Зал славы",
    "achievements": "Stardust · Ачивки",
    "steampunk": "Steampunk",
    "steampunk_craft": "Steampunk · Крафт",
    "haunted_ice_exclusive": "Haunted Ice · Эксклюзив",
    "steampunk_exclusive": "Steampunk · Эксклюзив",
    "bashkortostan_exclusive": "Земля Салавата · Эксклюзив",
    "bashkortostan": "Земля Салавата",
    "pass_plus": "FACEOFF Pass+",
    "tots": "TOTS Rebirth",
}
PACK_PRODUCTS = {
    "standard": "pack_standard_coins",
    "single": "pack_single_coins",
    "pick72": "pack_pick72_coins",
    "pick74": "pack_pick74_coins",
    "pick75": "pack_pick75_coins",
}
SLOTS = ("LW", "C", "RW", "LD", "RD", "G")
FALLBACK = ("Карта на выбор · до 70", 1, "default", 70)  # a fully collected collection


def spec(pack_type: str) -> tuple[str, int, str, int | None]:
    """(title, picks, collection, max base OVR) of a pack type."""
    if pack_type == "cap_hit":  # rows granted before cards became a choice
        pack_type = "pick:cap_hit"
    if pack_type in economy.PICKS:
        return economy.PICKS[pack_type]
    if pack_type.startswith("pick:"):
        col = pack_type[5:]
        return (f"Карта {COLLECTION_TITLES.get(col, col)} на выбор", 1, col, None)
    return FALLBACK


def pack_name(pack_type: str) -> str:
    return spec(pack_type)[0]


async def grant_pack(
    session: AsyncSession, user_id: int, pack_type: str, source_key: str
) -> int | None:
    """Give an unused choice once per (user, source_key). Returns the pack id or None."""
    stmt = (
        insert(Pack)
        .values(user_id=user_id, pack_type=pack_type, source_key=source_key, status="unopened")
        .on_conflict_do_nothing(constraint="uq_pack_source")
        .returning(Pack.id)
    )
    return await session.scalar(stmt)


async def list_unopened(session: AsyncSession, user_id: int) -> list[Pack]:
    return list(
        (
            await session.scalars(
                select(Pack)
                .where(Pack.user_id == user_id, Pack.status == "unopened")
                .order_by(Pack.id)
            )
        ).all()
    )


# choices bought with money, coins or gears show the whole list (no chance in anything bought);
# free rewards show 3 cards to choose from (a free random offer, like a Brawl Stars drop)
FULL_LIST_SOURCES = ("purchase:", "hw:bundle", "sp:bundle", "sp:card", "plusweek:", "admin:")
OPTIONS = 3


def full_list(pack: Pack) -> bool:
    # FACEOFF Pass+ rewards come with the paid subscription: the whole list too
    return pack.source_key.startswith(FULL_LIST_SOURCES) or ":plus:" in pack.source_key


def left(pack: Pack) -> int:
    return spec(pack.pack_type)[1] - len(pack.contents or [])


def cap_hit_sale_state(now: datetime) -> str:
    """soon | on | over for the paid Cap Hit card."""
    start, end = (datetime.fromisoformat(x) for x in economy.CAP_HIT_PACK_SALE)
    if now < start:
        return "soon"
    return "on" if now < end else "over"


def _fits(slot: str, position: str) -> bool:
    return position == slot or (position == "D" and slot in ("LD", "RD"))


async def get_pack(session: AsyncSession, user_id: int, pack_id: int, lock: bool = False) -> Pack:
    stmt = select(Pack).where(Pack.id == pack_id)
    if lock:
        stmt = stmt.with_for_update()
    pack = await session.scalar(stmt)
    if pack is None:
        raise NotFound("Выбор не найден.")
    if pack.user_id != user_id:
        raise Forbidden("Это не ваш выбор.")
    if pack.status != "unopened":
        raise AlreadyDone("Все карты из этого выбора уже взяты.")
    return pack


async def eligible(
    session: AsyncSession, user_id: int, pack: Pack, slot: str | None = None
) -> list[CardTemplate]:
    """Every card this choice allows, best first. The same list for the same state."""
    _, _, col, max_ovr = spec(pack.pack_type)
    for attempt in (0, 1):
        q = select(CardTemplate).where(
            CardTemplate.collection == col, CardTemplate.enabled.is_(True)
        )
        if max_ovr is not None:
            q = q.where(CardTemplate.base_ovr <= max_ovr)
        if col == "first_line":
            user = await session.get(User, user_id)
            if user is not None and user.side:
                q = q.where(CardTemplate.league == user.side)
        if col in economy.NO_DUPLICATE_COLLECTIONS:  # only cards the player does not have yet
            owned = select(UserCard.template_id).where(UserCard.user_id == user_id)
            q = q.where(CardTemplate.id.not_in(owned))
        pool = list((await session.scalars(q)).all())
        if pool or attempt:
            break
        _, _, col, max_ovr = FALLBACK  # nothing left to choose: a usual card up to 70
    pool = sorted(pool, key=lambda t: (-t.base_ovr, t.last_name, t.id))
    if not full_list(pack):  # free reward: 3 cards, fixed for this pick of this row
        import random

        rng = random.Random(f"{pack.id}:{len(pack.contents or [])}")
        picked = rng.sample(pool, min(OPTIONS, len(pool)))
        return sorted(picked, key=lambda t: (-t.base_ovr, t.last_name, t.id))
    if slot:
        pool = [t for t in pool if _fits(slot, t.position)]
    return pool


async def pick(
    session: AsyncSession, user_id: int, pack_id: int, template_id: str
) -> tuple[OwnedCard, int]:
    """Take one card of a choice. Returns (the card, picks left)."""
    pack = await get_pack(session, user_id, pack_id, lock=True)
    allowed = {t.id for t in await eligible(session, user_id, pack)}
    if template_id not in allowed:
        raise GameError("Эту карту нельзя взять по этому выбору.")
    card = await add_card(session, user_id, template_id, source=f"pack:{pack.id}")
    pack.contents = [*(pack.contents or []), template_id]
    if left(pack) <= 0:
        pack.status = "opened"
        pack.opened_at = datetime.now(UTC)
    await session.flush()
    return card, left(pack)


@dataclass(frozen=True, slots=True)
class OpenedPack:
    pack_id: int
    pack_type: str
    cards: list[OwnedCard]
    guaranteed_id: int | None = None
    extras: tuple[str, ...] = ()


async def buy_pack_with_coins(
    session: AsyncSession, user_id: int, idempotency_key: str, pack_type: str = "standard"
) -> int:
    """Buy a choice for coins. A repeated press with the same key never charges twice."""
    code = PACK_PRODUCTS.get(pack_type)
    product = await session.get(Product, code) if code else None
    if product is None or not product.enabled or product.price_coins is None:
        raise GameError("Магазин сейчас недоступен.")
    from hockey_bot.game import plus

    amount = plus.price(
        product.price_coins, await plus.is_plus(session, user_id, datetime.now(UTC))
    )
    key = f"coins:{user_id}:{idempotency_key}"
    stmt = (
        insert(Purchase)
        .values(
            user_id=user_id,
            product_code=product.code,
            provider="coins",
            amount=amount,
            status="pending",
            idempotency_key=key,
        )
        .on_conflict_do_nothing(constraint="uq_purchase_idempotency")
        .returning(Purchase.id)
    )
    purchase_id = await session.scalar(stmt)
    if purchase_id is None:
        raise AlreadyDone("Покупка уже обработана.")
    await change_coins(session, user_id, -amount, "purchase", f"purchase:{purchase_id}")
    pack_id = await grant_pack(session, user_id, pack_type, f"purchase:{purchase_id}")
    purchase = await session.get(Purchase, purchase_id)
    assert purchase is not None and pack_id is not None
    purchase.status = "paid"
    await session.flush()
    return pack_id
