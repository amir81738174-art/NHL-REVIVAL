"""FACEOFF+ subscription. Payments are not connected yet: the shop shows «Доступно позже»,
admins can grant FACEOFF+ for tests (/give_plus). Perks are read through `is_plus`.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import Subscription, User
from hockey_bot.game import economy
from hockey_bot.game.ledger import change_coins

PLAN = "nhl_plus"


async def active_until(session: AsyncSession, user_id: int, now: datetime) -> datetime | None:
    return await session.scalar(
        select(Subscription.expires_at)
        .where(
            Subscription.user_id == user_id,
            Subscription.plan == PLAN,
            Subscription.starts_at <= now,
            Subscription.expires_at > now,
        )
        .order_by(Subscription.expires_at.desc())
        .limit(1)
    )


async def is_plus(session: AsyncSession, user_id: int, now: datetime) -> bool:
    return await active_until(session, user_id, now) is not None


async def grant(
    session: AsyncSession, user: User, days: int, now: datetime, source_key: str
) -> datetime:
    """Start or extend FACEOFF+; coins for the period (pro rata); Pass+ levels become claimable."""
    current = await active_until(session, user.id, now)
    start = current or now
    sub = Subscription(
        user_id=user.id, plan=PLAN, starts_at=start, expires_at=start + timedelta(days=days)
    )
    session.add(sub)
    await session.flush()
    # monthly coins for the days granted: 7 days give 7/30 of them, not a whole month
    amount = economy.PLUS_MONTHLY_COINS * min(days, economy.PLUS_DAYS) // economy.PLUS_DAYS
    await change_coins(session, user.id, amount, "nhl_plus", source_key)
    return sub.expires_at


def coins(amount: int, plus: bool) -> int:
    return round(amount * economy.PLUS_COINS_MULTIPLIER) if plus else amount


def price(amount: int, plus: bool) -> int:
    return round(amount * (1 - economy.PLUS_SHOP_DISCOUNT)) if plus else amount
