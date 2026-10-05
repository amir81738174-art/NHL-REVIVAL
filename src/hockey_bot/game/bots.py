"""Fill-in opponents: when nobody else is searching, a bot player takes the match.

Bots are ordinary rows in `users` with `is_bot = true` and a negative tg_id, so the match,
board and history code works unchanged. They own no cards: every match gets a fresh line
built from catalog cards close to the strength of the human's line. Bots never receive
rewards, never appear in ratings, Team of the Week, events or broadcasts.
"""

from __future__ import annotations

import hashlib
import random
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import CardTemplate, Match, User, UserCard
from hockey_bot.game.cards import _owned, get_lineup, to_sim_lineup
from hockey_bot.game.matches import Timing, create_match
from hockey_bot.sim.types import SLOTS, Lineup, Tactic

BOT_TG_BASE = -7_000_000_000  # bot tg_id = BOT_TG_BASE - n (real Telegram ids are positive)
BOSS_TG_BASE = BOT_TG_BASE - 1000  # event bosses: never picked as ordinary opponents

# Nicknames that look like real Telegram players.
NAMES = (
    "Артём",
    "Даня",
    "Kirill",
    "Макс К.",
    "Egor_17",
    "Никита",
    "Ilya",
    "Саня",
    "Dima K",
    "Влад",
    "Тимур",
    "Lev",
    "Матвей",
    "Arseniy",
    "Гоша",
    "Рома",
    "Denis",
    "Миша",
    "Ваня 88",
    "Stepan",
    "Захар",
    "Alex",
    "Костя",
    "Глеб",
    "Fedor",
    "Сергей",
    "Mark",
    "Богдан",
    "Андрей",
    "Yaroslav",
    "Паша",
    "Олег",
    "Timofey",
    "Игорь",
    "Женя",
    "Vova",
    "Слава",
    "Nikolay",
    "Рустам",
    "Danil",
    "Эмиль",
    "Леша",
    "Kostya_hc",
    "Ринат",
    "Platon",
    "Вадим",
    "Max",
    "Антон",
    "Семён",
    "Gleb.",
    "Данияр",
    "Ярик",
    "Arthur",
    "Савва",
    "Миро",
    "Lesha",
    "Тёма",
    "Nikitos",
    "Руслан",
    "Кирюха",
    "Edik",
    "Демид",
    "Ваня",
    "hockeyboy",
    "Tolya",
    "Дамир",
    "Филя",
    "Sanya",
    "Vitya",
    "Илюха",
    "Матвей К",
    "Nazar",
    "Елисей",
    "Stas",
    "Гриша",
    "Dan",
    "Лёва",
    "Ерлан",
)

# Rock-paper-scissors: the tactic that beats the key.
COUNTER = {
    Tactic.BALANCE: Tactic.PRESSURE,
    Tactic.DEFENSE: Tactic.BALANCE,
    Tactic.PRESSURE: Tactic.DEFENSE,
}


def wait_seconds(user_id: int, joined_at: datetime, base: float) -> float:
    """How long this search waits before a bot joins: base … base+12 s, stable per search."""
    digest = hashlib.sha256(f"{user_id}:{joined_at.isoformat()}".encode()).digest()
    return base + digest[0] / 255 * 12


async def ensure_pool(session: AsyncSession) -> None:
    """Create the bot accounts once (idempotent)."""
    have = set((await session.scalars(select(User.tg_id).where(User.is_bot.is_(True)))).all())
    for n, name in enumerate(NAMES):
        tg_id = BOT_TG_BASE - n
        if tg_id in have:
            continue
        session.add(
            User(
                tg_id=tg_id,
                display_name=name,
                side="NHL" if n % 2 else "KHL",
                is_bot=True,
                coins=0,
            )
        )
    await session.flush()


async def pick_bot(session: AsyncSession, human_id: int, now: datetime, rng: random.Random) -> User:
    """A bot the human has not met in the last day (falls back to the least recent one)."""
    await ensure_pool(session)
    bots = list(
        (
            await session.scalars(
                select(User).where(User.is_bot.is_(True), User.tg_id > BOSS_TG_BASE)
            )
        ).all()
    )
    since = now - timedelta(days=1)
    rows = (
        await session.execute(
            select(Match.home_user_id, Match.away_user_id).where(
                (Match.home_user_id == human_id) | (Match.away_user_id == human_id),
                Match.created_at >= since,
            )
        )
    ).all()
    met = {uid for row in rows for uid in row}
    fresh = [b for b in bots if b.id not in met]
    return rng.choice(fresh or bots)


def target_ovr(avg_ovr: float, matches_played: int, rng: random.Random) -> float:
    """Bot line strength: a little weaker for newcomers, about equal afterwards."""
    if matches_played < 5:
        shift = rng.uniform(-4, -1.5)
    elif matches_played < 20:
        shift = rng.uniform(-2.5, 0.5)
    else:
        shift = rng.uniform(-1.5, 1.5)
    return avg_ovr + shift


