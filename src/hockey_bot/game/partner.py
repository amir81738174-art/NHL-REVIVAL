"""Partner event FACEOFF x ICE Cards: N games here + N games in the partner bot -> a card.

Players are matched across bots by Telegram ID. Only finished ranked matches inside the event
window count here. The partner's count is fetched over HTTP (bot/partner_client.py) and cached
in partner_progress, so the screen works even when the partner API is down.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import AppSetting, Match, PartnerProgress, User
from hockey_bot.game import economy
from hockey_bot.game.cards import OwnedCard, add_card
from hockey_bot.game.ledger import grant_once

CODE = economy.PARTNER_EVENT_CODE
NEED = economy.PARTNER_EVENT_MATCHES
START = datetime.fromisoformat(economy.PARTNER_EVENT_START)
END = datetime.fromisoformat(economy.PARTNER_EVENT_END)


async def is_enabled(session: AsyncSession) -> bool:
    import os

    if os.getenv("PARTNER_EVENT_ENABLED", "").strip() in ("1", "true", "yes"):
        return True  # switched on from Railway variables
    row = await session.scalar(select(AppSetting).where(AppSetting.key == "partner_event"))
    return bool(row and row.value.get("enabled"))


async def set_enabled(session: AsyncSession, enabled: bool) -> None:
    stmt = insert(AppSetting).values(key="partner_event", value={"enabled": enabled})
    stmt = stmt.on_conflict_do_update(
        index_elements=[AppSetting.key], set_={"value": stmt.excluded.value}
    )
    await session.execute(stmt)


async def is_active(session: AsyncSession, now: datetime) -> bool:
    """Switched on by an admin and inside the event dates."""
    return START <= now < END and await is_enabled(session)


async def own_matches(session: AsyncSession, user_id: int) -> int:
    value = await session.scalar(
        select(func.count())
        .select_from(Match)
        .where(
            Match.status == "finished",
            Match.mode == "ranked",
            Match.finished_at >= START,
            Match.finished_at < END,
            or_(Match.home_user_id == user_id, Match.away_user_id == user_id),
        )
    )
    return int(value or 0)


async def matches_by_tg(session: AsyncSession, tg_id: int) -> int:
    """For the partner API: games of a Telegram user here (0 if he never started the bot)."""
    user_id = await session.scalar(
        select(User.id).where(User.tg_id == tg_id, User.is_bot.is_(False))
    )
    return await own_matches(session, user_id) if user_id else 0


async def _row(session: AsyncSession, user_id: int) -> PartnerProgress:
    await session.execute(
        insert(PartnerProgress).values(event=CODE, user_id=user_id).on_conflict_do_nothing()
    )
    return await session.scalar(
        select(PartnerProgress)
        .where(PartnerProgress.event == CODE, PartnerProgress.user_id == user_id)
        .with_for_update()
    )


async def save_partner_count(
    session: AsyncSession, user_id: int, matches: int, now: datetime
) -> None:
    row = await _row(session, user_id)
    row.partner_matches = max(row.partner_matches, int(matches))  # never goes back
    row.checked_at = now


async def partner_count(session: AsyncSession, user_id: int) -> int:
    value = await session.scalar(
        select(PartnerProgress.partner_matches).where(
            PartnerProgress.event == CODE, PartnerProgress.user_id == user_id
        )
    )
    return int(value or 0)


async def try_reward(session: AsyncSession, user_id: int, now: datetime) -> OwnedCard | None:
    """Give the event card once when both sides are done. Returns the card if given now."""
    if await own_matches(session, user_id) < NEED or await partner_count(session, user_id) < NEED:
        return None
    if not await grant_once(session, user_id, f"partner:{CODE}"):
        return None
    row = await _row(session, user_id)
    row.rewarded_at = now
    return await add_card(session, user_id, economy.PARTNER_EVENT_CARD, source=f"partner:{CODE}")


async def mark_done_sent(session: AsyncSession, user_id: int) -> bool:
    """True the first time: the partner should be told that the player finished here."""
    row = await _row(session, user_id)
    if row.done_sent:
        return False
    row.done_sent = True
    return True


async def candidates(session: AsyncSession, limit: int = 50) -> list[tuple[int, int]]:
    """(user_id, tg_id) of players with N games here and no reward yet."""
    played = (
        select(User.id.label("uid"), User.tg_id.label("tg"), func.count(Match.id).label("n"))
        .join(Match, or_(Match.home_user_id == User.id, Match.away_user_id == User.id))
        .where(
            User.is_bot.is_(False),
            Match.status == "finished",
            Match.mode == "ranked",
            Match.finished_at >= START,
            Match.finished_at < END,
        )
        .group_by(User.id, User.tg_id)
        .having(func.count(Match.id) >= NEED)
        .subquery()
    )
    rewarded = select(PartnerProgress.user_id).where(
        PartnerProgress.event == CODE, PartnerProgress.rewarded_at.is_not(None)
    )
    rows = (
        await session.execute(
            select(played.c.uid, played.c.tg)
            .where(played.c.uid.not_in(rewarded))
            .order_by(played.c.uid)
            .limit(limit)
        )
    ).all()
    return [(int(u), int(t)) for u, t in rows]


async def reward_stats(session: AsyncSession) -> tuple[int, list[tuple[str, int, datetime]]]:
    """How many players got the event card and the first ones (name, tg_id, time)."""
    rows = (
        await session.execute(
            select(User.display_name, User.tg_id, PartnerProgress.rewarded_at)
            .join(User, User.id == PartnerProgress.user_id)
            .where(PartnerProgress.event == CODE, PartnerProgress.rewarded_at.is_not(None))
            .order_by(PartnerProgress.rewarded_at)
        )
    ).all()
    return len(rows), [(n, int(t), at) for n, t, at in rows[:5]]


@dataclass(frozen=True, slots=True)
class EventView:
    active: bool
    own: int
    partner: int
    rewarded: bool
    starts: datetime
    ends: datetime


async def view(session: AsyncSession, user_id: int, now: datetime) -> EventView:
    rewarded = await session.scalar(
        select(PartnerProgress.rewarded_at).where(
            PartnerProgress.event == CODE, PartnerProgress.user_id == user_id
        )
    )
    return EventView(
        active=await is_active(session, now),
        own=await own_matches(session, user_id),
        partner=await partner_count(session, user_id),
        rewarded=rewarded is not None,
        starts=START,
        ends=END,
    )
