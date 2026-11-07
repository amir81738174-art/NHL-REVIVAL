"""Event «Neon Coast: Большой куш» (economy.NEON_*): a week of the wanted level.

Rewarded ranked and tournament matches (`on_match`, from rewards.finalize_match, inside the
paid-once block) move the player's stars and «грязный» cash: a win adds NEON_WIN_CASH[stars] and a
star (a bot lifts them to NEON_BOT_MAX_STARS at most), a loss with NEON_ARREST_STARS or more is an
arrest (half the unlaundered cash burns), a smaller loss resets the stars. «Отмыть» (`launder`)
moves the cash to `clean` (the shop) and `laundered` (the top and the shared goal), the stars
go to 0. Three daily contracts, one match each, pay clean cash at once and count for the Mission
Map card. Nothing is random: every result follows the player's own matches. Every payout is
keyed (grant_once «neon:…», the coin ledger, pack sources), so a repeated press or a retried
transaction never pays twice. `finish` launders what is left, pays the top once and closes.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy import update as sql_update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import AppSetting, Match, NeonPlayer, RewardGrant, User
from hockey_bot.game import economy
from hockey_bot.game.errors import AlreadyDone, Forbidden, GameError, NotFound
from hockey_bot.game.ledger import grant_once, lock_user

START = datetime.fromisoformat(economy.NEON_START)
END = datetime.fromisoformat(economy.NEON_END)
CLOSE = END + timedelta(hours=economy.NEON_SHOP_GRACE_HOURS)
MSK = timedelta(hours=economy.DAILY_RESET_UTC_OFFSET_HOURS)
CODES = tuple(economy.NEON_CONTRACTS)


def is_active(now: datetime) -> bool:
    """Matches bring cash, contracts count."""
    return START <= now < END


def is_open(now: datetime) -> bool:
    """The screen, laundering, the shop and the goals: until a day after the end."""
    return START <= now < CLOSE


def msk_day(now: datetime) -> date:
    return (now + MSK).date()


def contracts_of(day: date) -> tuple[str, ...]:
    """The day's contracts: the list rotates by the date, the same for everyone."""
    first = (day - msk_day(START)).days * economy.NEON_CONTRACTS_PER_DAY
    return tuple(CODES[(first + i) % len(CODES)] for i in range(economy.NEON_CONTRACTS_PER_DAY))


def contract_done(code: str, *, won: bool, vs_bot: bool, score: int, against: int, decided: str):
    """Does one match do this contract?"""
    return {
        "win_pvp": won and not vs_bot,
        "shutout": won and against == 0,
        "big_win": won and score - against >= 3,
        "goals5": score >= 5,
        "ot_win": won and decided in ("OT", "SO"),
        "any_win": won,
    }[code]


def stars_line(stars: int) -> str:
    return "★" * stars + "☆" * (economy.NEON_MAX_STARS - stars)


async def player(session: AsyncSession, user_id: int, lock: bool = False) -> NeonPlayer | None:
    return await session.get(NeonPlayer, user_id, with_for_update=lock)


async def _row(session: AsyncSession, user_id: int, now: datetime) -> NeonPlayer:
    """The player's row, made on the first match of the event (the caller holds his user lock)."""
    await session.execute(
        insert(NeonPlayer)
        .values(user_id=user_id, reached_at=now)
        .on_conflict_do_nothing(index_elements=["user_id"])
    )
    return await session.get(NeonPlayer, user_id, with_for_update=True, populate_existing=True)


# --- matches ---------------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class MatchResult:
    cash: int  # dirty cash added by the win
    stars: int  # stars after the match
    arrested: int  # cash burnt by an arrest (0 if none)
    contracts: list[str]  # titles of contracts done by this match
    contract_cash: int  # clean cash for them

    def to_dict(self) -> dict:
        return {
            "cash": self.cash,
            "stars": self.stars,
            "arrested": self.arrested,
            "contracts": self.contracts,
            "contract_cash": self.contract_cash,
        }