def _fits(slot: str, position: str) -> bool:
    if slot == "G":
        return position == "G"
    if slot in ("LD", "RD"):
        return position in (slot, "D")
    return position == slot


async def build_lineup(
    session: AsyncSession, human_id: int, matches_played: int, side: str, rng: random.Random
) -> Lineup:
    human = to_sim_lineup(await get_lineup(session, human_id))
    avg = sum(p.ovr for p in human.players) / len(human.players)
    target = target_ovr(avg, matches_played, rng)
    templates = list(
        (
            await session.scalars(
                select(CardTemplate).where(
                    CardTemplate.enabled.is_(True),
                    CardTemplate.collection.in_(("default", "first_line")),
                )
            )
        ).all()
    )
    own_league = [t for t in templates if t.league == side]
    picked: dict = {}
    used: set[str] = set()
    for n, slot in enumerate(SLOTS):
        pool = [t for t in own_league if _fits(slot, t.position) and t.id not in used] or [
            t for t in templates if _fits(slot, t.position) and t.id not in used
        ]
        aim = target + rng.uniform(-2.5, 2.5)
        pool.sort(key=lambda t: abs(t.base_ovr - aim) + rng.random())
        tpl = pool[0]
        used.add(tpl.id)
        level = max(0, min(5, round(aim - tpl.base_ovr))) if aim > tpl.base_ovr else 0
        card = UserCard(id=-(n + 1), template_id=tpl.id, level=level, source="bot")
        picked[slot] = _owned(card, tpl)
    return to_sim_lineup(picked)


def pick_tactic(
    rng: random.Random, opponent_last: Tactic | None, own_last: Tactic | None
) -> Tactic:
    """Human-like: often counters the opponent's last tactic, sometimes repeats its own."""
    roll = rng.random()
    if opponent_last is not None and roll < 0.38:
        return COUNTER[opponent_last]
    if own_last is not None and roll < 0.55:
        return own_last
    return rng.choice((Tactic.PRESSURE, Tactic.BALANCE, Tactic.BALANCE, Tactic.DEFENSE))


def think_seconds(rng: random.Random) -> float:
    """Delay before the bot 'answers' after the human picked a tactic."""
    return rng.uniform(1.2, 4.5)


async def start_match(
    session: AsyncSession, human_id: int, timing: Timing, now: datetime, rng: random.Random
) -> Match:
    """A ranked match of the human against a bot with a fitting line."""
    human = await session.get(User, human_id)
    if human is None or human.side is None:
        raise ValueError("human player is not ready")
    bot = await pick_bot(session, human_id, now, rng)
    bot.side = rng.choice(("NHL", "KHL"))
    bot.rating = max(0, human.rating + rng.randint(-45, 45))
    lineup = await build_lineup(session, human_id, human.matches_played, bot.side, rng)
    home, away = (human_id, bot.id) if rng.random() < 0.5 else (bot.id, human_id)
    return await create_match(session, home, away, "ranked", timing, now, lineups={bot.id: lineup})


async def ensure_boss(session: AsyncSession, name: str) -> User:
    """An event boss account (one per boss name, idempotent)."""
    n = int.from_bytes(hashlib.sha256(name.encode()).digest()[:2], "big")
    tg_id = BOSS_TG_BASE - 1 - n
    user = await session.scalar(select(User).where(User.tg_id == tg_id))
    if user is None:
        user = User(tg_id=tg_id, display_name=name, side="NHL", is_bot=True, coins=0)
        session.add(user)
        await session.flush()
    return user


async def fixed_lineup(session: AsyncSession, target: float, rng: random.Random) -> Lineup:
    """A boss line around a fixed strength (cards near `target`, upgraded up to +5)."""
    templates = list(
        (
            await session.scalars(
                select(CardTemplate).where(
                    CardTemplate.enabled.is_(True),
                    CardTemplate.collection.in_(("default", "first_line")),
                )
            )
        ).all()
    )
    picked: dict = {}
    used: set[str] = set()
    for n, slot in enumerate(SLOTS):
        pool = [t for t in templates if _fits(slot, t.position) and t.id not in used]
        aim = target + rng.uniform(-1.0, 1.0)
        pool.sort(
            key=lambda t: (abs(min(t.base_ovr + 5, max(t.base_ovr, aim)) - aim), rng.random())
        )
        tpl = pool[0]
        used.add(tpl.id)
        level = max(0, min(5, round(aim - tpl.base_ovr)))
        card = UserCard(id=-(n + 1), template_id=tpl.id, level=level, source="boss")
        picked[slot] = _owned(card, tpl)
    return to_sim_lineup(picked)
