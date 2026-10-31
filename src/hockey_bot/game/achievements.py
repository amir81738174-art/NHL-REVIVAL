"""Achievements: 150 goals in 5 categories (data/achievements.json) + milestones.

Progress is computed from history (matches, predictions, cards, quests, trades...), so players
who played before the release get every achievement they already earned on the first check.
An unlock is recorded once through grant_once("ach:<ID>", {"claim": True}) and only sends a notice;
the player takes the reward with «Забрать» (grant "achpay:<ID>"). Unlock rows from before the claim
button have no "claim" flag: those were paid on unlock. Milestones work the same (achm / achmpay).
12 hard achievements give an untradable Stardust card (collection "achievements").
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import cache
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import (
    CardTemplate,
    CoinLedger,
    EventPoints,
    EventTaskProgress,
    LineupSlot,
    Match,
    MatchSegment,
    Pack,
    PassProgress,
    Prediction,
    Quest,
    RealMatch,
    RewardGrant,
    Trade,
    User,
    UserCard,
)
from hockey_bot.game import economy, loot
from hockey_bot.game.ledger import grant_once
from hockey_bot.paths import project_root

CATEGORIES = {
    "A": "Путь игрока",
    "B": "Голы и мастерство",
    "C": "Рейтинг и очки карт",
    "D": "Коллекция и карты",
    "F": "Сообщество и ивенты",
}
TIER_ICON = {"Бронза": "🥉", "Серебро": "🥈", "Золото": "🥇", "Платина": "💎"}
# (category or "ALL", achievements needed, coins, standard packs)
MILESTONES: tuple[tuple[str, int, int, int], ...] = (
    *((c, n, coins, 0) for c in CATEGORIES for n, coins in ((10, 100), (20, 200), (30, 500))),
    ("ALL", 30, 100, 0),
    ("ALL", 60, 200, 0),
    ("ALL", 90, 400, 0),
    ("ALL", 120, 0, 1),
    ("ALL", 150, 2000, 0),
)
START_RATING = economy.START_RATING
MSK = timedelta(hours=economy.DAILY_RESET_UTC_OFFSET_HOURS)


@dataclass(frozen=True, slots=True)
class Ach:
    id: str
    cat: str
    name: str
    cond: str
    metric: str
    need: int
    tier: str
    hidden: bool
    coins: int
    singles: int
    packs: int
    title: str | None
    card: str | None


@cache
def all_achievements() -> tuple[Ach, ...]:
    data = project_root() / "data" / "achievements.json"
    rows = json.loads(data.read_text(encoding="utf-8"))
    # category E (predictions on real games) is closed together with predictions
    return tuple(Ach(**row) for row in rows if row["cat"] in CATEGORIES)


def is_open(now: datetime | None = None) -> bool:
    """Released together with «Путь в Зал славы»."""
    return (now or datetime.now(UTC)) >= datetime.fromisoformat(economy.CAREER_START)


def _day(ts: datetime) -> str:
    return (ts + MSK).date().isoformat()


def _max_streak_days(days: set[str]) -> int:
    best = run = 0
    prev = None
    for d in sorted(days):
        cur = datetime.fromisoformat(d).date()
        run = run + 1 if prev is not None and (cur - prev).days == 1 else 1
        best = max(best, run)
        prev = cur
    return best


def _max_run(flags: list[bool]) -> int:
    best = run = 0
    for f in flags:
        run = run + 1 if f else 0
        best = max(best, run)
    return best


async def _match_metrics(session: AsyncSession, uid: int, m: dict[str, int]) -> None:
    rows = (
        await session.scalars(
            select(Match)
            .where(
                (Match.home_user_id == uid) | (Match.away_user_id == uid),
                Match.status == "finished",
                Match.mode.in_(("ranked", "friendly")),
            )
            .order_by(Match.finished_at, Match.id)
        )
    ).all()
    ranked = [r for r in rows if r.mode == "ranked" and r.finished_at]
    friendly = [r for r in rows if r.mode == "friendly"]
    m["friendly_matches"] = len(friendly)
    m["friendly_wins"] = sum(1 for r in friendly if r.winner_user_id == uid)
    m["matches"] = m["ranked_matches"] = len(ranked)
    won = [r.winner_user_id == uid for r in ranked]
    m["wins"] = sum(won)
    m["streak_win"] = _max_run(won)
    per_day: Counter[str] = Counter()
    wins_day: Counter[str] = Counter()
    for r, w in zip(ranked, won, strict=True):
        d = _day(r.finished_at)
        per_day[d] += 1
        wins_day[d] += w
    m["matches_day"] = max(per_day.values(), default=0)
    m["wins_day"] = max(wins_day.values(), default=0)
    m["streak_days"] = _max_streak_days(set(per_day))
    m["night_match"] = sum(1 for r in ranked if (r.finished_at + MSK).hour < 5)

    goals = shut = m3 = m5 = t5 = t7 = ot = so = otl = pp = perfect = 0
    shut_flags: list[bool] = []
    last_vs: dict[int, bool] = {}
    revenge = 0
    rival = 0
    sides = {}
    opp_ids = {r.away_user_id if r.home_user_id == uid else r.home_user_id for r in ranked}
    if opp_ids:
        sides = dict(
            (await session.execute(select(User.id, User.side).where(User.id.in_(opp_ids)))).all()
        )
    me = await session.get(User, uid)
    rating_deltas = []
    by_match: dict[int, Match] = {}
    for r, w in zip(ranked, won, strict=True):
        home = r.home_user_id == uid
        mine, theirs = (r.home_score, r.away_score) if home else (r.away_score, r.home_score)
        opp = r.away_user_id if home else r.home_user_id
        goals += mine
        rating_deltas.append(r.home_rating_delta if home else r.away_rating_delta)
        by_match[r.id] = r
        if mine >= 5:
            t5 += 1
        if mine >= 7:
            t7 += 1
        team = (r.state or {}).get("home" if home else "away") or {}
        pp += int(team.get("pp_goals", 0) or 0)
        if w:
            shut += theirs == 0
            m3 += mine - theirs >= 3
            m5 += mine - theirs >= 5
            ot += r.decided_in == "OT"
            so += r.decided_in == "SO"
            perfect += mine == 5 and theirs == 0 and int(team.get("penalties_taken", 1)) == 0
            if last_vs.get(opp) is False:
                revenge += 1
            if me and me.side and sides.get(opp) and sides[opp] != me.side:
                rival += 1
        elif r.decided_in in ("OT", "SO"):
            otl += 1
        shut_flags.append(bool(w and theirs == 0))
        last_vs[opp] = bool(w)
    m.update(
        goals=goals,
        shutout_wins=shut,
        shutout_streak=_max_run(shut_flags),
        margin3_wins=m3,
        margin5_wins=m5,
        team_goals_5=t5,
        team_goals_7=t7,
        ot_wins=ot,
        so_wins=so,
        ot_so_wins=ot + so,
        ot_losses=otl,
        pp_goals=pp,
        perfect_match=perfect,
        revenge_wins=revenge,
        rival_wins=rival,
    )
    # rating: replay the deltas back from the current rating
    current = me.rating if me else START_RATING
    total = sum(rating_deltas)
    r0 = current - total
    path = [r0]
    for d in rating_deltas:
        path.append(path[-1] + d)
    m["rating_max"] = max(path + [current, START_RATING]) if ranked else current
    gain_day: Counter[str] = Counter()
    for r, d in zip(ranked, rating_deltas, strict=True):
        gain_day[_day(r.finished_at)] += d
    m["rating_gain_day"] = max(gain_day.values(), default=0)
    # upsets: opponent's rating before the match was 100+ above mine
    upsets = 0
    win_matches = [r for r, w in zip(ranked, won, strict=True) if w]
    if win_matches:
        opps = {r.away_user_id if r.home_user_id == uid else r.home_user_id for r in win_matches}
        opp_rating = dict(
            (await session.execute(select(User.id, User.rating).where(User.id.in_(opps)))).all()
        )
        later: dict[int, list[tuple[datetime, int]]] = defaultdict(list)
        for row in (
            await session.execute(
                select(
                    Match.home_user_id,
                    Match.away_user_id,
                    Match.home_rating_delta,
                    Match.away_rating_delta,
                    Match.finished_at,
                ).where(
                    Match.status == "finished",
                    Match.mode == "ranked",
                    (Match.home_user_id.in_(opps)) | (Match.away_user_id.in_(opps)),
                )
            )
        ).all():
            h, a, hd, ad, fin = row
            if fin is None:
                continue
            if h in opps:
                later[h].append((fin, hd))
            if a in opps:
                later[a].append((fin, ad))
        idx = {r.id: i for i, r in enumerate(ranked)}
        for r in win_matches:
            opp = r.away_user_id if r.home_user_id == uid else r.home_user_id
            opp_before = opp_rating.get(opp, START_RATING) - sum(
                d for fin, d in later[opp] if fin >= r.finished_at
            )
            my_before = path[idx[r.id]]
            if opp_before - my_before >= 100:
                upsets += 1
    m["upset_wins"] = upsets

    # player goals from the play-by-play: processed once per match, the totals are kept in a
    # RewardGrant row ("achseg") so a player with 1000 matches does not reload them every time
    seg_key = "achseg"
    st = await session.scalar(
        select(RewardGrant).where(RewardGrant.user_id == uid, RewardGrant.source_key == seg_key)
    )
    acc = dict(st.payload) if st else {}
    last = int(acc.get("last", 0))
    best, hat = int(acc.get("best", 0)), int(acc.get("hat", 0))
    comeback2, comeback3 = int(acc.get("cb2", 0)), int(acc.get("cb3", 0))
    ids = [r.id for r in ranked if r.id > last]
    if ids:
        segs: dict[int, list] = defaultdict(list)
        for mid, events in (
            await session.execute(
                select(MatchSegment.match_id, MatchSegment.events)
                .where(MatchSegment.match_id.in_(ids))
                .order_by(MatchSegment.match_id, MatchSegment.segment_index)
            )
        ).all():
            segs[mid].extend(events or [])
        for mid in ids:
            r = by_match[mid]
            side = "home" if r.home_user_id == uid else "away"
            scorers: Counter[str] = Counter()
            worst = 0
            for e in segs.get(mid, []):
                if e.get("kind") != "goal":
                    continue
                if e.get("side") == side and e.get("player"):
                    scorers[e["player"]] += 1
                sc = e.get("score")
                if sc:
                    mine, theirs = (sc[0], sc[1]) if side == "home" else (sc[1], sc[0])
                    worst = max(worst, theirs - mine)
            top = max(scorers.values(), default=0)
            best = max(best, top)
            hat += top >= 3
            if r.winner_user_id == uid:
                comeback2 += worst >= 2
                comeback3 += worst >= 3
        acc = {"last": max(ids), "best": best, "hat": hat, "cb2": comeback2, "cb3": comeback3}
        if st is None:
            await grant_once(session, uid, seg_key, acc)
        else:
            await session.execute(
                update(RewardGrant).where(RewardGrant.id == st.id).values(payload=acc)
            )
    m.update(player_goals_game=best, hat_tricks=hat, comeback2=comeback2, comeback3=comeback3)


async def _card_metrics(session: AsyncSession, uid: int, m: dict[str, int]) -> None:
    rows = (
        await session.execute(
            select(UserCard, CardTemplate)
            .join(CardTemplate, CardTemplate.id == UserCard.template_id)
            .where(UserCard.user_id == uid)
        )
    ).all()
    tpls = {t.id: t for _, t in rows}
    m["unique_cards"] = len(tpls)
    m["max_level"] = max((c.level for c, _ in rows), default=0)
    m["max_ovr_owned"] = max((t.base_ovr for t in tpls.values()), default=0)
    m["goalies_owned"] = sum(1 for t in tpls.values() if t.position == "G")
    m["leagues_owned"] = len({t.league for t in tpls.values()})
    m["special_owned"] = sum(1 for t in tpls.values() if t.collection != "default")
    m["first_ice_set"] = sum(1 for t in tpls.values() if t.collection == "first_ice")
    m["totw_set"] = sum(1 for t in tpls.values() if t.collection == "totw")
    m["pp_cards"] = sum(1 for t in tpls.values() if t.collection == "prediction_pass")
    m["card_trophies_max"] = max((c.trophies for c, _ in rows), default=0)
    m["total_trophies"] = sum(max(c.trophies, 0) for c, _ in rows)
    by_id = {c.id: (c, t) for c, t in rows}
    slots = (
        await session.scalars(select(LineupSlot.user_card_id).where(LineupSlot.user_id == uid))
    ).all()
    line = [by_id[i] for i in slots if i in by_id]
    full = len(line) == 6
    clubs = Counter(t.club for _, t in line)
    m["lineup_full"] = int(full)
    m["club_pair"] = int(any(v >= 2 for v in clubs.values()))
    m["club_pairs"] = sum(v * (v - 1) // 2 for v in clubs.values())
    m["lineup_all_70"] = int(full and all(t.base_ovr >= 70 for _, t in line))
    m["lineup_all_74"] = int(full and all(t.base_ovr >= 74 for _, t in line))
    m["lineup_all_lvl5"] = int(full and all(c.level >= 5 for c, _ in line))
    m["single_league_line"] = int(full and len({t.league for _, t in line}) == 1)
    m["packs"] = await _count(
        session, select(func.count()).where(Pack.user_id == uid, Pack.status == "opened")
    )
    ledger = dict(
        (
            await session.execute(
                select(CoinLedger.reason, func.count())
                .where(CoinLedger.user_id == uid)
                .group_by(CoinLedger.reason)
            )
        ).all()
    )
    m["upgrades"] = int(ledger.get("upgrade", 0))
    m["quick_sells"] = int(ledger.get("quick_sell", 0))
    peak = await session.scalar(
        select(func.max(CoinLedger.balance_after)).where(CoinLedger.user_id == uid)
    )
    user = await session.get(User, uid)
    m["coins_max"] = max(int(peak or 0), user.coins if user else 0)


async def _count(session: AsyncSession, stmt) -> int:
    return int(await session.scalar(stmt) or 0)


async def _prediction_metrics(session: AsyncSession, uid: int, m: dict[str, int]) -> None:
    rows = (
        await session.execute(
            select(Prediction, RealMatch)
            .join(RealMatch, RealMatch.id == Prediction.real_match_id)
            .where(Prediction.user_id == uid)
            .order_by(RealMatch.starts_at, Prediction.id)
        )
    ).all()
    m["predictions"] = len(rows)
    settled = [(p, r) for p, r in rows if p.points is not None]
    hits = [bool(p.points and p.points > 0) for p, _ in settled]
    m["correct"] = sum(hits)
    m["correct_streak"] = _max_run(hits)
    m["pass_points"] = sum(p.points or 0 for p, _ in rows)
    m["leagues_predicted"] = len({r.league for _, r in rows})
    m["prediction_days_streak"] = _max_streak_days({_day(p.created_at) for p, _ in rows})
    m["accuracy_60_50"] = int(len(settled) >= 50 and m["correct"] >= 0.6 * len(settled))
    m["accuracy_65_100"] = int(len(settled) >= 100 and m["correct"] >= 0.65 * len(settled))
    seasons: Counter[str] = Counter()
    for (_p, r), hit in zip(settled, hits, strict=True):
        if hit:
            seasons[str((r.starts_at - datetime(2026, 10, 3, 21, tzinfo=UTC)).days // 56)] += 1
    m["season_correct"] = max(seasons.values(), default=0)
    # underdog: a correct pick that less than a third of the players chose
    hit_ids = [r.id for (p, r), hit in zip(settled, hits, strict=True) if hit]
    under = 0
    if hit_ids:
        shares: dict[tuple[int, str], int] = {}
        totals: Counter[int] = Counter()
        for mid, pick, n in (
            await session.execute(
                select(Prediction.real_match_id, Prediction.pick, func.count())
                .where(Prediction.real_match_id.in_(hit_ids))
                .group_by(Prediction.real_match_id, Prediction.pick)
            )
        ).all():
            shares[(mid, pick)] = n
            totals[mid] += n
        for p, r in settled:
            if p.points and p.points > 0 and totals[r.id] >= 3:
                under += shares.get((r.id, p.pick), 0) * 3 < totals[r.id]
    m["underdog_correct"] = under
    m["ot_correct"] = 0  # real matches do not store OT/SO yet


async def _social_metrics(session: AsyncSession, uid: int, m: dict[str, int]) -> None:
    user = await session.get(User, uid)
    m["side_chosen"] = int(bool(user and user.side))
    quests = (
        await session.execute(
            select(Quest.kind, Quest.period, Quest.completed_at).where(Quest.user_id == uid)
        )
    ).all()
    done = [(k, p) for k, p, c in quests if c is not None]
    m["quests_done"] = len(done)
    m["weekly_quests"] = sum(1 for k, _ in done if k == "weekly")
    per_period: dict[str, list[bool]] = defaultdict(list)
    mega: Counter[str] = Counter()
    for k, p, c in quests:
        if k == "daily":
            per_period[p].append(c is not None)
        if k == "mega" and c is not None:
            mega[p] += 1
    m["daily_quests_all"] = sum(1 for v in per_period.values() if v and all(v))
    m["mega_all"] = max(mega.values(), default=0)
    m["trades_done"] = await _count(
        session,
        select(func.count()).where(
            Trade.status == "done", (Trade.from_user_id == uid) | (Trade.to_user_id == uid)
        ),
    )
    partners = (
        await session.execute(
            select(Trade.from_user_id, Trade.to_user_id).where(
                Trade.status == "done", (Trade.from_user_id == uid) | (Trade.to_user_id == uid)
            )
        )
    ).all()
    m["trade_partners"] = len({a if b == uid else b for a, b in partners} - {None})
    m["referrals"] = await _count(
        session,
        select(func.count()).where(User.referrer_id == uid, User.referral_qualified_at.isnot(None)),
    )
    m["event_points"] = await _count(
        session,
        select(func.coalesce(func.sum(EventPoints.points), 0)).where(EventPoints.user_id == uid),
    )
    m["event_tasks"] = await _count(
        session,
        select(func.count()).where(
            EventTaskProgress.user_id == uid, EventTaskProgress.completed_at.isnot(None)
        ),
    )
    from hockey_bot.game.nhlpass import level_of

    rows = (
        await session.execute(
            select(PassProgress.season, PassProgress.xp).where(PassProgress.user_id == uid)
        )
    ).all()
    # the best level of any season, counted with that season's curve (bonus levels not counted)
    m["pass_level"] = max(
        (min(economy.PASS_MAX_LEVEL, level_of(xp, season)) for season, xp in rows), default=0
    )
    rarities = Counter(
        (r or {}).get("rarity")
        for r in (
            await session.scalars(
                select(RewardGrant.payload).where(
                    RewardGrant.user_id == uid, RewardGrant.source_key.like("trophy:%")
                )
            )
        ).all()
    )
    m["daily_trophies"] = sum(rarities.values())
    m["epic_trophy"] = sum(rarities[k] for k in ("epic", "mythic", "legendary", "cap_hit"))
    m["legendary_trophy"] = sum(rarities[k] for k in ("legendary", "cap_hit"))


async def metrics(session: AsyncSession, uid: int) -> dict[str, int]:
    m: dict[str, int] = {}
    await _match_metrics(session, uid, m)
    await _card_metrics(session, uid, m)
    await _prediction_metrics(session, uid, m)
    await _social_metrics(session, uid, m)
    return m


async def unlocked(session: AsyncSession, uid: int) -> dict[str, datetime]:
    rows = (
        await session.execute(
            select(RewardGrant.source_key, RewardGrant.created_at).where(
                RewardGrant.user_id == uid, RewardGrant.source_key.like("ach:%")
            )
        )
    ).all()
    return {k[4:]: t for k, t in rows}


def reward_text(a: Ach) -> str:
    parts = []
    if a.coins:
        parts.append(f"{a.coins} монет")
    if a.singles:
        parts.append("карточка" if a.singles == 1 else f"{a.singles} карточки")
    if a.packs:
        parts.append("3 карты на выбор")
    if a.card:
        parts.append("карта Stardust")
    return ", ".join(parts)


async def check(session: AsyncSession, user: User) -> list[str]:
    """Unlock everything reached (also retroactively). Returns notices; rewards wait for claim."""
    if not is_open():
        return []
    m = await metrics(session, user.id)
    have = await unlocked(session, user.id)
    out: list[str] = []
    for a in all_achievements():
        if a.id in have or m.get(a.metric, 0) < a.need:
            continue
        key = f"ach:{a.id}"
        if not await grant_once(
            session, user.id, key, {"value": m.get(a.metric, 0), "claim": True}
        ):
            continue
        have[a.id] = datetime.now(UTC)
        out.append(f"{TIER_ICON.get(a.tier, '')} Ачивка «{a.name}»: {reward_text(a)}")
    by_cat = Counter(a.cat for a in all_achievements() if a.id in have)
    for cat, need, coins, _packs in MILESTONES:
        got = len(have) if cat == "ALL" else by_cat[cat]
        if got < need:
            continue
        if not await grant_once(session, user.id, f"achm:{cat}:{need}", {"claim": True}):
            continue
        out.append(f"🏅 Веха: {need} ачивок {_where(cat)} — {_prize(coins)}")
    return out


def _where(cat: str) -> str:
    return "всех" if cat == "ALL" else f"«{CATEGORIES[cat]}»"


def _prize(coins: int) -> str:
    return f"{coins} монет" if coins else "3 карты на выбор"


async def pending(session: AsyncSession, uid: int) -> tuple[list[str], list[str]]:
    """Unlocked achievement ids and milestone keys ("cat:need") whose rewards were not taken."""
    rows = (
        await session.execute(
            select(RewardGrant.source_key, RewardGrant.payload).where(
                RewardGrant.user_id == uid, RewardGrant.source_key.like("ach%")
            )
        )
    ).all()
    keys = {k for k, _ in rows}
    achs = [
        k[4:]
        for k, p in rows
        if k.startswith("ach:") and (p or {}).get("claim") and f"achpay:{k[4:]}" not in keys
    ]
    marks = [
        k[5:]
        for k, p in rows
        if k.startswith("achm:") and (p or {}).get("claim") and f"achmpay:{k[5:]}" not in keys
    ]
    return achs, marks


async def claim(session: AsyncSession, user: User) -> list[str]:
    """The «Забрать» button: pay every unlocked achievement and milestone not paid yet."""
    achs, marks = await pending(session, user.id)
    by_id = {a.id: a for a in all_achievements()}
    out: list[str] = []
    for ach_id in achs:
        a = by_id.get(ach_id)
        key = f"achpay:{ach_id}"
        if a is None or not await grant_once(session, user.id, key):
            continue
        if a.coins:
            await loot.grant(session, user, "coins", a.coins, key)
        for i in range(a.singles):
            await loot.grant(session, user, "pack", "single", f"{key}:s{i}")
        for i in range(a.packs):
            await loot.grant(session, user, "pack", "standard", f"{key}:p{i}")
        if a.card:
            await loot.grant(session, user, "template", (a.card, 0), f"{key}:card")
        out.append(f"{TIER_ICON.get(a.tier, '')} «{a.name}»: {reward_text(a)}")
    rules = {f"{cat}:{need}": (cat, need, coins, packs) for cat, need, coins, packs in MILESTONES}
    for mark in marks:
        rule = rules.get(mark)
        key = f"achmpay:{mark}"
        if rule is None or not await grant_once(session, user.id, key):
            continue
        cat, need, coins, packs = rule
        if coins:
            await loot.grant(session, user, "coins", coins, key)
        if packs:
            await loot.grant(session, user, "pack", "standard", key)
        out.append(f"🏅 Веха {need} ачивок {_where(cat)}: {_prize(coins)}")
    return out


@dataclass(frozen=True, slots=True)
class Row:
    ach: Ach
    value: int
    done: bool


async def view(session: AsyncSession, uid: int) -> tuple[list[Row], dict[str, int]]:
    m = await metrics(session, uid)
    have = await unlocked(session, uid)
    rows = [Row(a, min(m.get(a.metric, 0), a.need), a.id in have) for a in all_achievements()]
    return rows, m


def summary(rows: list[Row]) -> dict[str, Any]:
    by_cat = Counter(r.ach.cat for r in rows if r.done)
    return {"total": sum(by_cat.values()), "by_cat": by_cat}