async def on_match(
    session: AsyncSession,
    user: User,
    match: Match,
    *,
    won: bool,
    vs_bot: bool,
    score: int,
    against: int,
    decided: str,
    now: datetime,
) -> MatchResult | None:
    """A rewarded ranked/tournament match of one player (the caller holds his row lock and pays
    the match once). Returns what happened, or None outside the event."""
    if user.is_bot or not is_active(now) or match.mode not in ("ranked", "tournament"):
        return None
    if not await grant_once(session, user.id, f"neon:match:{match.id}"):
        return None
    p = await _row(session, user.id, now)
    cash = arrested = 0
    if won:
        cash = economy.NEON_WIN_CASH[p.stars]
        cap = economy.NEON_BOT_MAX_STARS if vs_bot else economy.NEON_MAX_STARS
        p.dirty += cash
        p.stars = max(p.stars, min(cap, p.stars + 1))
    elif p.stars >= economy.NEON_ARREST_STARS:
        arrested = int(p.dirty * economy.NEON_ARREST_SHARE)
        p.dirty -= arrested
        p.stars = 0
        p.arrests += 1
    else:
        p.stars = 0
    day = msk_day(now)
    if p.contracts_day != day:
        p.contracts_day, p.contracts_done = day, []
    done = list(p.contracts_done or [])
    titles = []
    for code in contracts_of(day):
        if code in done:
            continue
        if contract_done(
            code, won=won, vs_bot=vs_bot, score=score, against=against, decided=decided
        ):
            done.append(code)
            titles.append(economy.NEON_CONTRACTS[code])
    paid = len(titles) * economy.NEON_CONTRACT_CASH
    if titles:
        p.contracts_done = done
        p.contracts_total += len(titles)
        p.clean += paid
        p.laundered += paid
        p.reached_at = now
    await session.flush()
    if titles:
        await latch_goals(session, now)
    return MatchResult(cash, p.stars, arrested, titles, paid)


# --- laundering ------------------------------------------------------------------------------
async def launder(session: AsyncSession, user: User, now: datetime) -> int:
    """Move the dirty cash to the clean balance, stars to 0. Returns the cash laundered."""
    if not is_active(now):
        raise Forbidden("Отмывать можно, пока идёт ивент.")
    await lock_user(session, user.id)
    p = await player(session, user.id, lock=True)
    if p is None or p.dirty <= 0:
        raise AlreadyDone("Отмывать нечего: сначала выиграйте матч.")
    cash = p.dirty
    p.dirty, p.stars = 0, 0
    p.clean += cash
    p.laundered += cash
    p.reached_at = now
    await session.flush()
    await latch_goals(session, now)
    return cash


# --- rewards ---------------------------------------------------------------------------------
async def _give(session: AsyncSession, user: User, kind: str, value: object, key: str):
    """One reward under key, through the giver of «Элита» (coin packs, line XP, templates)."""
    from hockey_bot.game import elite

    return await elite._give(session, user, kind, value, key)


async def claim_map(session: AsyncSession, user: User, now: datetime):
    """The Mission Map card for NEON_MAP_CONTRACTS contracts, once."""
    if not is_open(now):
        raise Forbidden("Ивент закончился.")
    await lock_user(session, user.id)
    p = await player(session, user.id)
    if p is None or p.contracts_total < economy.NEON_MAP_CONTRACTS:
        raise Forbidden(f"Нужно выполнить {economy.NEON_MAP_CONTRACTS} контрактов.")
    got = await _give(session, user, "template", economy.NEON_MAP_CARD, "neon:map")
    if got is None:
        raise AlreadyDone("Карта уже получена.")
    return got


# --- the shop --------------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class Good:
    code: str
    title: str
    price: int
    limit: int
    bought: int

    @property
    def left(self) -> int:
        return max(0, self.limit - self.bought)


