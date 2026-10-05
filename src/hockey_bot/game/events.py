"""Launch event "First Line: NHL vs KHL": personal tasks and the shared score of the sides."""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import CardTemplate, EventPoints, EventTaskProgress, GameEvent
from hockey_bot.game.cards import add_card
from hockey_bot.game.ledger import change_coins, grant_once

FIRST_LINE_CODE = "first_line_launch"
FIRST_LINE_TITLE = "First Line: NHL vs KHL"


@dataclass(frozen=True, slots=True)
class TaskDef:
    code: str
    title: str
    metric: str  # matches | wins | goals | rival_wins
    target: int
    coins: int
    points: int


TASKS: tuple[TaskDef, ...] = (
    TaskDef("play3", "Сыграй 3 матча", "matches", 3, 100, 30),
    TaskDef("win2", "Одержи 2 победы", "wins", 2, 120, 40),
    TaskDef("goals10", "Забей 10 голов", "goals", 10, 130, 40),
    TaskDef("rival", "Победи соперника из другой лиги", "rival_wins", 1, 150, 50),
)
FINAL_REWARD_TEXT = "карточка First Line вашей лиги"


async def get_active_event(
    session: AsyncSession, now: datetime | None = None, code: str = FIRST_LINE_CODE
) -> GameEvent | None:
    now = now or datetime.now(UTC)
    event = await session.get(GameEvent, code)
    if event is None or not event.active or not (event.starts_at <= now < event.ends_at):
        return None
    return event


async def add_points(
    session: AsyncSession, event_code: str, user_id: int, side: str, points: int, source_key: str
) -> bool:
    stmt = (
        insert(EventPoints)
        .values(
            event_code=event_code, user_id=user_id, side=side, points=points, source_key=source_key
        )
        .on_conflict_do_nothing(constraint="uq_event_points_source")
        .returning(EventPoints.id)
    )
    return (await session.scalar(stmt)) is not None


@dataclass(frozen=True, slots=True)
class TaskUpdate:
    completed: list[TaskDef]
    final_card: str | None


async def on_match_finished(
    session: AsyncSession,
    event: GameEvent,
    user_id: int,
    side: str,
    *,
    won: bool,
    goals: int,
    rival_win: bool,
    rng: random.Random | None = None,
) -> TaskUpdate:
    increments = {"matches": 1, "wins": int(won), "goals": goals, "rival_wins": int(rival_win)}
    completed: list[TaskDef] = []
    now = datetime.now(UTC)
    for task in TASKS:
        inc = increments[task.metric]
        row = await session.scalar(
            select(EventTaskProgress)
            .where(
                EventTaskProgress.event_code == event.code,
                EventTaskProgress.user_id == user_id,
                EventTaskProgress.task_code == task.code,
            )
            .with_for_update()
        )
        if row is None:
            row = EventTaskProgress(
                event_code=event.code, user_id=user_id, task_code=task.code, progress=0
            )
            session.add(row)
        if row.completed_at is not None or inc == 0:
            continue
        row.progress = min(task.target, (row.progress or 0) + inc)
        if row.progress >= task.target:
            row.completed_at = now
            source = f"event:{event.code}:task:{task.code}"
            if await grant_once(session, user_id, source):
                await change_coins(session, user_id, task.coins, "event_task", source)
                await add_points(session, event.code, user_id, side, task.points, source)
                completed.append(task)
    await session.flush()

    final_card = None
    done = await session.scalar(
        select(func.count())
        .select_from(EventTaskProgress)
        .where(
            EventTaskProgress.event_code == event.code,
            EventTaskProgress.user_id == user_id,
            EventTaskProgress.completed_at.is_not(None),
        )
    )
    if done == len(TASKS) and await grant_once(session, user_id, f"event:{event.code}:final"):
        pool = (
            await session.scalars(
                select(CardTemplate)
                .where(CardTemplate.collection == "first_line", CardTemplate.league == side)
                .order_by(CardTemplate.id)
            )
        ).all()
        if pool:
            tpl = (rng or random.SystemRandom()).choice(pool)
            card = await add_card(session, user_id, tpl.id, source=f"event:{event.code}")
            final_card = f"{card.name} · {card.collection_name} · OVR {card.ovr}"
    return TaskUpdate(completed, final_card)


@dataclass(frozen=True, slots=True)
class TaskView:
    task: TaskDef
    progress: int
    done: bool


@dataclass(frozen=True, slots=True)
class EventView:
    title: str
    ends_at: datetime
    side_points: dict[str, int]
    my_points: int
    tasks: list[TaskView]
    final_granted: bool


async def event_view(session: AsyncSession, user_id: int, event: GameEvent) -> EventView:
    sides = dict(
        (
            await session.execute(
                select(EventPoints.side, func.coalesce(func.sum(EventPoints.points), 0))
                .where(EventPoints.event_code == event.code)
                .group_by(EventPoints.side)
            )
        ).all()
    )
    mine = await session.scalar(
        select(func.coalesce(func.sum(EventPoints.points), 0)).where(
            EventPoints.event_code == event.code, EventPoints.user_id == user_id
        )
    )
    rows = {
        r.task_code: r
        for r in (
            await session.scalars(
                select(EventTaskProgress).where(
                    EventTaskProgress.event_code == event.code,
                    EventTaskProgress.user_id == user_id,
                )
            )
        ).all()
    }
    tasks = [
        TaskView(
            t,
            rows[t.code].progress if t.code in rows else 0,
            t.code in rows and rows[t.code].completed_at is not None,
        )
        for t in TASKS
    ]
    return EventView(
        title=event.title,
        ends_at=event.ends_at,
        side_points={"NHL": int(sides.get("NHL", 0)), "KHL": int(sides.get("KHL", 0))},
        my_points=int(mine or 0),
        tasks=tasks,
        final_granted=all(t.done for t in tasks),
    )


