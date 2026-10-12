"""Anti-autoclicker: invisible behaviour checks + a human check that a vision model can't pass.

1. After every match the player's recent behaviour is scored (never shown to the player):
   - AFK farming: many matches in a row without a single tactic pressed (an autoclicker
     that only taps «Ещё матч»);
   - inhuman reactions: tactics pressed faster than a person can read the board, or with
     machine-regular timing;
   - non-stop play: too many matches in a short window or in a day.
   A spot check also comes every SPOT_EVERY matches after the last pass.
2. A flagged player must pass a «drag the puck around the defender into the goal» check in a
   Telegram Mini App before the next match. The server checks that the request is signed by
   Telegram for this very user (initData) and that the drag looks like a human finger: start
   on the puck, end in the goal, go around the defender, uneven speed, natural timing.
   Reading the picture is not enough — the movement itself is the answer.
"""

from __future__ import annotations

import math
import random
import secrets
import statistics
from datetime import datetime, timedelta
from itertools import pairwise

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import HumanCheck, Match, MatchDecision, User
from hockey_bot.game.errors import GameError

# in a row without a single pressed tactic; a timeout keeps the last tactic, so a person who just
# watches several matches is normal (6 flagged live players far too often)
AFK_MATCHES = 15
FAST_MS = 650  # faster than reading the board
FAST_SHARE = 0.6
MIN_DECISIONS = 16
REGULAR_CV = 0.12  # coefficient of variation of reaction times
WINDOW = timedelta(hours=3)
WINDOW_MAX = 140  # ranked matches in WINDOW (a match lasts ~1 min since 12.10)
DAY_MAX = 440
SPOT_EVERY = 120  # matches after the last pass
CHECK_TTL = timedelta(minutes=15)
MAX_ATTEMPTS = 6
FAIL_LIMIT = 20  # failed attempts in a row ->
BLOCK = timedelta(days=7)  # no matches for a week


class CheckRequired(GameError):
    def __init__(self) -> None:
        super().__init__("Нужна короткая проверка, что ты не бот.")


def needs_check(user: User) -> bool:
    if user.is_bot or user.check_required_at is None:
        return False
    return user.check_passed_at is None or user.check_passed_at < user.check_required_at


def blocked_until(user: User, now: datetime) -> datetime | None:
    until = user.match_block_until
    return until if until is not None and until > now else None


def block_text(until: datetime) -> str:
    local = until + timedelta(hours=3)
    return (
        f"⛔ Матчи заблокированы до {local:%d.%m %H:%M} МСК: {FAIL_LIMIT} проверок подряд "
        "не пройдены. После этого снова будет доступна проверка."
    )


class MatchBlocked(GameError):
    pass


def require(user: User, reason: str, now: datetime) -> None:
    if not needs_check(user):
        user.check_required_at = now
        user.check_reason = reason[:64]


def _mine(user_id: int):
    return or_(Match.home_user_id == user_id, Match.away_user_id == user_id)


async def _recent_matches(session: AsyncSession, user_id: int, limit: int) -> list[Match]:
    return list(
        (
            await session.scalars(
                select(Match)
                .where(_mine(user_id), Match.status == "finished")
                .order_by(Match.finished_at.desc())
                .limit(limit)
            )
        ).all()
    )


async def suspicion(session: AsyncSession, user: User, now: datetime) -> str | None:
    """Why this player looks automated, or None."""
    recent = await _recent_matches(session, user.id, AFK_MATCHES)
    if len(recent) >= AFK_MATCHES:
        pressed = 0
        for m in recent:
            side = "home" if m.home_user_id == user.id else "away"
            pressed += int(
                await session.scalar(
                    select(func.count())
                    .select_from(MatchDecision)
                    .where(
                        MatchDecision.match_id == m.id,
                        MatchDecision.side == side,
                        MatchDecision.source == "player",
                    )
                )
                or 0
            )
        if pressed == 0:
            return "afk: матчи без единого выбора тактики"

    ids = [m.id for m in await _recent_matches(session, user.id, 12)]
    if ids:
        rows = (
            await session.execute(
                select(MatchDecision.reaction_ms, Match.home_user_id, MatchDecision.side)
                .join(Match, Match.id == MatchDecision.match_id)
                .where(
                    MatchDecision.match_id.in_(ids),
                    MatchDecision.source == "player",
                    MatchDecision.reaction_ms.is_not(None),
                )
            )
        ).all()
        times = [
            ms
            for ms, home, side in rows
            if (side == "home") == (home == user.id) and ms is not None and ms >= 0
        ]
        if len(times) >= MIN_DECISIONS:
            fast = sum(t < FAST_MS for t in times) / len(times)
            if fast >= FAST_SHARE:
                return "реакция быстрее человека"
            mean = statistics.fmean(times)
            if mean > 0 and statistics.pstdev(times) / mean < REGULAR_CV:
                return "машинно ровный ритм нажатий"

    window = int(
        await session.scalar(
            select(func.count())
            .select_from(Match)
            .where(_mine(user.id), Match.mode == "ranked", Match.finished_at >= now - WINDOW)
        )
        or 0
    )
    if window >= WINDOW_MAX:
        return "слишком долгая игра без перерыва"
    day = int(
        await session.scalar(
            select(func.count())
            .select_from(Match)
            .where(
                _mine(user.id),
                Match.mode == "ranked",
                Match.finished_at >= now - timedelta(days=1),
            )
        )
        or 0
    )
    if day >= DAY_MAX:
        return "слишком много матчей за сутки"

    since = user.check_passed_at or user.created_at
    played = int(
        await session.scalar(
            select(func.count())
            .select_from(Match)
            .where(_mine(user.id), Match.status == "finished", Match.finished_at >= since)
        )
        or 0
    )
    if played >= SPOT_EVERY:
        return "плановая проверка"
    return None


