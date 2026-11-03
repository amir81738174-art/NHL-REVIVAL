"""Event «Элита FACEOFF» (economy.ELITE_*): 72 hours of the pink avatar of the community.

A player joins with a pink Telegram avatar: the bot layer downloads the avatar and passes the
verdict of `pink_share` here (no network in game/). The first pink check during the event adds
him to `elite_members` and gives the start card once. 🩷 come from matches (`on_match`, from
rewards.finalize_match) and the daily «Отметиться» (`daily`, a fresh check). The balance buys
goods of `economy.ELITE_SHOP`; `earned` (never spent) is the top. Shared goals
(`economy.ELITE_GOALS`) count the players whose last check was pink; a reached goal is latched in
AppSetting and every elite player takes its reward on the screen. Every claim and purchase needs a
pink check not older than CHECK_FRESH: a player who took the avatar off cannot spend or claim.
Every grant is keyed (grant_once «elite:…», coin ledger, pack source), so a repeated press or a
retried transaction never pays twice.
"""

from __future__ import annotations

import colorsys
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from io import BytesIO

from sqlalchemy import func, select
from sqlalchemy import update as sql_update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import (
    AppSetting,
    EliteMember,
    LineupSlot,
    Match,
    RewardGrant,
    User,
    UserCard,
)
from hockey_bot.game import economy
from hockey_bot.game.errors import AlreadyDone, Forbidden, GameError, NotFound
from hockey_bot.game.ledger import grant_once, lock_user

START = datetime.fromisoformat(economy.ELITE_START)
END = datetime.fromisoformat(economy.ELITE_END)
CLOSE = END + timedelta(hours=economy.ELITE_SHOP_GRACE_HOURS)
MSK = timedelta(hours=economy.DAILY_RESET_UTC_OFFSET_HOURS)
CHECK_FRESH = timedelta(minutes=10)  # a pink check this recent is enough for a claim


def is_active(now: datetime) -> bool:
    """Joining and earning 🩷."""
    return START <= now < END


def is_open(now: datetime) -> bool:
    """The screen, the shop and the goals: until a day after the end."""
    return START <= now < CLOSE


def msk_day(now: datetime) -> date:
    return (now + MSK).date()


# --- The avatar -----------------------------------------------------------------------------
def _is_pink(r: int, g: int, b: int) -> bool:
    """Pink, pastel rose, hot pink, magenta and fuchsia — not red and not skin.

    Hue 285°–359°, not grey (saturation ≥ 0.07), not dark (value ≥ 0.4). From 345° on the hue is
    red's neighbour: only a pale one (saturation ≤ 0.6) is pink, a deep crimson is red. Hues of
    0°–30° are skin and red, never pink. Calibrated on the community avatar (≈20 % pink) and 50+
    headshots and posters of the bot (at most ≈9 %)."""
    h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
    h *= 360
    if not 285 <= h < 359.5 or s < 0.07 or v < 0.4:
        return False
    return h < 345 or s <= 0.6


def pink_share(data: bytes) -> float:
    """Share of pink pixels of a picture (0..1). Pure: the bot layer downloads the avatar."""
    from PIL import Image

    with Image.open(BytesIO(data)) as src:
        rgba = src.convert("RGBA")
        flat = Image.new("RGBA", rgba.size, (255, 255, 255, 255))  # transparency counts as white
        flat.alpha_composite(rgba)
        small = flat.convert("RGB").resize((48, 48))
        pixels = list(small.get_flattened_data())
    return sum(1 for p in pixels if _is_pink(*p)) / len(pixels)


def is_pink(data: bytes) -> bool:
    return pink_share(data) >= economy.ELITE_PINK_SHARE


# --- Members --------------------------------------------------------------------------------
async def member(session: AsyncSession, user_id: int) -> EliteMember | None:
    return await session.get(EliteMember, user_id)


def fresh(m: EliteMember | None, now: datetime) -> bool:
    """A pink check recent enough for a claim or a purchase."""
    return m is not None and m.pink and now - m.checked_at < CHECK_FRESH


async def count(session: AsyncSession) -> int:
    """Players of the elite: their last avatar check was pink."""
    n = await session.scalar(
        select(func.count())
        .select_from(EliteMember)
        .join(User, User.id == EliteMember.user_id)
        .where(EliteMember.pink.is_(True), User.is_bot.is_(False), User.is_banned.is_(False))
    )
    return int(n or 0)


