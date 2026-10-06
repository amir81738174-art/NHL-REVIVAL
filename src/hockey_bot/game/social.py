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
