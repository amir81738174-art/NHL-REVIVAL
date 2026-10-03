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
    TaskDef("play3", "Сыграй 3 матча", "matches", 3, 200, 30),
    TaskDef("win2", "Одержи 2 победы", "wins", 2, 250, 40),
    TaskDef("goals10", "Забей 10 голов", "goals", 10, 250, 40),
    TaskDef("rival", "Победи соперника из другой лиги", "rival_wins", 1, 300, 50),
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