@dataclass(frozen=True, slots=True)
class Checked:
    pink: bool
    joined: bool  # the first pink check: the start card was given
    card: str | None  # the start card text
    goals: list[int]  # goals newly reached by this check


async def check(session: AsyncSession, user: User, pink: bool, now: datetime) -> Checked:
    """Record an avatar check. The first pink one during the event joins the elite."""
    if not is_open(now):
        raise Forbidden("Ивент «Элита FACEOFF» сейчас не идёт.")
    await lock_user(session, user.id)
    m = await member(session, user.id)
    if m is None:
        if not pink:
            return Checked(False, False, None, [])
        if not is_active(now):
            raise Forbidden("Вступить в элиту можно было до конца ивента.")
        session.add(EliteMember(user_id=user.id, pink=True, joined_at=now, checked_at=now))
        await session.flush()
        card = await _give(session, user, "template", economy.ELITE_START_CARD, "elite:join")
        return Checked(True, True, card, await latch_goals(session, now))
    m.pink, m.checked_at = pink, now
    await session.flush()
    return Checked(pink, False, None, await latch_goals(session, now) if pink else [])


async def confirm(session: AsyncSession, user: User, now: datetime) -> Checked:
    """An admin's confirmation of a pink avatar the bot could not read (hidden by privacy)."""
    return await check(session, user, True, now)


# --- 🩷 ---------------------------------------------------------------------------------------
async def add(session: AsyncSession, user_id: int, hearts: int, key: str, now: datetime) -> bool:
    """Give 🩷 once per key to a pink member while the event runs."""
    if not is_active(now) or hearts <= 0:
        return False
    m = await member(session, user_id)
    if m is None or not m.pink:
        return False
    if not await grant_once(session, user_id, key, {"hearts": hearts}):
        return False
    await session.execute(
        sql_update(EliteMember)
        .where(EliteMember.user_id == user_id)
        .values(
            hearts=EliteMember.hearts + hearts,
            earned=EliteMember.earned + hearts,
            reached_at=now,
        )
    )
    return True


def match_hearts(won: bool, vs_bot: bool) -> int:
    if vs_bot:
        return economy.ELITE_HEARTS_BOT
    return economy.ELITE_HEARTS_PVP_WIN if won else economy.ELITE_HEARTS_PVP_LOSS


async def on_match(
    session: AsyncSession, user: User, match: Match, *, won: bool, vs_bot: bool, now: datetime
) -> int:
    """Called from rewards.finalize_match for a rewarded match of one player."""
    if user.is_bot or match.mode in ("friendly", "trick"):
        return 0
    got = match_hearts(won, vs_bot or match.mode == "boss")
    return got if await add(session, user.id, got, f"elite:match:{match.id}", now) else 0


async def daily(session: AsyncSession, user: User, now: datetime) -> int:
    """«Отметиться»: +ELITE_HEARTS_DAILY once a Moscow day, with a fresh pink check."""
    if not is_active(now):
        raise Forbidden("Отмечаться можно, пока идёт ивент.")
    m = await member(session, user.id)
    if not fresh(m, now):
        raise Forbidden("Нужна розовая ава: проверьте её ещё раз.")
    day = msk_day(now)
    if m.daily_on == day:
        raise AlreadyDone("Сегодня вы уже отметились.")
    if not await add(session, user.id, economy.ELITE_HEARTS_DAILY, f"elite:daily:{day}", now):
        raise AlreadyDone("Сегодня вы уже отметились.")
    m.daily_on = day
    await session.flush()
    return economy.ELITE_HEARTS_DAILY


