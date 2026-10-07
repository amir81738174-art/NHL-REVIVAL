"""Halloween event «Haunted Ice: Туман над ареной» (18.10–02.11).

Three acts of five days, each with its own boss. The whole server fights the act boss together:
every goal in a rewarded match deals 1 damage, a win in a boss fight 5 more. Boss HP is set at the
start of the act from the number of active players, so a small and a big audience both have a
chance. Candles (event points) fill a personal track; a free chest opens once a day. On the final
night (31.10 MSK) the Fog King comes: candles x2 and a damage leaderboard with Hellebuyck 79.

Every payout goes through grant_once / unique source keys, so repeated runs never pay twice.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select, union
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import AppSetting, EventDamage, EventPoints, Match, User
from hockey_bot.game import economy, loot
from hockey_bot.game.errors import AlreadyDone, GameError
from hockey_bot.game.ledger import grant_once

CODE = economy.HW_CODE


def _t(value: str) -> datetime:
    return datetime.fromisoformat(value)


START = _t(economy.HW_START)
END = _t(economy.HALLOWEEN_EVENT_END)
FINAL_START, FINAL_END = (_t(v) for v in economy.HW_FINAL)


@dataclass(frozen=True, slots=True)
class Act:
    number: int
    name: str
    boss: str
    starts: datetime
    ends: datetime
    ovr: int


def acts() -> list[Act]:
    out, start = [], START
    for number, name, boss, ends, ovr in economy.HW_ACTS:
        out.append(Act(number, name, boss, start, _t(ends), ovr))
        start = _t(ends)
    return out


def is_active(now: datetime) -> bool:
    return START <= now < END


def is_final(now: datetime) -> bool:
    return FINAL_START <= now < FINAL_END


def act_at(now: datetime) -> Act | None:
    return next((a for a in acts() if a.starts <= now < a.ends), None)


def boss_now(now: datetime) -> tuple[str, int, str]:
    """(boss name, team OVR, art key) for boss fights right now."""
    if is_final(now):
        return economy.HW_FINAL_BOSS, economy.HW_FINAL_OVR, economy.HW_BOSS_ART[4]
    act = act_at(now) or acts()[0]
    return act.boss, act.ovr, economy.HW_BOSS_ART[act.number]


def msk_day(now: datetime) -> str:
    return (
        (now.astimezone(UTC) + timedelta(hours=economy.DAILY_RESET_UTC_OFFSET_HOURS))
        .date()
        .isoformat()
    )


def day_start(now: datetime) -> datetime:
    shift = timedelta(hours=economy.DAILY_RESET_UTC_OFFSET_HOURS)
    local = now.astimezone(UTC) + shift
    return local.replace(hour=0, minute=0, second=0, microsecond=0) - shift


# --- shared state (app_settings) --------------------------------------------------------------


async def _get(session: AsyncSession, key: str) -> dict | None:
    row = await session.get(AppSetting, key)
    return row.value if row is not None else None


async def _put_once(session: AsyncSession, key: str, value: dict) -> dict:
    """Store the value unless another transaction already did; returns the stored one."""
    await session.execute(
        insert(AppSetting)
        .values(key=key, value=value)
        .on_conflict_do_nothing(index_elements=[AppSetting.key])
    )
    await session.flush()
    stored = await session.get(AppSetting, key, populate_existing=True)
    return stored.value if stored is not None else value


async def active_players(session: AsyncSession, since: datetime, until: datetime) -> int:
    sides = union(
        select(Match.home_user_id.label("uid")).where(
            Match.status == "finished", Match.finished_at >= since, Match.finished_at < until
        ),
        select(Match.away_user_id.label("uid")).where(
            Match.status == "finished", Match.finished_at >= since, Match.finished_at < until
        ),
    ).subquery()
    return int(
        await session.scalar(
            select(func.count())
            .select_from(sides)
            .join(User, User.id == sides.c.uid)
            .where(User.is_bot.is_(False))
        )
        or 0
    )


async def boss_hp(session: AsyncSession, act: Act) -> int:
    """Fixed once per act from players active in the 3 days before it started."""
    key = f"hw_hp_{act.number}"
    stored = await _get(session, key)
    if stored is None:
        players = await active_players(session, act.starts - timedelta(days=3), act.starts)
        hp = max(economy.HW_HP_MIN, economy.HW_HP_PER_PLAYER * players)
        stored = await _put_once(session, key, {"hp": hp, "players": players})
    return int(stored["hp"])


async def act_damage(session: AsyncSession, act: int, user_id: int | None = None) -> int:
    query = select(func.coalesce(func.sum(EventDamage.damage), 0)).where(
        EventDamage.event_code == CODE, EventDamage.act == act
    )
    if user_id is not None:
        query = query.where(EventDamage.user_id == user_id)
    return int(await session.scalar(query) or 0)


async def killed_at(session: AsyncSession, act: int) -> datetime | None:
    stored = await _get(session, f"hw_kill_{act}")
    return _t(stored["at"]) if stored else None


async def candles(session: AsyncSession, user_id: int) -> int:
    return int(
        await session.scalar(
            select(func.coalesce(func.sum(EventPoints.points), 0)).where(
                EventPoints.event_code == CODE, EventPoints.user_id == user_id
            )
        )
        or 0
    )


async def _add_candles(session: AsyncSession, user: User, points: int, source_key: str) -> bool:
    stmt = (
        insert(EventPoints)
        .values(
            event_code=CODE,
            user_id=user.id,
            side=user.side or "NHL",
            points=points,
            source_key=source_key,
        )
        .on_conflict_do_nothing(constraint="uq_event_points_source")
        .returning(EventPoints.id)
    )
    return (await session.scalar(stmt)) is not None


# --- matches ----------------------------------------------------------------------------------


def base_candles(won: bool, decided_in: str) -> int:
    if won:
        return economy.EVENT_POINTS_WIN
    return economy.EVENT_POINTS_OT_LOSS if decided_in in ("OT", "SO") else economy.EVENT_POINTS_LOSS


async def on_match(
    session: AsyncSession,
    user: User,
    match: Match,
    *,
    won: bool,
    goals: int,
    decided_in: str,
    now: datetime,
) -> dict | None:
    """Candles and boss damage for one rewarded match of one player."""
    act = act_at(now)
    if act is None or not is_active(now) or user.is_bot:
        return None
    boss = match.mode == "boss"
    mult = 1.0
    if boss:
        mult *= economy.HW_BOSS_MULT
    if is_final(now):
        mult *= economy.HW_FINAL_MULT
    kill = await killed_at(session, act.number)
    if kill is not None and now >= kill:
        mult *= economy.HW_RAGE_MULT
    points = round(base_candles(won, decided_in) * mult)
    got = await _add_candles(session, user, points, f"match:{match.id}")
    damage = goals + (economy.HW_DAMAGE_WIN if boss and won else 0)
    if damage > 0:
        await session.execute(
            insert(EventDamage)
            .values(
                event_code=CODE,
                user_id=user.id,
                act=act.number,
                damage=damage,
                final=boss and is_final(now),
                source_key=f"match:{match.id}",
            )
            .on_conflict_do_nothing(constraint="uq_event_damage_source")
        )
        await session.flush()
    killed = False
    if kill is None:
        if await act_damage(session, act.number) >= await boss_hp(session, act):
            stored = await _put_once(session, f"hw_kill_{act.number}", {"at": now.isoformat()})
            killed = stored["at"] == now.isoformat()
    return {"candles": points if got else 0, "damage": damage, "boss": boss, "killed": killed}


async def claim_track(session: AsyncSession, user: User) -> list[str]:
    have = await candles(session, user.id)
    texts = []
    for index, (need, kind, value) in enumerate(economy.HW_TRACK, 1):
        if have < need:
            break
        key = f"hw:track:{index}"
        if not await grant_once(session, user.id, key, {"candles": have}):
            continue
        reward = await loot.grant(session, user, kind, value, key)
        if reward is not None:
            texts.append(f"Хэллоуин · {need} свечей: {reward.text}")
    return texts


async def boss_fights_today(session: AsyncSession, user_id: int, now: datetime) -> int:
    return int(
        await session.scalar(
            select(func.count())
            .select_from(Match)
            .where(
                Match.mode == "boss",
                Match.created_at >= day_start(now),
                (Match.home_user_id == user_id) | (Match.away_user_id == user_id),
            )
        )
        or 0
    )


async def start_boss_match(
    session: AsyncSession, user_id: int, timing, now: datetime, rng: random.Random
) -> Match:
    from hockey_bot.game import bots, matchmaking
    from hockey_bot.game.matches import create_match

    if not is_active(now):
        raise GameError("Хэллоуинский ивент сейчас не идёт.")
    user = await session.get(User, user_id)
    if user is None or user.side is None:
        raise GameError("Сначала выберите сторону: /start")
    await matchmaking._check_ready(session, user)
    if await boss_fights_today(session, user_id, now) >= economy.HW_BOSS_FIGHTS_PER_DAY:
        raise AlreadyDone(
            f"Сегодня уже {economy.HW_BOSS_FIGHTS_PER_DAY} боёв с боссом. Новые — с 00:00 МСК."
        )
    name, ovr, _ = boss_now(now)
    boss = await bots.ensure_boss(session, name)
    lineup = await bots.fixed_lineup(session, ovr, rng)
    return await create_match(
        session, user_id, boss.id, "boss", timing, now, lineups={boss.id: lineup}
    )


# --- daily chest ------------------------------------------------------------------------------


def roll_chest(rng: random.Random) -> tuple[str, object]:
    roll = rng.random() * sum(w for w, _, _ in economy.HW_CHEST)
    for weight, kind, value in economy.HW_CHEST:
        if roll < weight:
            return kind, value
        roll -= weight
    return economy.HW_CHEST[0][1], economy.HW_CHEST[0][2]


async def chest_open_today(session: AsyncSession, user_id: int, now: datetime) -> bool:
    from hockey_bot.db.models import RewardGrant

    return (
        await session.scalar(
            select(RewardGrant.id).where(
                RewardGrant.user_id == user_id, RewardGrant.source_key == f"hw:chest:{msk_day(now)}"
            )
        )
    ) is not None


async def open_chest(
    session: AsyncSession, user: User, now: datetime, rng: random.Random | None = None
) -> str:
    if not is_active(now):
        raise GameError("Хэллоуинский ивент сейчас не идёт.")
    key = f"hw:chest:{msk_day(now)}"
    if not await grant_once(session, user.id, key):
        raise AlreadyDone("Сундук уже открыт сегодня. Следующий — с 00:00 МСК.")
    kind, value = roll_chest(rng or random.SystemRandom())
    if kind == "candles":
        await _add_candles(session, user, int(value), key)
        return f"{value} свечей"
    reward = await loot.grant(session, user, kind, value, key, rng)
    return reward.text if reward else "ничего"


# --- results ----------------------------------------------------------------------------------


async def _contributors(session: AsyncSession, act: int) -> list[tuple[int, int]]:
    rows = (
        await session.execute(
            select(EventDamage.user_id, func.sum(EventDamage.damage))
            .where(EventDamage.event_code == CODE, EventDamage.act == act)
            .group_by(EventDamage.user_id)
            .having(func.sum(EventDamage.damage) >= economy.HW_MIN_DAMAGE)
        )
    ).all()
    return [(int(u), int(d)) for u, d in rows]


async def finish(session: AsyncSession, now: datetime) -> list[tuple[int, str]]:
    """Pay finished acts and the final night once. Returns (user id, notification text)."""
    notes: list[tuple[int, str]] = []
    for act in acts():
        if now < act.ends or await _get(session, f"hw_done_{act.number}"):
            continue
        hp = await boss_hp(session, act)
        total = await act_damage(session, act.number)
        killed = total >= hp
        cards = economy.HW_ACT_CARDS[act.number][0 if killed else 1]
        verdict = "повержен" if killed else "ушёл в туман"
        for user_id, dealt in await _contributors(session, act.number):
            key = f"hw:act{act.number}"
            if not await grant_once(session, user_id, key, {"damage": dealt, "killed": killed}):
                continue
            user = await session.get(User, user_id)
            for i in range(cards):
                await loot.grant(session, user, "pack", "single", f"{key}:{i}")
            notes.append(
                (
                    user_id,
                    f"Акт {act.number} «{act.name}» завершён: {act.boss} {verdict} "
                    f"({total}/{hp}). Ваш урон {dealt}. Награда: {cards} карточек по одной "
                    "— откройте в «Паки».",
                )
            )
        await _put_once(session, f"hw_done_{act.number}", {"at": now.isoformat(), "killed": killed})
    if now >= FINAL_END and not await _get(session, "hw_done_final"):
        notes += await _finish_final(session)
        await _put_once(session, "hw_done_final", {"at": now.isoformat()})
    return notes


async def final_ranking(session: AsyncSession, limit: int | None = None) -> list[tuple[int, int]]:
    query = (
        select(EventDamage.user_id, func.sum(EventDamage.damage).label("d"))
        .where(EventDamage.event_code == CODE, EventDamage.final.is_(True))
        .group_by(EventDamage.user_id)
        .order_by(func.sum(EventDamage.damage).desc(), func.min(EventDamage.id))
    )
    if limit:
        query = query.limit(limit)
    return [(int(u), int(d)) for u, d in (await session.execute(query)).all()]


async def act_ranking(session: AsyncSession, act: int, limit: int = 10) -> list[tuple[int, int]]:
    rows = (
        await session.execute(
            select(EventDamage.user_id, func.sum(EventDamage.damage))
            .where(EventDamage.event_code == CODE, EventDamage.act == act)
            .group_by(EventDamage.user_id)
            .order_by(func.sum(EventDamage.damage).desc(), func.min(EventDamage.id))
            .limit(limit)
        )
    ).all()
    return [(int(u), int(d)) for u, d in rows]


async def _finish_final(session: AsyncSession) -> list[tuple[int, str]]:
    notes = []
    for place, (user_id, dealt) in enumerate(
        await final_ranking(session, economy.HW_FINAL_TOP_CARD), 1
    ):
        key = "hw:final:top"
        if not await grant_once(session, user_id, key, {"place": place, "damage": dealt}):
            continue
        user = await session.get(User, user_id)
        if place <= economy.HW_FINAL_TOP_LEGEND:
            reward = await loot.grant(
                session, user, "template", (economy.HW_LEGEND_TEMPLATE, 0), key
            )
        else:
            reward = await loot.grant(session, user, "card", "haunted_ice", key)
        if reward:
            notes.append(
                (user_id, f"Ночь Мёртвых: {place}-е место по урону ({dealt}). {reward.text}")
            )
    winners = (
        await session.scalars(
            select(Match.winner_user_id)
            .where(
                Match.mode == "boss",
                Match.status == "finished",
                Match.finished_at >= FINAL_START,
                Match.finished_at < FINAL_END,
                Match.winner_user_id.is_not(None),
            )
            .distinct()
        )
    ).all()
    for user_id in winners:
        user = await session.get(User, user_id)
        if user is None or user.is_bot:
            continue
        reward = await loot.grant(
            session, user, "coins", economy.HW_FINAL_WIN_COINS, "hw:final:win"
        )
        if reward:
            notes.append((user_id, f"Ночь Мёртвых: вы победили Короля Тумана — {reward.text}."))
    return notes


# --- screen -----------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class View:
    state: str  # soon | active | over
    act: Act | None
    boss: str
    boss_ovr: int
    art: str
    hp: int
    damage: int
    killed: bool
    my_damage: int
    candles: int
    next_need: int | None
    next_reward: str | None
    fights_left: int
    chest_ready: bool
    final: bool
    final_place: int | None


async def view(session: AsyncSession, user: User, now: datetime) -> View:
    state = "soon" if now < START else ("active" if now < END else "over")
    act = act_at(now) if state == "active" else None
    name, ovr, art = boss_now(now) if state == "active" else ("", 0, economy.HW_BOSS_ART[1])
    hp = damage = my = 0
    killed = False
    if act is not None:
        hp = await boss_hp(session, act)
        damage = await act_damage(session, act.number)
        my = await act_damage(session, act.number, user.id)
        killed = await killed_at(session, act.number) is not None
    have = await candles(session, user.id)
    nxt = next(((n, k, v) for n, k, v in economy.HW_TRACK if have < n), None)
    place = None
    if is_final(now):
        for i, (uid, _) in enumerate(await final_ranking(session), 1):
            if uid == user.id:
                place = i
                break
    return View(
        state=state,
        act=act,
        boss=name,
        boss_ovr=ovr,
        art=art,
        hp=hp,
        damage=damage,
        killed=killed,
        my_damage=my,
        candles=have,
        next_need=nxt[0] if nxt else None,
        next_reward=reward_name(nxt[1], nxt[2]) if nxt else None,
        fights_left=max(
            0, economy.HW_BOSS_FIGHTS_PER_DAY - await boss_fights_today(session, user.id, now)
        ),
        chest_ready=state == "active" and not await chest_open_today(session, user.id, now),
        final=is_final(now),
        final_place=place,
    )


def reward_name(kind: str, value) -> str:
    if kind == "coins":
        return f"{value} монет"
    if kind == "pack":
        return "карточка" if value == "single" else "пак из 3 карточек"
    return "карта Haunted Ice"


# --- «Ранний доступ»: 3 Haunted Ice cards + 2 Fog packs (only in this bundle) ------------------
def bundle_state(now: datetime | None = None) -> str:
    """soon | on | over for the early access bundle."""
    now = now or datetime.now(UTC)
    a, b = (_t(x) for x in economy.HW_BUNDLE_SALE)
    return "soon" if now < a else ("on" if now < b else "over")


async def grant_bundle(
    session: AsyncSession, user: User, key: str, rng: random.Random | None = None
) -> list[str]:
    """Paid once per key: 3 different Haunted Ice cards the player does not have + 2 Fog packs."""
    from hockey_bot.db.models import CardTemplate, UserCard
    from hockey_bot.game.packs import grant_pack

    if not await grant_once(session, user.id, f"hw:bundle:{key}"):
        return []
    rng = rng or random.SystemRandom()
    owned = select(UserCard.template_id).where(UserCard.user_id == user.id)
    pool = list(
        (
            await session.scalars(
                select(CardTemplate.id)
                .where(
                    CardTemplate.collection == "haunted_ice",
                    CardTemplate.enabled.is_(True),
                    CardTemplate.id.not_in(owned),
                )
                .order_by(CardTemplate.id)
            )
        ).all()
    )
    out = []
    for i, tid in enumerate(rng.sample(pool, min(economy.HW_BUNDLE_CARDS, len(pool)))):
        got = await loot.grant(session, user, "template", (tid, 0), f"hw:bundle:{key}:c{i}")
        if got:
            out.append(got.text)
    for i in range(economy.HW_BUNDLE_PACKS):
        await grant_pack(session, user.id, "haunted", f"hw:bundle:{key}:p{i}")
    out.append(f"{economy.HW_BUNDLE_PACKS} туманных пака — откройте в «Паки» с 18.10")
    return out


async def open_fog_pack(
    session: AsyncSession, user_id: int, pack_id: int, now: datetime
) -> tuple[str, ...]:
    """Candles of a Fog pack (they count for the personal track while the event runs)."""
    user = await session.get(User, user_id)
    if user is None or now >= END:
        return ()
    if await _add_candles(session, user, economy.HW_PACK_CANDLES, f"fogpack:{pack_id}"):
        return (f"+{economy.HW_PACK_CANDLES} свечей",)
    return ()


async def pick_card(session: AsyncSession, rng: random.Random, pack_templates, pick_default):
    """One card of a Fog pack: Haunted Ice or TOTW only with a chance, otherwise a usual card."""
    from hockey_bot.db.models import CardTemplate

    roll = rng.random() * sum(w for _, w in economy.HW_PACK_ODDS)
    col = economy.HW_PACK_ODDS[-1][0]
    for name, weight in economy.HW_PACK_ODDS:
        if roll < weight:
            col = name
            break
        roll -= weight
    if col != "default":
        pool = list(
            (
                await session.scalars(
                    select(CardTemplate)
                    .where(CardTemplate.collection == col, CardTemplate.enabled.is_(True))
                    .order_by(CardTemplate.id)
                )
            ).all()
        )
        if pool:
            return rng.choice(pool)
    return pick_default(rng, pack_templates)
