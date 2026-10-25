"""Credits: from the road to the Hall of Fame and card upgrades, fixed prices, never sold."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from sqlalchemy import func, select, update

from hockey_bot.bot import keyboards, rendering, texts
from hockey_bot.db.models import User, UserCard
from hockey_bot.game import career, credits, economy
from hockey_bot.game.cards import _owned, get_lineup, upgrade_card
from hockey_bot.game.errors import AlreadyDone, GameError

from .test_game_services import new_player

pytestmark = pytest.mark.db


async def test_upgrade_gives_credits_once(session_factory):
    sf = session_factory
    uid = await new_player(sf, 7701)
    async with sf() as s, s.begin():
        card = (await get_lineup(s, uid))["C"]
        await s.execute(update(UserCard).where(UserCard.id == card.id).values(xp=10_000))
        await s.execute(update(User).where(User.id == uid).values(coins=100_000))
        await upgrade_card(s, uid, card.id, 0)
        await upgrade_card(s, uid, card.id, 1)
        want = economy.CREDITS_UPGRADE[0] + economy.CREDITS_UPGRADE[1]
        assert await s.scalar(select(User.credits).where(User.id == uid)) == want
        assert await credits.on_upgrade(s, uid, card.id, 2) == 0  # paid already
        user = await s.get(User, uid)
        assert await credits.sync(s, user) == 0  # nothing to backfill


async def test_career_steps_and_backfill(session_factory, monkeypatch):
    sf = session_factory
    uid = await new_player(sf, 7702)
    monkeypatch.setattr(career, "is_open", lambda now=None: True)
    async with sf() as s, s.begin():
        user = await s.get(User, uid, with_for_update=True)
        user.career_points = 1_000
        got = await career.claim(s, user)
        assert any("+ 100 кредитов" in t for t in got)
        assert user.credits == 2 * economy.career_credits(500)
        # an upgrade made before credits existed is paid on the next visit
        card = (await get_lineup(s, uid))["LW"]
        await s.execute(update(UserCard).where(UserCard.id == card.id).values(level=2))
        assert await credits.sync(s, user) == sum(economy.CREDITS_UPGRADE[:2])
        assert await credits.sync(s, user) == 0


async def test_road_target_and_claim(session_factory):
    sf = session_factory
    uid = await new_player(sf, 7703)
    tid = economy.CREDIT_ROAD[0]
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        road = await credits.road(s, uid)
        assert [c.template.id for c in road] == list(economy.CREDIT_ROAD)
        assert len(road) == 30 and len({c.template.last_name for c in road}) == 30
        assert sum(c.template.collection == "tots" for c in road) == 6
        assert [c.price for c in road] == sorted(c.price for c in road)  # cheap to dear
        assert not {c.template.collection for c in road} & {"cap_hit", "career", "pass_plus"}
        with pytest.raises(GameError):
            await credits.claim(s, user)  # no target
        card = await credits.choose(s, user, tid)
        assert card.price == economy.CREDIT_PRICES[card.template.base_ovr]
        with pytest.raises(GameError):
            await credits.claim(s, user)  # not enough
        await credits.earn(s, uid, card.price + 50, "test:1", user)
        got = await credits.claim(s, user)
        assert got.template_id == tid
        assert user.credits == 50 and user.credit_target is None
        with pytest.raises(AlreadyDone):
            await credits.choose(s, user, tid)  # owned now
        n = await s.scalar(
            select(func.count())
            .select_from(UserCard)
            .where(UserCard.user_id == uid, UserCard.template_id == tid)
        )
        assert n == 1
    assert "tots" in economy.TRADE_LOCKED_COLLECTIONS


async def test_screen_renders(session_factory):
    sf = session_factory
    uid = await new_player(sf, 7704)
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        await credits.choose(s, user, economy.CREDIT_ROAD[-1])
        await credits.earn(s, uid, 700, "test:2", user)
        view = await credits.view(s, user)
        assert view.page == view.pages - 1  # opens on the page of the target
        first = await credits.view(s, user, 0)
        tpls = [c.template for _, c in view.shown]
    text = texts.credits_text(view)
    assert "700/2000" in text and "страница 5/5" in text
    assert len(texts.credits_text(first)) < 1024  # fits a photo caption
    cards = [_owned(UserCard(id=0, template_id=t.id, level=0, source=""), t) for t in tpls]
    assert rendering.render_cards(text, cards[::-1], "credits")[:2] == b"\xff\xd8"
    assert "cr_p_3" in str(keyboards.credits(view))
    assert "m:credits" in str(
        keyboards.shop(
            SimpleNamespace(
                gift_ready=False,
                gift_week=None,
                transfer_gift=None,
                hyper=(),
                live_free=None,
                plus_ready=False,
                offers=[],
                promo_left=None,
                cards=[],
                prices=[],
                bought=set(),
            ),
            [],
        )
    )
    assert "Цель: McDavid" in str(keyboards.credits(view))