async def after_match(session: AsyncSession, user: User, now: datetime) -> None:
    if user.is_bot or needs_check(user):
        return
    reason = await suspicion(session, user, now)
    if reason:
        require(user, reason, now)


# --- the drag check -------------------------------------------------------------------------


def _params(rng: random.Random) -> dict:
    """Puck bottom, goal top, a defender in between: the path has to bend around it."""
    px, gx = rng.uniform(0.2, 0.8), rng.uniform(0.25, 0.75)
    py, gy = rng.uniform(0.80, 0.88), rng.uniform(0.12, 0.18)
    t = rng.uniform(0.42, 0.58)
    dx = px + (gx - px) * t + rng.uniform(-0.04, 0.04)
    dy = py + (gy - py) * t
    return {
        "puck": [round(px, 3), round(py, 3)],
        "goal": [round(gx, 3), round(gy, 3)],
        "defender": [round(dx, 3), round(dy, 3)],
        "r": round(rng.uniform(0.11, 0.14), 3),
        "aspect": 1.5,  # play field is 1 : 1.5 (width : height)
    }


async def new_check(session: AsyncSession, user_id: int, now: datetime) -> HumanCheck:
    check = HumanCheck(
        token=secrets.token_urlsafe(18)[:24],
        user_id=user_id,
        params=_params(random.SystemRandom()),
        expires_at=now + CHECK_TTL,
    )
    session.add(check)
    await session.flush()
    return check


def _dist(a, b, aspect: float) -> float:
    return math.hypot(a[0] - b[0], (a[1] - b[1]) * aspect)


def judge(params: dict, points: list) -> str | None:
    """None if the drag looks human and solves the task, else the reason."""
    try:
        pts = [(float(x), float(y), float(t)) for x, y, t in points]
    except (TypeError, ValueError):
        return "bad data"
    if len(pts) < 20 or len(pts) > 2000:
        return "too few points"
    aspect = float(params.get("aspect", 1.5))
    puck, goal, defender, r = params["puck"], params["goal"], params["defender"], params["r"]
    if _dist(pts[0], puck, aspect) > 0.13:
        return "did not start on the puck"
    if _dist(pts[-1], goal, aspect) > 0.12:
        return "missed the goal"
    if any(_dist(p, defender, aspect) < r * 0.85 for p in pts):
        return "went through the defender"
    duration = pts[-1][2] - pts[0][2]
    if not 350 <= duration <= 20000:
        return "inhuman duration"
    dts = [b[2] - a[2] for a, b in pairwise(pts)]
    if any(dt < 0 for dt in dts):
        return "time goes back"
    if len(set(round(dt) for dt in dts)) < 3:
        return "machine-regular events"
    speeds = []
    for a, b in pairwise(pts):
        dt = b[2] - a[2]
        if dt > 0:
            speeds.append(_dist(a, b, aspect) / dt)
    if len(speeds) < 10:
        return "too few moves"
    mean = statistics.fmean(speeds)
    if mean <= 0 or statistics.pstdev(speeds) / mean < 0.25:
        return "constant speed"
    # a finger wobbles: the path is not made of perfectly straight segments
    turns = 0
    for a, b, c in zip(pts, pts[1:], pts[2:], strict=False):
        cross = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
        turns += abs(cross) > 1e-7
    if turns < len(pts) * 0.15:
        return "straight segments"
    return None


async def verify(
    session: AsyncSession, token: str, tg_id: int, points: list, now: datetime
) -> tuple[bool, str, User | None]:
    check = await session.scalar(
        select(HumanCheck).where(HumanCheck.token == token).with_for_update()
    )
    if check is None:
        return False, "Проверка не найдена — запроси новую в боте.", None
    user = await session.get(User, check.user_id)
    if user is None or user.tg_id != tg_id:
        return False, "Эта проверка выдана другому игроку.", None
    until = blocked_until(user, now)
    if until is not None:
        return False, block_text(until), user
    if check.passed_at is not None:
        return True, "Уже пройдено.", user
    if check.expires_at < now or check.attempts >= MAX_ATTEMPTS:
        return False, "Проверка устарела — нажми «Найти соперника», бот выдаст новую.", user
    check.attempts += 1
    reason = judge(check.params, points)
    if reason is not None:
        user.check_fails = (user.check_fails or 0) + 1
        if user.check_fails >= FAIL_LIMIT:
            user.check_fails = 0
            user.match_block_until = now + BLOCK
            check.expires_at = now  # this check is over
            await session.flush()
            return False, block_text(user.match_block_until), user
        await session.flush()
        left = FAIL_LIMIT - user.check_fails
        return (
            False,
            "Не получилось, попробуй ещё раз: проведи шайбу мимо защитника в ворота. "
            f"До блокировки матчей осталось попыток: {left}.",
            user,
        )
    check.passed_at = now
    user.check_passed_at = now
    user.check_fails = 0
    await session.flush()
    return True, "Готово! Можно играть.", user


async def live_check(session: AsyncSession, user_id: int, now: datetime) -> HumanCheck | None:
    return await session.scalar(
        select(HumanCheck)
        .where(
            HumanCheck.user_id == user_id,
            HumanCheck.passed_at.is_(None),
            HumanCheck.expires_at > now,
            HumanCheck.attempts < MAX_ATTEMPTS,
        )
        .order_by(HumanCheck.created_at.desc())
        .limit(1)
    )


async def suspects(session: AsyncSession, limit: int = 20) -> list[User]:
    return list(
        (
            await session.scalars(
                select(User)
                .where(User.check_required_at.is_not(None), User.is_bot.is_(False))
                .order_by(User.check_required_at.desc())
                .limit(limit)
            )
        ).all()
    )
