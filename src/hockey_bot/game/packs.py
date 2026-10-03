"""Packs: granting, buying with coins (idempotent) and opening."""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import CardTemplate, Pack, Product, Purchase
from hockey_bot.game import economy
from hockey_bot.game.cards import OwnedCard, add_card
from hockey_bot.game.errors import AlreadyDone, Forbidden, GameError, NotFound
from hockey_bot.game.ledger import change_coins

PACK_NAMES = {"standard": "Стандартный пак"}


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


@dataclass(frozen=True, slots=True)
class OpenedPack:
    pack_id: int
    pack_type: str
    cards: list[OwnedCard]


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
    for _ in range(economy.STANDARD_PACK_SIZE):
        tpl = _pick_template(rng, templates)
        cards.append(await add_card(session, user_id, tpl.id, source=f"pack:{pack.id}"))
    pack.status = "opened"
    pack.opened_at = datetime.now(UTC)
    pack.contents = [c.template_id for c in cards]
    await session.flush()
    return OpenedPack(pack.id, pack.pack_type, cards)


async def buy_pack_with_coins(session: AsyncSession, user_id: int, idempotency_key: str) -> int:
    """Buy a standard pack. A repeated press with the same key never charges twice."""
    product = await session.get(Product, "pack_standard_coins")
    if product is None or not product.enabled or product.price_coins is None:
        raise GameError("Магазин паков сейчас недоступен.")
    key = f"coins:{user_id}:{idempotency_key}"
    stmt = (
        insert(Purchase)
        .values(
            user_id=user_id,
            product_code=product.code,
            provider="coins",
            amount=product.price_coins,
            status="pending",
            idempotency_key=key,
        )
        .on_conflict_do_nothing(constraint="uq_purchase_idempotency")
        .returning(Purchase.id)
    )
    purchase_id = await session.scalar(stmt)
    if purchase_id is None:
        raise AlreadyDone("Покупка уже обработана.")
    await change_coins(
        session, user_id, -product.price_coins, "purchase", f"purchase:{purchase_id}"
    )
    pack_id = await grant_pack(session, user_id, "standard", f"purchase:{purchase_id}")
    purchase = await session.get(Purchase, purchase_id)
    assert purchase is not None and pack_id is not None
    purchase.status = "paid"
    await session.flush()
    return pack_id
