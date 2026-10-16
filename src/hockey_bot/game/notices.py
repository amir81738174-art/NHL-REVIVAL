"""Outbox of personal messages from background work (tournaments, giveaways, creators).

A notice is written in the same transaction as the change it reports and sent by the runner
afterwards (bot/notifier.send_notices), so a restart between the two loses nothing. The texts
live in the bot layer; a notice carries only its kind and the ids/values to show.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import Notice


async def push(session: AsyncSession, user_id: int, kind: str, **payload: Any) -> None:
    session.add(Notice(user_id=user_id, kind=kind, payload=payload))


async def take_unsent(session: AsyncSession, limit: int = 25) -> list[Notice]:
    """Unsent notices, oldest first, locked so two runners never send one twice."""
    rows = await session.scalars(
        select(Notice)
        .where(Notice.sent_at.is_(None))
        .order_by(Notice.id)
        .limit(limit)
        .with_for_update(skip_locked=True)
    )
    return list(rows.all())


def mark_sent(notice: Notice, now: datetime) -> None:
    notice.sent_at = now