async def personal_points(session: AsyncSession, event_code: str, user_id: int) -> int:
    return int(
        await session.scalar(
            select(func.coalesce(func.sum(EventPoints.points), 0)).where(
                EventPoints.event_code == event_code, EventPoints.user_id == user_id
            )
        )
        or 0
    )


async def claim_milestones(session: AsyncSession, user, event: GameEvent) -> list[str]:
    """Personal event milestones (economy.EVENT_MILESTONES), each paid once."""
    from hockey_bot.game import economy, loot

    points = await personal_points(session, event.code, user.id)
    texts = []
    for index, (need, kind, value) in enumerate(economy.EVENT_MILESTONES, 1):
        if points < need:
            break
        key = f"event:{event.code}:ms{index}"
        if not await grant_once(session, user.id, key, {"points": points}):
            continue
        reward = await loot.grant(session, user, kind, value, key)
        if reward is not None:
            texts.append(f"Событие · {need} очков: {reward.text}")
    return texts


async def side_standings(
    session: AsyncSession, event_code: str
) -> dict[str, tuple[int, int, float]]:
    """Per side: total points, participants (>= min points) and points per participant."""
    from hockey_bot.game import economy

    per_user = (
        select(EventPoints.side, EventPoints.user_id, func.sum(EventPoints.points).label("pts"))
        .where(EventPoints.event_code == event_code)
        .group_by(EventPoints.side, EventPoints.user_id)
        .subquery()
    )
    rows = (
        await session.execute(
            select(
                per_user.c.side,
                func.coalesce(func.sum(per_user.c.pts), 0),
                func.count().filter(per_user.c.pts >= economy.EVENT_MIN_POINTS_FOR_SIDE_REWARD),
            ).group_by(per_user.c.side)
        )
    ).all()
    result = {"NHL": (0, 0, 0.0), "KHL": (0, 0, 0.0)}
    for side, total, people in rows:
        result[side] = (int(total), int(people), int(total) / max(1, int(people)))
    return result


async def finish_event(session: AsyncSession, now: datetime) -> list[tuple[int, str]]:
    """After the event: the side with more points PER ACTIVE PLAYER wins (fair for a smaller side).
    Everyone with enough points gets the side reward; top contributors also a First Line card."""
    from hockey_bot.db.models import User
    from hockey_bot.game import economy, loot

    event = await session.get(GameEvent, FIRST_LINE_CODE)
    if event is None or now < event.ends_at:
        return []
    standings = await side_standings(session, event.code)
    winner = max(("NHL", "KHL"), key=lambda s: (standings[s][2], standings[s][0]))
    per_user = (
        await session.execute(
            select(EventPoints.user_id, EventPoints.side, func.sum(EventPoints.points))
            .where(EventPoints.event_code == event.code)
            .group_by(EventPoints.user_id, EventPoints.side)
            .order_by(func.sum(EventPoints.points).desc())
        )
    ).all()
    notes: list[tuple[int, str]] = []
    rank = {"NHL": 0, "KHL": 0}
    for user_id, side, points in per_user:
        if int(points) < economy.EVENT_MIN_POINTS_FOR_SIDE_REWARD:
            continue
        rank[side] += 1
        key = f"event:{event.code}:side"
        if not await grant_once(session, user_id, key, {"winner": winner}):
            continue
        user = await session.get(User, user_id)
        rewards = (
            economy.EVENT_WIN_SIDE_REWARD if side == winner else economy.EVENT_LOSE_SIDE_REWARD
        )
        texts = []
        for i, (kind, value) in enumerate(rewards):
            reward = await loot.grant(session, user, kind, value, f"{key}:{i}")
            if reward:
                texts.append(reward.text)
        if int(points) >= economy.EVENT_ACTIVE_POINTS:
            bonus = (
                economy.EVENT_WIN_ACTIVE_BONUS
                if side == winner
                else economy.EVENT_LOSE_ACTIVE_BONUS
            )
            for i, (kind, value) in enumerate(bonus):
                reward = await loot.grant(session, user, kind, value, f"{key}:active:{i}")
                if reward:
                    texts.append(f"за {economy.EVENT_ACTIVE_POINTS}+ очков: {reward.text}")
        if rank[side] <= economy.EVENT_TOP_PER_SIDE:
            for i, (kind, value) in enumerate(economy.EVENT_TOP_REWARD):
                reward = await loot.grant(session, user, kind, value, f"{key}:top:{i}")
                if reward:
                    texts.append(f"за {rank[side]}-е место в своей лиге: {reward.text}")
        result = "победила" if side == winner else "уступила"
        notes.append(
            (
                user_id,
                f"Событие завершено: ваша лига {result}. Награды: " + "; ".join(_merge(texts)),
            )
        )
    return notes


def _merge(texts: list[str]) -> list[str]:
    """«Одна карточка» ×10 instead of ten equal lines; keeps the order."""
    counts: dict[str, int] = {}
    for t in texts:
        counts[t] = counts.get(t, 0) + 1
    return [t if n == 1 else f"{t} ×{n}" for t, n in counts.items()]
