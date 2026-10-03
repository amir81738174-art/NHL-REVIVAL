"""Coins and one-time grants. All functions must run inside a transaction."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import CoinLedger, RewardGrant, User
from hockey_bot.game.errors import NotEnoughCoins, NotFound


async def lock_user(session: AsyncSession, user_id: int) -> User:
    user = await session.scalar(select(User).where(User.id == user_id).with_for_update())
    if user is None:
        raise NotFound("Игрок не найден.")
    return user


async def change_coins(
    session: AsyncSession,
    user_id: int,
    delta: int,
    reason: str,
    source_key: str | None,
) -> bool:
    """Apply a balance change once per (user, source_key). Returns False if already applied.

    The user row is locked, so concurrent changes are serialized; the unique
    (user_id, source_key) constraint protects against double rewards and double charges.
    """
    user = await lock_user(session, user_id)
    new_balance = user.coins + delta
    if new_balance < 0:
        raise NotEnoughCoins(f"Не хватает монет: нужно {-delta}, у вас {user.coins}.")
    stmt = (
        insert(CoinLedger)
        .values(
            user_id=user_id,
            delta=delta,
            balance_after=new_balance,
            reason=reason,
            source_key=source_key,
        )
        .on_conflict_do_nothing(constraint="uq_coin_ledger_source")
        .returning(CoinLedger.id)
    )
    inserted = await session.scalar(stmt)
    if inserted is None:
        return False
    await session.execute(update(User).where(User.id == user_id).values(coins=new_balance))
    user.coins = new_balance
    return True


async def grant_once(
    session: AsyncSession, user_id: int, source_key: str, payload: dict[str, Any] | None = None
) -> bool:
    """Record a one-time grant. Returns False if it was granted before."""
    stmt = (
        insert(RewardGrant)
        .values(user_id=user_id, source_key=source_key, payload=payload or {})
        .on_conflict_do_nothing(constraint="uq_reward_grant")
        .returning(RewardGrant.id)
    )
    return (await session.scalar(stmt)) is not None
