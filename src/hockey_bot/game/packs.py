"""Packs: granting, buying with coins (idempotent) and opening."""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import CardTemplate, Pack, Product, Purchase
from hockey_bot.game import economy
from hockey_bot.game.cards import OwnedCard, add_card, get_lineup
from hockey_bot.game.errors import AlreadyDone, Forbidden, GameError, NotFound
from hockey_bot.game.ledger import change_coins

PACK_NAMES = {
    "standard": "Стандартный пак",
    "single": "Одна карточка",
    "cap_hit": "Пак Cap Hit",
    "steampunk": "Стимпанк-пак",
    "haunted": "Туманный пак",
}
PACK_PRODUCTS = {"standard": "pack_standard_coins", "single": "pack_single_coins"}
SLOTS = ("LW", "C", "RW", "LD", "RD", "G")


def _fits(slot: str, position: str) -> bool:
    return position == slot or (position == "D" and slot in ("LD", "RD"))


async def grant_pack(
    session: AsyncSession, user_id: int, pack_type: str, source_key: str
) -> int | None:
    """Give an unopened pack once per (user, source_key). Returns the pack id or None."""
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


def _pick_template(rng: random.Random, templates: list[CardTemplate]) -> CardTemplate:
    tiers = [
        ([t for t in templates if lo <= t.base_ovr <= hi], weight)
        for lo, hi, weight in economy.STANDARD_PACK_ODDS
    ]
    tiers = [(pool, w) for pool, w in tiers if pool]
    total = sum(w for _, w in tiers)
    roll = rng.random() * total
    for pool, weight in tiers:
        if roll < weight:
            return rng.choice(pool)
        roll -= weight
    return rng.choice(tiers[-1][0])


def cap_hit_sale_state(now: datetime) -> str:
    """soon | on | over for the paid Cap Hit pack."""
    start, end = (datetime.fromisoformat(x) for x in economy.CAP_HIT_PACK_SALE)
    if now < start:
        return "soon"
    return "on" if now < end else "over"


async def _cap_hit_templates(
    session: AsyncSession, rng: random.Random, size: int, pack_templates: list[CardTemplate]
) -> list[CardTemplate]:
    """First card is always Cap Hit, the rest roll CAP_HIT_PACK_ODDS (default = pack odds)."""
    pools: dict[str, list[CardTemplate]] = {}
    for col in ("cap_hit", "totw"):
        pools[col] = list(
            (
                await session.scalars(
                    select(CardTemplate)
                    .where(CardTemplate.collection == col, CardTemplate.enabled.is_(True))
                    .order_by(CardTemplate.id)
                )
            ).all()
        )
    if not pools["cap_hit"]:
        raise GameError("Карточки Cap Hit сейчас недоступны.")
    picked = [rng.choice(pools["cap_hit"])]
    total = sum(w for _, w in economy.CAP_HIT_PACK_ODDS)
    for _ in range(size - 1):
        roll = rng.random() * total
        col = economy.CAP_HIT_PACK_ODDS[-1][0]
        for name, weight in economy.CAP_HIT_PACK_ODDS:
            if roll < weight:
                col = name
                break
            roll -= weight
        pool = pools.get(col)
        picked.append(rng.choice(pool) if pool else _pick_template(rng, pack_templates))
    return picked


@dataclass(frozen=True, slots=True)
class OpenedPack:
    pack_id: int
    pack_type: str
    cards: list[OwnedCard]
    guaranteed_id: int | None = None
    extras: tuple[str, ...] = ()  # Steampunk pack: what slot 1 gave (blueprint, equipment)


async def cards_opened_before(session: AsyncSession, user_id: int) -> int:
    """Cards already received from packs; the pity counter survives quick sells."""
    total = await session.scalar(
        select(func.coalesce(func.sum(func.jsonb_array_length(Pack.contents)), 0)).where(
            Pack.user_id == user_id, Pack.status == "opened", Pack.contents.is_not(None)
        )
    )
    return int(total or 0)


async def _guaranteed_template(
    session: AsyncSession, user_id: int, templates: list[CardTemplate], rng: random.Random
) -> CardTemplate | None:
    """A GUARANTEE_MIN_OVR+ card for the weakest (or empty) slot of the user's line."""
    lineup = await get_lineup(session, user_id)
    for slot in sorted(SLOTS, key=lambda s: (lineup[s].ovr if s in lineup else 0, SLOTS.index(s))):
        pool = [
            t
            for t in templates
            if _fits(slot, t.position) and t.base_ovr >= economy.GUARANTEE_MIN_OVR
        ]
        if pool:
            return rng.choice(pool)
    return None