# --- Rewards ----------------------------------------------------------------------------------
async def _give(session: AsyncSession, user: User, kind: str, value: object, key: str):
    """Give one reward under key. Returns its text, or coinpacks.Opened for a pack with chances,
    or None if it was given before."""
    if kind == "coin_pack":
        from hockey_bot.game import coinpacks

        return await coinpacks.open_pack(
            session, user.id, str(value), f"{user.id}:{key}", free=True
        )
    if kind == "lineup_xp":
        if not await grant_once(session, user.id, key):
            return None
        ids = select(LineupSlot.user_card_id).where(LineupSlot.user_id == user.id)
        await session.execute(
            sql_update(UserCard)
            .where(UserCard.user_id == user.id, UserCard.id.in_(ids))
            .values(xp=UserCard.xp + int(value))
        )
        return f"+{value} опыта карточкам звена"
    if kind == "theme":
        from hockey_bot.game import themes

        if not await grant_once(session, user.id, key):
            return None
        await themes.grant(session, user.id, str(value), "elite")
        return f"оформление «{themes.THEMES[str(value)][0]}» (уже включено)"
    if kind == "template":  # one exact card at level 0, once per key
        if not await grant_once(session, user.id, key):
            return None
        value = (str(value), 0)
    from hockey_bot.game import loot

    got = await loot.grant(session, user, kind, value, key)
    return got.text if got else None


# --- The shop ---------------------------------------------------------------------------------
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
            RewardGrant.user_id == user_id, RewardGrant.source_key.like("elite:shop:%")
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
        for code, (title, price, limit, _k, _v) in economy.ELITE_SHOP.items()
    ]


async def buy(session: AsyncSession, user: User, code: str, now: datetime):
    """Buy a good for 🩷 (a fresh pink check is needed). Returns what _give returns."""
    if not is_open(now):
        raise Forbidden("Лавка элиты закрыта.")
    if code not in economy.ELITE_SHOP:
        raise NotFound("Такого товара нет.")
    title, price, limit, kind, value = economy.ELITE_SHOP[code]
    await lock_user(session, user.id)  # one purchase of a player at a time
    m = await member(session, user.id)
    if not fresh(m, now):
        raise Forbidden("Лавка открыта только с розовой авой: проверьте её ещё раз.")
    n = (await _bought(session, user.id)).get(code, 0) + 1
    if n > limit:
        raise GameError(f"Лимит этого товара: {limit}.")
    key = f"elite:shop:{code}:{n}"
    paid = await session.execute(
        sql_update(EliteMember)
        .where(EliteMember.user_id == user.id, EliteMember.hearts >= price)
        .values(hearts=EliteMember.hearts - price)
    )
    if paid.rowcount != 1:
        raise GameError(f"Не хватает сердец: нужно {price}, у вас {m.hearts}.")
    if not await grant_once(session, user.id, key, {"price": price}):
        raise AlreadyDone("Эта покупка уже сделана.")
    # the reward has its own key outside «elite:shop:», so it never counts as a purchase
    got = await _give(session, user, kind, value, f"elite:got:{code}:{n}")
    if got is None:  # cannot happen with a fresh key; roll the price back with the transaction
        raise AlreadyDone("Эта покупка уже сделана.")
    return got


# --- Shared goals -----------------------------------------------------------------------------
async def reached_goals(session: AsyncSession) -> set[int]:
    keys = await session.scalars(select(AppSetting.key).where(AppSetting.key.like("elite:goal:%")))
    return {int(k.rsplit(":", 1)[1]) for k in keys.all()}


async def latch_goals(session: AsyncSession, now: datetime) -> list[int]:
    """Latch the goals reached by the current count (a goal never goes back). Returns new ones."""
    if not is_active(now):
        return []
    n = await count(session)
    new = []
    for need, *_ in economy.ELITE_GOALS:
        if n < need:
            break
        done = await session.execute(
            insert(AppSetting)
            .values(key=f"elite:goal:{need}", value={"at": now.isoformat(), "count": n})
            .on_conflict_do_nothing(index_elements=["key"])
            .returning(AppSetting.key)
        )
        if done.first() is not None:
            new.append(need)
    if new:
        from hockey_bot.game import notices

        ids = await session.scalars(select(EliteMember.user_id).where(EliteMember.pink.is_(True)))
        for uid in ids.all():
            await notices.push(session, uid, "elite_goal", goals=new)
    return new


async def claimed_goals(session: AsyncSession, user_id: int) -> set[int]:
    keys = await session.scalars(
        select(RewardGrant.source_key).where(
            RewardGrant.user_id == user_id, RewardGrant.source_key.like("elite:goal:%")
        )
    )
    out = set()
    for key in keys.all():
        part = key.split(":")[2]
        if part.isdigit():
            out.add(int(part))
    return out


