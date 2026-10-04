"""Referral pass: invite friends by link, get rewards for every friend who really plays.

A friend is attached only to a fresh account (no side yet, created within a day) and counts
after REFERRAL_QUALIFY_MATCHES rewarded ranked matches. Levels are claimed under the
inviter's row lock, so every reward is paid exactly once.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import CardTemplate, User
from hockey_bot.game import economy
from hockey_bot.game.ledger import lock_user

PREFIX = "r_"


def payload(user_id: int) -> str:
    return f"{PREFIX}{user_id}"


def parse(start_payload: str) -> int | None:
    if not start_payload.startswith(PREFIX):
        return None
    raw = start_payload[len(PREFIX) :]
    return int(raw) if raw.isdigit() else None


async def attach(session: AsyncSession, user: User, inviter_id: int, now: datetime) -> bool:
    """Remember who invited a brand-new player. Returns True if attached."""
    if (
        inviter_id == user.id
        or user.referrer_id is not None
        or user.side is not None
        or user.matches_played > 0
        or user.created_at < now - timedelta(hours=economy.REFERRAL_JOIN_WINDOW_HOURS)
    ):
        return False
    inviter = await session.get(User, inviter_id)
    if inviter is None or inviter.is_banned or inviter.referrer_id == user.id:
        return False
    result = await session.execute(
        update(User)
        .where(User.id == user.id, User.referrer_id.is_(None))
        .values(referrer_id=inviter_id)
    )
    user.referrer_id = inviter_id
    return bool(result.rowcount)


def describe(kind: str, value: object) -> str:
    from hockey_bot.game.loot import COLLECTION_TITLES
    from hockey_bot.game.packs import PACK_NAMES

    if kind == "coins":
        return f"{value} монет"
    if kind == "pack":
        return PACK_NAMES.get(str(value), "Пак")
    if kind == "card":
        return f"Карточка {COLLECTION_TITLES.get(str(value), str(value))}"
    if kind == "plus":
        return f"FACEOFF+ на {value} дней"
    if kind == "template":
        template_id, level = value
        names = {economy.MCKENNA: "Гэвин Маккенна", economy.MAGGIO: "Мэтью Маджио"}
        name = names.get(template_id, template_id.rsplit("_", 1)[-1].title())
        return f"{name} · FACEOFF Make · +{level}"
    return str(value)


def level_title(rewards) -> str:
    return " + ".join(describe(kind, value) for kind, value in rewards)


async def qualified_count(session: AsyncSession, inviter_id: int) -> int:
    return int(
        await session.scalar(
            select(func.count())
            .select_from(User)
            .where(User.referrer_id == inviter_id, User.referral_qualified_at.is_not(None))
        )
        or 0
    )


async def claim(session: AsyncSession, inviter_id: int) -> list[str]:
    """Pay every reached level that was not paid yet. Returns reward texts."""
    from hockey_bot.game.loot import grant

    inviter = await lock_user(session, inviter_id)
    friends = await qualified_count(session, inviter_id)
    texts: list[str] = []
    for need, rewards in economy.REFERRAL_LEVELS:
        if need <= inviter.referral_level or need > friends:
            continue
        for i, (kind, value) in enumerate(rewards):
            loot = await grant(session, inviter, kind, value, f"referral:{need}:{i}")
            if loot is not None:
                texts.append(loot.text)
        inviter.referral_level = need
    await session.flush()
    return texts


async def on_ranked_match(session: AsyncSession, user: User, now: datetime) -> str | None:
    """Count a rewarded ranked match of an invited player. Returns the friend's bonus text."""
    if user.referrer_id is None or user.referral_qualified_at is not None:
        return None
    user.referral_matches += 1
    if user.referral_matches < economy.REFERRAL_QUALIFY_MATCHES:
        return None
    from hockey_bot.game.loot import grant

    user.referral_qualified_at = now
    kind, value = economy.REFERRAL_FRIEND_REWARD
    loot = await grant(session, user, kind, value, "referral:friend")
    await claim(session, user.referrer_id)
    return loot.text if loot else None


@dataclass(frozen=True, slots=True)
class ReferralView:
    link: str
    friends: int
    pending: int
    level: int
    levels: list[tuple[int, str, bool]]  # (friends needed, rewards, reached)
    next_need: int | None
    invited_by: str | None
    my_matches: int
    my_qualified: bool


async def view(session: AsyncSession, user: User, bot_username: str) -> ReferralView:
    friends = await qualified_count(session, user.id)
    invited = int(
        await session.scalar(
            select(func.count()).select_from(User).where(User.referrer_id == user.id)
        )
        or 0
    )
    inviter = await session.get(User, user.referrer_id) if user.referrer_id else None
    levels = [(need, level_title(r), need <= friends) for need, r in economy.REFERRAL_LEVELS]
    next_need = next((need for need, _, done in levels if not done), None)
    return ReferralView(
        link=f"https://t.me/{bot_username}?start={payload(user.id)}",
        friends=friends,
        pending=invited - friends,
        level=user.referral_level,
        levels=levels,
        next_need=next_need,
        invited_by=inviter.display_name if inviter else None,
        my_matches=user.referral_matches,
        my_qualified=user.referral_qualified_at is not None,
    )


async def hero_cards(session: AsyncSession) -> list:
    """McKenna (+2) and Maggio (+5) for the referral screen cover."""
    from hockey_bot.db.models import UserCard
    from hockey_bot.game.cards import OwnedCard, _owned

    out: list[OwnedCard] = []
    for template_id, level in ((economy.MCKENNA, 2), (economy.MAGGIO, 5)):
        tpl = await session.get(CardTemplate, template_id)
        if tpl is not None:
            out.append(_owned(UserCard(id=0, template_id=template_id, level=level), tpl))
    return out


async def pending_notifications(session: AsyncSession) -> list[tuple[int, list[str]]]:
    """Inviters with newly reached levels; marks them notified."""
    rows = (
        await session.scalars(
            select(User).where(User.referral_level > User.referral_notified).with_for_update()
        )
    ).all()
    out = []
    for user in rows:
        titles = [
            f"{need} — {level_title(r)}"
            for need, r in economy.REFERRAL_LEVELS
            if user.referral_notified < need <= user.referral_level
        ]
        user.referral_notified = user.referral_level
        out.append((user.id, titles))
    await session.flush()
    return out