async def open_pack(
    session: AsyncSession, user_id: int, pack_id: int, rng: random.Random | None = None
) -> OpenedPack:
    pack = await session.scalar(select(Pack).where(Pack.id == pack_id).with_for_update())
    if pack is None:
        raise NotFound("Пак не найден.")
    if pack.user_id != user_id:
        raise Forbidden("Это не ваш пак.")
    if pack.status != "unopened":
        raise AlreadyDone("Этот пак уже открыт.")
    rng = rng or random.SystemRandom()
    templates = list(
        (
            await session.scalars(
                select(CardTemplate)
                .where(CardTemplate.in_packs.is_(True), CardTemplate.enabled.is_(True))
                .order_by(CardTemplate.id)
            )
        ).all()
    )
    if not templates:
        raise GameError("Каталог карточек пуст.")
    cards = []
    guaranteed_id = None
    if pack.pack_type == "cap_hit":
        size = economy.PACK_SIZES["cap_hit"]
        for tpl in await _cap_hit_templates(session, rng, size, templates):
            cards.append(await add_card(session, user_id, tpl.id, source=f"pack:{pack.id}"))
        guaranteed_id = cards[0].id
        pack.status = "opened"
        pack.opened_at = datetime.now(UTC)
        pack.contents = [c.template_id for c in cards]
        await session.flush()
        return OpenedPack(pack.id, pack.pack_type, cards, guaranteed_id)
    if pack.pack_type == "haunted":
        from hockey_bot.game import halloween

        now = datetime.now(UTC)
        if now < halloween.START:
            raise GameError("Туманный пак открывается с начала Хэллоуина, 18.10.")
        extras = await halloween.open_fog_pack(session, user_id, pack.id, now)
        for _ in range(economy.PACK_SIZES["haunted"]):
            tpl = await halloween.pick_card(session, rng, templates, _pick_template)
            cards.append(await add_card(session, user_id, tpl.id, source=f"pack:{pack.id}"))
        pack.status = "opened"
        pack.opened_at = now
        pack.contents = [c.template_id for c in cards]
        await session.flush()
        return OpenedPack(pack.id, pack.pack_type, cards, None, extras)
    if pack.pack_type == "steampunk":
        from hockey_bot.game import steampunk

        now = datetime.now(UTC)
        if now < steampunk.start():
            raise GameError("Стимпанк-пак открывается с начала ивента, 16.11.")
        extra = await steampunk.open_slot(session, user_id, rng, now)
        tpl = await steampunk.pick_card(session, rng, templates, _pick_template)
        cards.append(await add_card(session, user_id, tpl.id, source=f"pack:{pack.id}"))
        pack.status = "opened"
        pack.opened_at = now
        pack.contents = [c.template_id for c in cards]
        await session.flush()
        return OpenedPack(pack.id, pack.pack_type, cards, None, (extra,))
    before = await cards_opened_before(session, user_id)
    totw_pool = list(
        (
            await session.scalars(
                select(CardTemplate)
                .where(CardTemplate.collection == "totw", CardTemplate.enabled.is_(True))
                .order_by(CardTemplate.id)
            )
        ).all()
    )
    for i in range(economy.PACK_SIZES.get(pack.pack_type, economy.STANDARD_PACK_SIZE)):
        tpl = None
        if (before + i + 1) % economy.GUARANTEE_EVERY_CARDS == 0:
            tpl = await _guaranteed_template(session, user_id, templates, rng)
        if tpl is None and totw_pool and rng.random() < economy.TOTW_PACK_CHANCE:
            pick = rng.choice(totw_pool)
        else:
            pick = tpl or _pick_template(rng, templates)
        card = await add_card(session, user_id, pick.id, source=f"pack:{pack.id}")
        if tpl is not None:
            guaranteed_id = card.id
        cards.append(card)
    pack.status = "opened"
    pack.opened_at = datetime.now(UTC)
    pack.contents = [c.template_id for c in cards]
    await session.flush()
    return OpenedPack(pack.id, pack.pack_type, cards, guaranteed_id)


async def buy_pack_with_coins(
    session: AsyncSession, user_id: int, idempotency_key: str, pack_type: str = "standard"
) -> int:
    """Buy a pack for coins. A repeated press with the same key never charges twice."""
    code = PACK_PRODUCTS.get(pack_type)
    product = await session.get(Product, code) if code else None
    if product is None or not product.enabled or product.price_coins is None:
        raise GameError("Магазин паков сейчас недоступен.")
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
