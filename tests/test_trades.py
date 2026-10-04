"""Card trades: 30-match lock, exclusives, swap under locks, daily limit."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from sqlalchemy import select, update

from hockey_bot.db.models import CardTemplate, User, UserCard
from hockey_bot.game import cards, economy, trades
from hockey_bot.game.errors import Forbidden, GameError

from .test_game_services import new_player

pytestmark = pytest.mark.db


async def extra_card(sf, uid: int, collection: str = "default") -> int:
    async with sf() as s, s.begin():
        tpl = await s.scalar(
            select(CardTemplate.id).where(CardTemplate.collection == collection).limit(1)
        )
        return (await cards.add_card(s, uid, tpl, source="test")).id


async def played(sf, uid: int, n: int) -> None:
    async with sf() as s, s.begin():
        await s.execute(update(User).where(User.id == uid).values(matches_played=n))


async def test_trade_flow(session_factory, monkeypatch):
    sf = session_factory
    now = datetime.now(UTC)
    a = await new_player(sf, 9501)
    b = await new_player(sf, 9502, "KHL")
    ca, cb = await extra_card(sf, a), await extra_card(sf, b)
    make = await extra_card(sf, a, "nhl_make")
    async with sf() as s, s.begin():
        with pytest.raises(GameError, match="через 30"):
            await trades.create_offer(s, a, ca, now)
    await played(sf, a, 30)
    await played(sf, b, 31)
    async with sf() as s, s.begin():
        with pytest.raises(GameError, match="эксклюзив"):
            await trades.create_offer(s, a, make, now)
    async with sf() as s, s.begin():
        await s.execute(update(UserCard).where(UserCard.id == ca).values(trophies=300))
        trade = await trades.create_offer(s, a, ca, now)
        tid, token = trade.id, trade.token
    async with sf() as s:
        _, offered, owner = await trades.offer_view(s, token, now)
        assert offered.id == ca and owner.id == a
        assert cb in [c.id for c in await trades.tradable_cards(s, await s.get(User, b))]
    async with sf() as s, s.begin():
        with pytest.raises(Forbidden):
            await trades.propose(s, a, tid, ca, now)
    async with sf() as s, s.begin():
        await trades.propose(s, b, tid, cb, now)
    async with sf() as s, s.begin():
        with pytest.raises(Forbidden):
            await trades.decide(s, b, tid, True, now)
    async with sf() as s, s.begin():
        await trades.decide(s, a, tid, True, now)
    async with sf() as s:
        got_b, got_a = await s.get(UserCard, ca), await s.get(UserCard, cb)
        assert got_b.user_id == b and got_a.user_id == a
        assert got_b.trophies == 0 and got_b.acquired_matches == 31
    async with sf() as s, s.begin():  # the new owner waits again
        with pytest.raises(GameError, match="через 30"):
            await trades.create_offer(s, b, ca, now)

    # daily limit
    monkeypatch.setattr(economy, "TRADES_PER_DAY", 1)
    c2a, c2b = await extra_card(sf, a), await extra_card(sf, b)
    await played(sf, a, 0)
    await played(sf, b, 0)
    async with sf() as s, s.begin():
        await s.execute(
            update(UserCard).where(UserCard.id.in_([c2a, c2b])).values(acquired_matches=0)
        )
    await played(sf, a, 40)
    await played(sf, b, 40)
    async with sf() as s, s.begin():
        t2 = (await trades.create_offer(s, a, c2a, now)).id
    async with sf() as s, s.begin():
        await trades.propose(s, b, t2, c2b, now)
    async with sf() as s, s.begin():
        with pytest.raises(GameError, match="Лимит"):
            await trades.decide(s, a, t2, True, now)
    async with sf() as s, s.begin():
        await trades.decide(s, a, t2, False, now)
    async with sf() as s:
        assert (await s.get(UserCard, c2a)).user_id == a
