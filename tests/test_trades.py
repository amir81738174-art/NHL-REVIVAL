"""Card trades: 30-match lock, exclusives, several cards per side, addressed by Telegram ID."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from sqlalchemy import select, update

from hockey_bot.db.models import CardTemplate, User, UserCard
from hockey_bot.game import cards, economy, trades
from hockey_bot.game.errors import Forbidden, GameError, NotFound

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


async def test_many_for_one_by_telegram_id(session_factory, monkeypatch):
    sf = session_factory
    now = datetime.now(UTC)
    a = await new_player(sf, 9501)
    b = await new_player(sf, 9502, "KHL")
    c = await new_player(sf, 9503)
    a1, a2 = await extra_card(sf, a), await extra_card(sf, a)
    top = await extra_card(sf, b)
    make = await extra_card(sf, a, "nhl_make")
    async with sf() as s, s.begin():
        with pytest.raises(GameError, match="через 30"):
            await trades.create_offer(s, a, a1, now)
    for uid in (a, b, c):
        await played(sf, uid, 30)
    async with sf() as s, s.begin():
        with pytest.raises(GameError, match="эксклюзив"):
            await trades.create_offer(s, a, make, now)
    async with sf() as s, s.begin():
        await s.execute(update(UserCard).where(UserCard.id == a1).values(trophies=300))
        tid = (await trades.create_offer(s, a, a1, now)).id
    async with sf() as s, s.begin():
        assert await trades.toggle(s, a, tid, a2, now)  # two mid cards ...
    async with sf() as s, s.begin():
        with pytest.raises(Forbidden):
            await trades.address(s, a, 9501, now, None)
    async with sf() as s, s.begin():
        with pytest.raises(NotFound):
            await trades.address(s, a, 1234567, now, None)
    async with sf() as s, s.begin():
        trade, target = await trades.address(s, a, 9502, now, None)
        assert trade.id == tid and target.id == b
    async with sf() as s, s.begin():
        with pytest.raises(Forbidden):  # not addressed to c
            await trades.toggle(s, c, tid, await extra_card(sf, c), now)
    async with sf() as s, s.begin():
        assert await trades.toggle(s, b, tid, top, now)  # ... for one top card
    async with sf() as s, s.begin():
        await trades.propose(s, b, tid, now)
    async with sf() as s, s.begin():
        with pytest.raises(Forbidden):
            await trades.decide(s, b, tid, True, now)
    async with sf() as s, s.begin():
        v = await trades.decide(s, a, tid, True, now)
        assert {x.id for x in v.give} == {a1, a2} and [x.id for x in v.take] == [top]
    async with sf() as s:
        assert (await s.get(UserCard, a1)).user_id == b
        assert (await s.get(UserCard, a2)).user_id == b
        assert (await s.get(UserCard, top)).user_id == a
        assert (await s.get(UserCard, a1)).trophies == 0
    async with sf() as s, s.begin():  # the new owner waits again
        with pytest.raises(GameError, match="через 30"):
            await trades.create_offer(s, b, a1, now)

    # side limit and decline
    monkeypatch.setattr(economy, "TRADE_MAX_CARDS", 1)
    x1, x2 = await extra_card(sf, a), await extra_card(sf, a)
    y1 = await extra_card(sf, b)
    for uid in (a, b):
        await played(sf, uid, 70)
    async with sf() as s, s.begin():
        t2 = (await trades.create_offer(s, a, x1, now)).id
    async with sf() as s, s.begin():
        with pytest.raises(GameError, match="Не больше"):
            await trades.toggle(s, a, t2, x2, now)
    async with sf() as s, s.begin():
        await trades.address(s, a, 9502, now, t2)
    async with sf() as s, s.begin():
        await trades.toggle(s, b, t2, y1, now)
        await trades.propose(s, b, t2, now)
    async with sf() as s, s.begin():
        await trades.decide(s, a, t2, False, now)
    async with sf() as s:
        assert (await s.get(UserCard, x1)).user_id == a


async def test_trades_tab_rows_and_reject(session_factory):
    sf = session_factory
    now = datetime.now(UTC)
    a = await new_player(sf, 9601)
    b = await new_player(sf, 9602, "KHL")
    a1 = await extra_card(sf, a)
    for uid in (a, b):
        await played(sf, uid, 30)
    async with sf() as s, s.begin():
        tid = (await trades.new_draft(s, a, now)).id
        assert (await trades.new_draft(s, a, now)).id == tid  # reused
    async with sf() as s, s.begin():
        with pytest.raises(GameError, match="отметьте"):
            await trades.address(s, a, 9602, now, tid)
    async with sf() as s, s.begin():
        await trades.toggle(s, a, tid, a1, now)
        await trades.address(s, a, 9602, now, tid)
    async with sf() as s:
        mine = await trades.my_trades(s, a, now)
        theirs = await trades.my_trades(s, b, now)
    assert mine[0].state == "waiting" and mine[0].give == 1
    assert theirs[0].state == "your_move" and not theirs[0].mine
    async with sf() as s, s.begin():
        await trades.reject(s, b, tid)
    async with sf() as s:
        assert await trades.my_trades(s, a, now) == []
