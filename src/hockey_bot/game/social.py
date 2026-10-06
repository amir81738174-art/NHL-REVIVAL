"""FACEOFF Make cards for joining our Telegram channel and chat (once per player)."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import User
from hockey_bot.game import economy
from hockey_bot.game.cards import OwnedCard, add_card
from hockey_bot.game.ledger import grant_once

MEMBER_STATUSES = {"member", "administrator", "creator", "owner"}


def active() -> dict[str, tuple[str, str, str]]:
    return {k: v for k, v in economy.SOCIAL_CARDS.items() if v[1]}


def link(chat: str) -> str:
    return f"https://t.me/{chat.lstrip('@')}" if chat.startswith("@") else chat


async def claimed(session: AsyncSession, user_id: int) -> set[str]:
    from sqlalchemy import select

    from hockey_bot.db.models import RewardGrant

    keys = (
        await session.scalars(
            select(RewardGrant.source_key).where(
                RewardGrant.user_id == user_id, RewardGrant.source_key.like("social:%")
            )
        )
    ).all()
    return {k.split(":", 1)[1] for k in keys}


async def claim(session: AsyncSession, user: User, kind: str) -> OwnedCard | None:
    """Give the card once; membership must be checked by the caller (Telegram API)."""
    card_id = economy.SOCIAL_CARDS[kind][2]
    if not await grant_once(session, user.id, f"social:{kind}"):
        return None
    return await add_card(session, user.id, card_id, source=f"social:{kind}")


PING_KEY = "social_ping"


async def due(session: AsyncSession, now, limit: int = 1000) -> list[tuple[int, int]]:
    """Players to remind: not both cards yet, last reminder SOCIAL_PING_DAYS ago or never."""
    from datetime import timedelta

    from sqlalchemy import and_, func, select

    from hockey_bot.db.models import RewardGrant

    kinds = len(active())
    if not kinds:
        return []
    got = (
        select(RewardGrant.user_id)
        .where(RewardGrant.source_key.like("social:%"))
        .group_by(RewardGrant.user_id)
        .having(func.count() >= kinds)
    )
    ping = RewardGrant.__table__.alias("ping")
    rows = await session.execute(
        select(User.id, User.tg_id)
        .outerjoin(ping, and_(ping.c.user_id == User.id, ping.c.source_key == PING_KEY))
        .where(
            User.is_bot.is_(False),
            User.is_banned.is_(False),
            User.id.not_in(got),
            (ping.c.id.is_(None))
            | (ping.c.created_at < now - timedelta(days=economy.SOCIAL_PING_DAYS)),
        )
        .order_by(User.id)
        .limit(limit)
    )
    return [(a, b) for a, b in rows.all()]


async def mark_pinged(session: AsyncSession, user_id: int, now) -> None:
    """One row per player; created_at holds the time of the last reminder."""
    from sqlalchemy import update

    from hockey_bot.db.models import RewardGrant

    if not await grant_once(session, user_id, PING_KEY):
        await session.execute(
            update(RewardGrant)
            .where(RewardGrant.user_id == user_id, RewardGrant.source_key == PING_KEY)
            .values(created_at=now)
        )