async def _bought(session: AsyncSession, user_id: int) -> dict[str, int]:
    keys = await session.scalars(
        select(RewardGrant.source_key).where(
            RewardGrant.user_id == user_id, RewardGrant.source_key.like("neon:shop:%")
        )
    )
    out: dict[str, int] = {}
    for key in keys.all():
        code = key.split(":")[2]
        out[code] = out.get(code, 0) + 1
    return out


async def goods(session: AsyncSession, user_id: int) -> list[Good]:
    bought = await _bought(session, user_id)
    return [
        Good(code, title, price, limit, bought.get(code, 0))
        for code, (title, price, limit, _k, _v) in economy.NEON_SHOP.items()
    ]


async def buy(session: AsyncSession, user: User, code: str, now: datetime):
    """Buy a good for clean cash. Returns the reward text."""
    if not is_open(now):
        raise Forbidden("Магазин Neon Coast закрыт.")
    if code not in economy.NEON_SHOP:
        raise NotFound("Такого товара нет.")
    title, price, limit, kind, value = economy.NEON_SHOP[code]
    await lock_user(session, user.id)
    p = await player(session, user.id, lock=True)
    n = (await _bought(session, user.id)).get(code, 0) + 1
    if n > limit:
        raise GameError(f"Лимит этого товара: {limit}.")
    have = p.clean if p else 0
    if have < price:
        raise GameError(f"Не хватает чистого кэша: нужно {price}, у вас {have}.")
    if not await grant_once(session, user.id, f"neon:shop:{code}:{n}", {"price": price}):
        raise AlreadyDone("Эта покупка уже сделана.")
    p.clean -= price
    got = await _give(session, user, kind, value, f"neon:got:{code}:{n}")
    if got is None:  # cannot happen with a fresh key; the transaction rolls the price back
        raise AlreadyDone("Эта покупка уже сделана.")
    return got


# --- the shared goal -------------------------------------------------------------------------
async def total(session: AsyncSession) -> int:
    n = await session.scalar(
        select(func.coalesce(func.sum(NeonPlayer.laundered), 0))
        .select_from(NeonPlayer)
        .join(User, User.id == NeonPlayer.user_id)
        .where(User.is_bot.is_(False), User.is_banned.is_(False))
    )
    return int(n or 0)


async def reached_goals(session: AsyncSession) -> set[int]:
    keys = await session.scalars(select(AppSetting.key).where(AppSetting.key.like("neon:goal:%")))
    return {int(k.rsplit(":", 1)[1]) for k in keys.all()}


async def latch_goals(session: AsyncSession, now: datetime) -> list[int]:
    """Latch the goals the server's laundered cash reached (never back). Returns new ones."""
    if not is_active(now):
        return []
    have = await total(session)
    new = []
    for need, *_ in economy.NEON_GOALS:
        if have < need:
            break
        done = await session.execute(
            insert(AppSetting)
            .values(key=f"neon:goal:{need}", value={"at": now.isoformat(), "total": have})
            .on_conflict_do_nothing(index_elements=["key"])
            .returning(AppSetting.key)
        )
        if done.first() is not None:
            new.append(need)
    if new:
        from hockey_bot.game import notices

        ids = await session.scalars(
            select(NeonPlayer.user_id).where(NeonPlayer.laundered >= economy.NEON_MIN_LAUNDERED)
        )
        for uid in ids.all():
            await notices.push(session, uid, "neon_goal", goals=new)
    return new


async def claimed_goals(session: AsyncSession, user_id: int) -> set[int]:
    keys = await session.scalars(
        select(RewardGrant.source_key).where(
            RewardGrant.user_id == user_id, RewardGrant.source_key.like("neon:goal:%")
        )
    )
    return {int(k.split(":")[2]) for k in keys.all() if k.split(":")[2].isdigit()}


