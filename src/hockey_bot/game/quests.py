"""Quests like in Brawl Stars: random daily and weekly sets, three mega quests per season.

Quests are created lazily for the current period (deterministic per user and period), progress
comes from game events (`track`), and rewards are paid once when a quest completes.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import CardTemplate, Quest, User, UserCard
from hockey_bot.game import economy, loot, nhlpass, plus
from hockey_bot.game.ledger import change_coins, grant_once

OFFSET = timedelta(hours=economy.DAILY_RESET_UTC_OFFSET_HOURS)


def periods(now: datetime) -> dict[str, str | None]:
    local = now + OFFSET
    year, week, _ = local.isocalendar()
    season = nhlpass.season_at(now)
    return {
        "daily": local.date().isoformat(),
        "weekly": f"{year}-W{week:02d}",
        "mega": season.code if season else None,
    }


def period_end(kind: str, now: datetime) -> datetime | None:
    local = now + OFFSET
    if kind == "daily":
        start = local.replace(hour=0, minute=0, second=0, microsecond=0)
        return start + timedelta(days=1) - OFFSET
    if kind == "weekly":
        start = local.replace(hour=0, minute=0, second=0, microsecond=0)
        return start + timedelta(days=7 - local.weekday()) - OFFSET
    season = nhlpass.season_at(now)
    return season.ends_at if season else None


def _templates(kind: str):
    if kind == "daily":
        return {q[0]: q for q in economy.DAILY_QUESTS}
    if kind == "weekly":
        return {q[0]: q for q in economy.WEEKLY_QUESTS}
    return {q[0]: q for q in economy.MEGA_QUESTS}


def title(quest: Quest) -> str:
    template = _templates(quest.kind).get(quest.code)
    player = (quest.param or "|игроком").split("|", 1)[1]
    return (template[1] if template else quest.code).format(n=quest.target, player=player)


def _key(quest: Quest) -> str:
    if quest.param:
        return f"{quest.metric}:{quest.param.split('|', 1)[0]}"
    return quest.metric


async def _owned_players(session: AsyncSession, user_id: int) -> list[tuple[str, str, str]]:
    rows = (
        await session.execute(
            select(CardTemplate.id, CardTemplate.last_name, CardTemplate.position)
            .join(UserCard, UserCard.template_id == CardTemplate.id)
            .where(UserCard.user_id == user_id)
            .distinct()
            .order_by(CardTemplate.id)
        )
    ).all()
    return [(tid, last.title(), pos) for tid, last, pos in rows]


def reward_text(quest: Quest) -> str:
    t = _templates(quest.kind).get(quest.code)
    if t is None:  # a retired quest (e.g. predictions): already paid or never payable
        return "квест закрыт"
    if quest.kind == "mega":
        extra = (
            loot.COLLECTION_TITLES.get(str(t[6]), "карты на выбор")
            if t[5] == "card"
            else "карты на выбор"
        )
        return f"{t[4]} опыта пасса + {extra}"
    return f"{t[4]} опыта пасса · {t[5]} монет"


PREDICTION_METRICS = ("predictions", "correct_predictions")


async def _real_games_soon(session: AsyncSession, now: datetime, hours: int) -> bool:
    from hockey_bot.db.models import RealMatch

    found = await session.scalar(
        select(RealMatch.id)
        .where(
            RealMatch.status == "scheduled",
            RealMatch.starts_at > now,
            RealMatch.starts_at <= now + timedelta(hours=hours),
        )
        .limit(1)
    )
    return found is not None


def _param_for(q, owned, rng: random.Random, can_predict: bool) -> tuple[bool, str | None]:
    """Like Brawl Stars with brawlers: a quest is offered only if the player can do it.
    Returns (allowed, param)."""
    if q[2] in PREDICTION_METRICS and not can_predict:
        return False, None
    if q[2] not in economy.PLAYER_QUEST_METRICS:
        return True, None
    players = [o for o in owned if not (q[2] == "goals_by" and o[2] == "G")]
    if not players:
        return False, None
    tid, name, _ = rng.choice(players)
    return True, f"{tid}|{name}"[:96]


async def ensure(session: AsyncSession, user_id: int, now: datetime, is_plus: bool) -> None:
    """Create this period's quests once (same random set for a user and period), then make
    sure every open quest is still possible (a sold card's quest is replaced)."""
    p = periods(now)
    rows = []
    owned = await _owned_players(session, user_id)
    hours = {"daily": 24, "weekly": 24 * 7}
    can_predict = {k: False for k in hours}  # predictions are closed
    daily_n = economy.PLUS_DAILY_QUEST_COUNT if is_plus else economy.DAILY_QUEST_COUNT
    for kind, pool, count in (
        ("daily", economy.DAILY_QUESTS, daily_n),
        ("weekly", economy.WEEKLY_QUESTS, economy.WEEKLY_QUEST_COUNT),
    ):
        exists = await session.scalar(
            select(Quest.id)
            .where(Quest.user_id == user_id, Quest.kind == kind, Quest.period == p[kind])
            .limit(1)
        )
        if exists is not None:
            continue
        rng = random.Random(f"{user_id}:{kind}:{p[kind]}")
        for q in rng.sample(list(pool), len(pool)):
            if count == 0:
                break
            allowed, param = _param_for(q, owned, rng, can_predict[kind])
            if not allowed:
                continue
            rows.append(
                dict(
                    user_id=user_id,
                    kind=kind,
                    period=p[kind],
                    code=q[0],
                    metric=q[2],
                    target=q[3],
                    param=param,
                )
            )
            count -= 1
    if p["mega"]:
        for q in economy.MEGA_QUESTS:
            rows.append(
                dict(
                    user_id=user_id,
                    kind="mega",
                    period=p["mega"],
                    code=q[0],
                    metric=q[2],
                    target=q[3],
                    param=None,
                )
            )
    if rows:
        await session.execute(
            insert(Quest).values(rows).on_conflict_do_nothing(constraint="uq_quest")
        )
    await _replace_impossible(session, user_id, now, owned, can_predict)


async def _replace_impossible(
    session: AsyncSession, user_id: int, now: datetime, owned, can_predict: dict[str, bool]
) -> None:
    owned_ids = {o[0] for o in owned}
    p = periods(now)
    for kind, pool in (("daily", economy.DAILY_QUESTS), ("weekly", economy.WEEKLY_QUESTS)):
        quests = (
            await session.scalars(
                select(Quest).where(
                    Quest.user_id == user_id, Quest.kind == kind, Quest.period == p[kind]
                )
            )
        ).all()
        taken = {q.code for q in quests}
        for quest in quests:
            if quest.completed_at is not None or not quest.param:
                continue
            if quest.param.split("|", 1)[0] in owned_ids:
                continue
            # the card is gone (sold): swap the quest for another possible one, progress resets
            rng = random.Random(f"{user_id}:{quest.id}:replace")
            for q in rng.sample(list(pool), len(pool)):
                if q[0] in taken:
                    continue
                allowed, param = _param_for(q, owned, rng, can_predict[kind])
                if allowed:
                    quest.code, quest.metric, quest.target, quest.param = q[0], q[2], q[3], param
                    quest.progress = 0
                    taken.add(q[0])
                    break
            else:
                await session.delete(quest)
    await session.flush()


async def quests_with_card(
    session: AsyncSession, user_id: int, template_id: str, now: datetime
) -> list[Quest]:
    """Open quests that need this player (shown as a warning before a quick sell)."""
    p = periods(now)
    return list(
        (
            await session.scalars(
                select(Quest).where(
                    Quest.user_id == user_id,
                    Quest.period.in_([v for v in p.values() if v]),
                    Quest.completed_at.is_(None),
                    Quest.param.like(f"{template_id}|%"),
                )
            )
        ).all()
    )


async def current(session: AsyncSession, user_id: int, now: datetime) -> list[Quest]:
    p = periods(now)
    keys = [(k, v) for k, v in p.items() if v]
    result = []
    for kind, period in keys:
        result += (
            await session.scalars(
                select(Quest)
                .where(Quest.user_id == user_id, Quest.kind == kind, Quest.period == period)
                .order_by(Quest.id)
                .execution_options(populate_existing=True)
            )
        ).all()
    return result


async def track(
    session: AsyncSession, user: User, now: datetime, metrics: dict[str, int]
) -> list[str]:
    """Add progress; pay rewards of quests completed now. Returns reward texts."""
    metrics = {k: v for k, v in metrics.items() if v > 0}
    if not metrics:
        return []
    is_plus = await plus.is_plus(session, user.id, now)
    await ensure(session, user.id, now, is_plus)
    texts = []
    for quest in await current(session, user.id, now):
        inc = metrics.get(_key(quest), 0)
        if not inc or quest.completed_at is not None:
            continue
        quest.progress = min(quest.target, quest.progress + inc)
        if quest.progress < quest.target:
            continue
        quest.completed_at = now
        key = f"quest:{quest.id}"
        if not await grant_once(session, user.id, key, {"code": quest.code}):
            continue
        t = _templates(quest.kind)[quest.code]
        _, notes = await nhlpass.add_xp(session, user, t[4], now, is_plus)
        if quest.kind == "mega":
            await loot.grant(session, user, t[5], t[6], key)
        elif t[5]:
            await change_coins(session, user.id, t[5], "quest", key)
        texts.append(f"Квест выполнен: {title(quest)} — {reward_text(quest)}")
        texts += notes
    await session.flush()
    return texts


@dataclass(slots=True)
class QuestView:
    daily: list[Quest]
    weekly: list[Quest]
    mega: list[Quest]
    daily_ends: datetime | None
    weekly_ends: datetime | None


async def view(session: AsyncSession, user_id: int, now: datetime) -> QuestView:
    await ensure(session, user_id, now, await plus.is_plus(session, user_id, now))
    quests = await current(session, user_id, now)
    return QuestView(
        [q for q in quests if q.kind == "daily"],
        [q for q in quests if q.kind == "weekly"],
        [q for q in quests if q.kind == "mega"],
        period_end("daily", now),
        period_end("weekly", now),
    )
