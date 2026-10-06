"""Prediction Pass: free predictions on real NHL/KHL games and the pass levels.

Scoring is asymmetric (economy.PREDICTION_CORRECT / PREDICTION_WRONG), so pass progress only
grows for players who pick winners noticeably better than a coin flip.
"""

from __future__ import annotations

import random
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import Prediction, RealMatch, User
from hockey_bot.game import economy, loot, nhlpass, plus
from hockey_bot.game.errors import GameError, NotFound
from hockey_bot.game.ledger import grant_once
from hockey_bot.game.realsources import RealGame


async def upsert_games(session: AsyncSession, games: list[RealGame], now: datetime) -> int:
    """Insert or refresh games. Rows corrected by an admin (manual) keep their result."""
    if not games:
        return 0
    rows = [
        {
            "league": g.league,
            "source": g.source,
            "external_id": g.external_id,
            "starts_at": g.starts_at,
            "home_code": g.home_code,
            "away_code": g.away_code,
            "home_name": g.home_name,
            "away_name": g.away_name,
            "status": g.status,
            "home_score": g.home_score,
            "away_score": g.away_score,
            "winner": g.winner,
            "updated_at": now,
        }
        for g in games
    ]
    stmt = insert(RealMatch).values(rows)
    keep = RealMatch.manual.is_(False) & RealMatch.settled_at.is_(None)
    await session.execute(
        stmt.on_conflict_do_update(
            constraint="uq_real_match_source",
            set_={
                k: stmt.excluded[k] for k in rows[0] if k not in ("league", "source", "external_id")
            },
            where=keep,
        )
    )
    session.expire_all()  # ORM objects loaded earlier in this session must see new results
    return len(rows)


@dataclass(frozen=True, slots=True)
class Season:
    code: str
    starts_at: datetime
    ends_at: datetime


async def current_season(session: AsyncSession, now: datetime) -> Season:
    """A Prediction Pass season lasts two FACEOFF Pass seasons (economy.PREDICTION_SEASONS);
    after the listed ones, 56-day seasons continue automatically."""
    for code, start, end in economy.PREDICTION_SEASONS:
        s, e = datetime.fromisoformat(start), datetime.fromisoformat(end)
        if s <= now < e:
            return Season(code, s, e)
    code, _, last_end = economy.PREDICTION_SEASONS[-1]
    base = datetime.fromisoformat(last_end)
    length = timedelta(days=economy.PREDICTION_SEASON_DAYS)
    index = max(0, int((now - base) / length))
    begin = base + length * index
    return Season(f"pp{len(economy.PREDICTION_SEASONS) + index + 1}", begin, begin + length)


@dataclass(slots=True)
class PassView:
    season: Season
    points: int
    correct: int
    settled: int
    pending: int
    level: int
    next_points: int | None
    levels: list[tuple[int, str]] = field(default_factory=list)


def level_for(points: int) -> int:
    return sum(1 for need, _, _ in economy.PASS_LEVELS if points >= need)


def reward_title(kind: str, value: object) -> str:
    if kind == "coins":
        return f"{value} монет"
    if kind == "pack":
        return "Одна карточка" if value == "single" else "Пак из 3 карточек"
    return "Карточка Prediction Pass"


async def season_points(
    session: AsyncSession, user_id: int, season: Season
) -> tuple[int, int, int]:
    """(points, settled, correct). Points never drop below zero: a mistake at 0 costs nothing,
    so a bad streak cannot dig a hole that later correct picks must climb out of."""
    rows = (
        await session.scalars(
            select(Prediction.points)
            .join(RealMatch, RealMatch.id == Prediction.real_match_id)
            .where(
                Prediction.user_id == user_id,
                Prediction.points.is_not(None),
                RealMatch.starts_at >= season.starts_at,
                RealMatch.starts_at < season.ends_at,
            )
            .order_by(RealMatch.starts_at, Prediction.id)
        )
    ).all()
    points = 0
    for p in rows:
        points = max(0, points + int(p))
    return points, len(rows), sum(1 for p in rows if p > 0)


async def pass_view(session: AsyncSession, user_id: int, now: datetime) -> PassView:
    season = await current_season(session, now)
    points, settled, correct = await season_points(session, user_id, season)
    pending = await session.scalar(
        select(func.count())
        .select_from(Prediction)
        .where(Prediction.user_id == user_id, Prediction.points.is_(None))
    )
    reached = await _reached_levels(session, user_id, season)
    level = max([*reached, 0])
    nxt = next((need for i, (need, _, _) in enumerate(economy.PASS_LEVELS, 1) if i > level), None)
    levels = [(need, reward_title(k, v)) for need, k, v in economy.PASS_LEVELS]
    return PassView(season, points, correct, settled, int(pending or 0), level, nxt, levels)


async def _reached_levels(session: AsyncSession, user_id: int, season: Season) -> list[int]:
    from hockey_bot.db.models import RewardGrant

    keys = (
        await session.scalars(
            select(RewardGrant.source_key).where(
                RewardGrant.user_id == user_id,
                RewardGrant.source_key.like(f"pass:{season.code}:L%"),
            )
        )
    ).all()
    return [int(k.rsplit("L", 1)[1]) for k in keys]