async def claim_goal(session: AsyncSession, user: User, need: int, now: datetime):
    """Take the reward of a reached shared goal: only a participant (NEON_MIN_LAUNDERED)."""
    if not is_open(now):
        raise Forbidden("Ивент закончился.")
    goal = next((g for g in economy.NEON_GOALS if g[0] == need), None)
    if goal is None:
        raise NotFound("Такой цели нет.")
    await lock_user(session, user.id)
    p = await player(session, user.id)
    if p is None or p.laundered < economy.NEON_MIN_LAUNDERED:
        raise Forbidden(
            f"Награды общей цели — тем, кто отмыл от {economy.NEON_MIN_LAUNDERED} кэша за ивент."
        )
    if need not in await reached_goals(session):
        raise Forbidden(f"Цель ещё не взята: нужно {need} кэша на сервере.")
    _, kind, value, _title = goal
    if not await grant_once(session, user.id, f"neon:goal:{need}"):
        raise AlreadyDone("Награда уже получена.")
    got = await _give(session, user, kind, value, f"neon:goalgot:{need}")
    if got is None:
        raise AlreadyDone("Награда уже получена.")
    return got


# --- the top ---------------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class Place:
    place: int
    user_id: int
    name: str
    laundered: int


def _people():
    return (
        select(NeonPlayer, User)
        .join(User, User.id == NeonPlayer.user_id)
        .where(NeonPlayer.laundered > 0, User.is_bot.is_(False), User.is_banned.is_(False))
    )


async def top(session: AsyncSession, limit: int = economy.NEON_TOP_SIZE) -> list[Place]:
    rows = (
        await session.execute(
            _people()
            .order_by(NeonPlayer.laundered.desc(), NeonPlayer.reached_at, NeonPlayer.user_id)
            .limit(limit)
        )
    ).all()
    return [Place(i, u.id, u.display_name, p.laundered) for i, (p, u) in enumerate(rows, start=1)]


async def place_of(session: AsyncSession, user_id: int) -> int | None:
    mine = await player(session, user_id)
    if mine is None or mine.laundered <= 0:
        return None
    ahead = await session.scalar(
        select(func.count())
        .select_from(NeonPlayer)
        .join(User, User.id == NeonPlayer.user_id)
        .where(
            User.is_bot.is_(False),
            User.is_banned.is_(False),
            (NeonPlayer.laundered > mine.laundered)
            | (
                (NeonPlayer.laundered == mine.laundered) & (NeonPlayer.reached_at < mine.reached_at)
            ),
        )
    )
    return int(ahead or 0) + 1


def top_reward(place: int) -> tuple[str, object, str] | None:
    if place > economy.NEON_TOP_SIZE:
        return None
    return economy.NEON_TOP[max(p for p in economy.NEON_TOP if p <= place)]


async def finish(session: AsyncSession, now: datetime) -> list[Place] | None:
    """After the end, once: launder what is left (nobody loses a running streak), pay the top."""
    if now < END:
        return None
    done = await session.execute(
        insert(AppSetting)
        .values(key="neon:finished", value={"at": now.isoformat()})
        .on_conflict_do_nothing(index_elements=["key"])
        .returning(AppSetting.key)
    )
    if done.first() is None:
        return None
    await session.execute(
        sql_update(NeonPlayer)
        .where(NeonPlayer.dirty > 0)
        .values(
            clean=NeonPlayer.clean + NeonPlayer.dirty,
            laundered=NeonPlayer.laundered + NeonPlayer.dirty,
            dirty=0,
            stars=0,
        )
    )
    from hockey_bot.game import notices

    winners = await top(session)
    for p in winners:
        kind, value, title = top_reward(p.place)
        user = await session.get(User, p.user_id)
        await _give(session, user, kind, value, f"neon:top:{p.place}")
        await notices.push(
            session, p.user_id, "neon_top", place=p.place, cash=p.laundered, prize=title
        )
    return winners