async def claim_goal(session: AsyncSession, user: User, need: int, now: datetime):
    """Take the reward of a reached shared goal (a fresh pink check is needed)."""
    if not is_open(now):
        raise Forbidden("Ивент закончился.")
    goal = next((g for g in economy.ELITE_GOALS if g[0] == need), None)
    if goal is None:
        raise NotFound("Такой цели нет.")
    await lock_user(session, user.id)
    if not fresh(await member(session, user.id), now):
        raise Forbidden("Награды элиты — только с розовой авой: проверьте её ещё раз.")
    if need not in await reached_goals(session):
        raise Forbidden(f"Цель ещё не взята: нужно {need} в элите.")
    _, kind, value, _title = goal
    # the claim is recorded first (claimed_goals reads it), the reward has its own key
    if not await grant_once(session, user.id, f"elite:goal:{need}"):
        raise AlreadyDone("Награда уже получена.")
    got = await _give(session, user, kind, value, f"elite:goalgot:{need}")
    if got is None:
        raise AlreadyDone("Награда уже получена.")
    return got


# --- The top ----------------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class Place:
    place: int
    user_id: int
    name: str
    hearts: int


async def top(session: AsyncSession, limit: int = economy.ELITE_TOP_SIZE) -> list[Place]:
    rows = (
        await session.execute(
            select(EliteMember, User)
            .join(User, User.id == EliteMember.user_id)
            .where(EliteMember.earned > 0, User.is_bot.is_(False), User.is_banned.is_(False))
            .order_by(EliteMember.earned.desc(), EliteMember.reached_at, EliteMember.user_id)
            .limit(limit)
        )
    ).all()
    return [Place(i, u.id, u.display_name, m.earned) for i, (m, u) in enumerate(rows, start=1)]


async def place_of(session: AsyncSession, user_id: int) -> int | None:
    mine = await member(session, user_id)
    if mine is None or mine.earned <= 0:
        return None
    ahead = await session.scalar(
        select(func.count())
        .select_from(EliteMember)
        .join(User, User.id == EliteMember.user_id)
        .where(
            User.is_bot.is_(False),
            User.is_banned.is_(False),
            (EliteMember.earned > mine.earned)
            | ((EliteMember.earned == mine.earned) & (EliteMember.reached_at < mine.reached_at)),
        )
    )
    return int(ahead or 0) + 1


def top_reward(place: int) -> tuple[str, object, str] | None:
    if place > economy.ELITE_TOP_SIZE:
        return None
    best = max(p for p in economy.ELITE_TOP if p <= place)
    return economy.ELITE_TOP[best]


async def finish(session: AsyncSession, now: datetime) -> list[Place] | None:
    """After the end: reward the top once (None if not yet or already done)."""
    if now < END:
        return None
    done = await session.execute(
        insert(AppSetting)
        .values(key="elite:finished", value={"at": now.isoformat()})
        .on_conflict_do_nothing(index_elements=["key"])
        .returning(AppSetting.key)
    )
    if done.first() is None:
        return None
    from hockey_bot.game import notices

    winners = await top(session)
    for p in winners:
        kind, value, title = top_reward(p.place)
        user = await session.get(User, p.user_id)
        await _give(session, user, kind, value, f"elite:top:{p.place}")
        await notices.push(
            session, p.user_id, "elite_top", place=p.place, hearts=p.hearts, prize=title
        )
    return winners


@dataclass(frozen=True, slots=True)
class Stats:
    joined: int  # ever joined the elite
    pink: int  # the last check is pink (the shared count)
    earned: int  # 🩷 earned by everyone
    spent: int  # 🩷 spent in the shop
    goals: list[int]  # reached shared goals
    top: list[Place]


async def stats(session: AsyncSession) -> Stats:
    """The numbers of the event for the admins (/elite_stats)."""
    people = (
        select(EliteMember)
        .join(User, User.id == EliteMember.user_id)
        .where(User.is_bot.is_(False), User.is_banned.is_(False))
        .subquery()
    )
    row = (
        await session.execute(
            select(
                func.count(),
                func.count().filter(people.c.pink.is_(True)),
                func.coalesce(func.sum(people.c.earned), 0),
                func.coalesce(func.sum(people.c.earned - people.c.hearts), 0),
            ).select_from(people)
        )
    ).one()
    return Stats(
        int(row[0]),
        int(row[1]),
        int(row[2]),
        int(row[3]),
        sorted(await reached_goals(session)),
        await top(session, 5),
    )