async def upcoming(
    session: AsyncSession, user_id: int, now: datetime
) -> list[tuple[RealMatch, str | None]]:
    until = now + timedelta(hours=economy.PREDICTION_WINDOW_HOURS)
    rows = (
        await session.execute(
            select(RealMatch, Prediction.pick)
            .outerjoin(
                Prediction,
                (Prediction.real_match_id == RealMatch.id) & (Prediction.user_id == user_id),
            )
            .where(
                RealMatch.status == "scheduled",
                RealMatch.starts_at > now,
                RealMatch.starts_at <= until,
            )
            .order_by(RealMatch.starts_at, RealMatch.league, RealMatch.id)
        )
    ).all()
    return [(m, pick) for m, pick in rows]


async def set_pick(
    session: AsyncSession, user_id: int, match_id: int, pick: str, now: datetime
) -> RealMatch:
    if pick not in ("home", "away"):
        raise GameError("Неизвестный выбор.")
    match = await session.get(RealMatch, match_id)
    if match is None:
        raise NotFound("Матч не найден.")
    if match.status != "scheduled" or match.starts_at <= now:
        raise GameError("Матч уже начался, прогноз закрыт.")
    existed = await session.scalar(
        select(Prediction.id).where(
            Prediction.user_id == user_id, Prediction.real_match_id == match_id
        )
    )
    stmt = insert(Prediction).values(user_id=user_id, real_match_id=match_id, pick=pick)
    await session.execute(
        stmt.on_conflict_do_update(
            constraint="uq_prediction_user_match",
            set_={"pick": pick, "created_at": now},
            where=Prediction.points.is_(None),
        )
    )
    if existed is None:
        user = await session.get(User, user_id)
        if user is not None:
            from hockey_bot.game import quests

            await quests.track(session, user, now, {"predictions": 1})
    return match


@dataclass(slots=True)
class Settlement:
    correct: int = 0
    wrong: int = 0
    points: int = 0
    rewards: list[str] = field(default_factory=list)


async def settle(
    session: AsyncSession, now: datetime, rng: random.Random | None = None
) -> dict[int, Settlement]:
    """Score predictions of finished games once; grant newly reached pass levels."""
    matches = (
        await session.scalars(
            select(RealMatch)
            .where(
                RealMatch.status.in_(("finished", "cancelled")),
                RealMatch.settled_at.is_(None),
            )
            .with_for_update(skip_locked=True)
            .execution_options(populate_existing=True)
        )
    ).all()
    result: dict[int, Settlement] = defaultdict(Settlement)
    for match in matches:
        if match.status == "cancelled" or match.winner is None:
            if match.status == "cancelled":
                await session.execute(
                    update(Prediction)
                    .where(Prediction.real_match_id == match.id, Prediction.points.is_(None))
                    .values(points=0)
                )
                match.settled_at = now
            continue
        preds = (
            await session.scalars(
                select(Prediction).where(
                    Prediction.real_match_id == match.id, Prediction.points.is_(None)
                )
            )
        ).all()
        for p in preds:
            ok = p.pick == match.winner
            p.points = economy.PREDICTION_CORRECT if ok else economy.PREDICTION_WRONG
            if not ok and await _shield(session, p.user_id, now):
                p.points = 0
            s = result[p.user_id]
            s.correct += ok
            s.wrong += not ok
            s.points += p.points
        match.settled_at = now
    await session.flush()
    for user_id, summary in result.items():
        summary.rewards = await claim_levels(session, user_id, now, rng)
        user = await session.get(User, user_id)
        if user is not None and summary.correct:
            _, texts = await nhlpass.add_xp(
                session, user, summary.correct * economy.PASS_XP_PREDICTION, now
            )
            summary.rewards += texts
            from hockey_bot.game import quests

            summary.rewards += await quests.track(
                session, user, now, {"correct_predictions": summary.correct}
            )
    return dict(result)


async def _shield(session: AsyncSession, user_id: int, now: datetime) -> bool:
    """FACEOFF+: the first wrong pick of a (Moscow) day costs no points."""
    if not await plus.is_plus(session, user_id, now):
        return False
    day = (now + timedelta(hours=economy.DAILY_RESET_UTC_OFFSET_HOURS)).date().isoformat()
    return await grant_once(session, user_id, f"shield:{day}", {})


async def claim_levels(
    session: AsyncSession, user_id: int, now: datetime, rng: random.Random | None = None
) -> list[str]:
    season = await current_season(session, now)
    points, _, _ = await season_points(session, user_id, season)
    user = await session.get(User, user_id)
    if user is None:
        return []
    texts = []
    for index, (need, kind, value) in enumerate(economy.PASS_LEVELS, 1):
        if points < need:
            break
        key = f"pass:{season.code}:L{index}"
        if not await grant_once(session, user_id, key, {"points": points}):
            continue
        reward = await loot.grant(session, user, kind, value, key, rng)
        if reward is not None:
            texts.append(f"Уровень {index}: {reward.text}")
    return texts


async def set_result(
    session: AsyncSession, match_id: int, home: int, away: int, now: datetime
) -> RealMatch:
    """Admin correction when a source is late or wrong. Winner = higher score."""
    match = await session.get(RealMatch, match_id, with_for_update=True)
    if match is None:
        raise NotFound("Матч не найден.")
    if match.settled_at is not None:
        raise GameError("Прогнозы на этот матч уже рассчитаны.")
    if home == away:
        raise GameError("В хоккее у матча всегда есть победитель (с учётом ОТ и буллитов).")
    match.home_score, match.away_score = home, away
    match.winner = "home" if home > away else "away"
    match.status = "finished"
    match.manual = True
    match.updated_at = now
    await session.flush()
    return match
