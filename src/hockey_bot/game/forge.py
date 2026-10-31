"""«Кузня»: the shop of a FACEOFF Pass season with rules (season 2 «Вальхалла» on).

Runes come with pass levels (nhlpass.claim) and stay in pass_progress.runes of their season, so
they burn when the season ends: a new season starts from zero. Goods are in economy.FORGE_ITEMS:
a price in runes and, for some, in coins; every good has a limit a season. A purchase locks the
player and his runes row, takes the price and gives the reward under one source key
(forge:<season>:<good>:<n>), so a repeated press cannot buy twice.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy import update as sql_update
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import PassProgress, RewardGrant, User
from hockey_bot.game import economy, nhlpass
from hockey_bot.game.errors import GameError, NotFound
from hockey_bot.game.ledger import change_coins, grant_once, lock_user


@dataclass(frozen=True, slots=True)
class Good:
    code: str
    title: str
    runes: int
    coins: int | None
    limit: int
    bought: int

    @property
    def left(self) -> int:
        return max(0, self.limit - self.bought)


@dataclass(frozen=True, slots=True)
class View:
    season: nhlpass.PassSeason | None
    runes: int
    goods: list[Good]


def open_season(now: datetime) -> nhlpass.PassSeason | None:
    """The season whose Forge is open now (a season with rules), else None."""
    season = nhlpass.season_at(now)
    return season if season is not None and nhlpass.rules(season.code) else None


async def _bought(session: AsyncSession, user_id: int, season: str) -> dict[str, int]:
    rows = await session.execute(
        select(RewardGrant.source_key).where(
            RewardGrant.user_id == user_id, RewardGrant.source_key.like(f"forge:{season}:%")
        )
    )
    out: dict[str, int] = {}
    for (key,) in rows.all():
        code = key.split(":")[2]
        out[code] = out.get(code, 0) + 1
    return out


async def view(session: AsyncSession, user_id: int, now: datetime) -> View:
    season = open_season(now)
    if season is None:
        return View(None, 0, [])
    bought = await _bought(session, user_id, season.code)
    goods = [
        Good(code, title, runes, coins, limit, bought.get(code, 0))
        for code, (title, runes, coins, limit, _kind, _value) in economy.FORGE_ITEMS.items()
    ]
    return View(season, await nhlpass.get_runes(session, user_id, season), goods)


async def buy(session: AsyncSession, user: User, code: str, currency: str, now: datetime) -> str:
    """Buy a good of the Forge for runes or coins. Returns the text of what was given."""
    season = open_season(now)
    if season is None:
        raise GameError("Кузня открыта только во время сезона.")
    if code not in economy.FORGE_ITEMS or currency not in ("runes", "coins"):
        raise NotFound("Такого товара нет.")
    title, runes, coins, limit, kind, value = economy.FORGE_ITEMS[code]
    if currency == "coins" and coins is None:
        raise GameError("Этот товар продаётся только за руны.")
    await lock_user(session, user.id)  # one purchase of a player at a time
    count = await session.scalar(
        select(func.count()).where(
            RewardGrant.user_id == user.id,
            RewardGrant.source_key.like(f"forge:{season.code}:{code}:%"),
        )
    )
    n = int(count or 0) + 1
    if n > limit:
        raise GameError(f"Лимит этого товара на сезон: {limit}.")
    key = f"forge:{season.code}:{code}:{n}"
    # the price first: nothing is written when it cannot be paid
    if currency == "runes":
        paid = await session.execute(
            sql_update(PassProgress)
            .where(
                PassProgress.user_id == user.id,
                PassProgress.season == season.code,
                PassProgress.runes >= runes,
            )
            .values(runes=PassProgress.runes - runes)
        )
        if paid.rowcount != 1:
            have = await nhlpass.get_runes(session, user.id, season)
            raise GameError(f"Не хватает рун: нужно {runes}, у вас {have}.")
    elif not await change_coins(session, user.id, -int(coins), "forge", key):
        raise GameError("Эта покупка уже сделана.")
    if not await grant_once(session, user.id, key, {"currency": currency}):
        raise GameError("Эта покупка уже сделана.")
    text = await nhlpass._give(session, user, kind, value, key, season)
    if not text:  # the reward under this key exists already: roll the price back
        raise GameError("Эта покупка уже сделана.")
    return text
