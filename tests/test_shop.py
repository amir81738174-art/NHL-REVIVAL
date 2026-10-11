"""Shop: daily cards shown before buying, a free daily gift, FACEOFF+ bonuses, offers."""

from __future__ import annotations

import random
from datetime import UTC, datetime, timedelta

import pytest

from hockey_bot.bot import keyboards, rendering, texts
from hockey_bot.db.models import User
from hockey_bot.game import admin, economy, packs, shop
from hockey_bot.game.errors import AlreadyDone, GameError

from .test_game_services import new_player

pytestmark = pytest.mark.db
NOW = datetime(2026, 10, 15, 12, tzinfo=UTC)


async def test_daily_cards_same_for_everyone_and_change_at_midnight(session_factory):
    sf = session_factory
    async with sf() as s:
        a = await shop.daily_cards(s, NOW, False)
        b = await shop.daily_cards(s, NOW + timedelta(hours=8), False)  # 23:00 MSK, same day
        c = await shop.daily_cards(s, NOW + timedelta(hours=10), False)  # next MSK day
        p = await shop.daily_cards(s, NOW, True)
    assert [t.id for t in a] == [t.id for t in b]
    assert [t.id for t in a] != [t.id for t in c]
    assert len(a) == len(economy.SHOP_DAILY_SLOTS) and len(p) == len(a) + 1
    for t, (lo, hi) in zip(a, economy.SHOP_DAILY_SLOTS, strict=True):
        assert lo <= t.base_ovr <= hi


async def test_buy_daily_card_once(session_factory):
    sf = session_factory
    uid = await new_player(sf, 5501)
    async with sf() as s, s.begin():
        await admin.give_coins(s, 999, "5501", 20000)
        user = await s.get(User, uid)
        cards = await shop.daily_cards(s, NOW, False)
        before = user.coins
        card, price = await shop.buy_daily(s, user, 0, NOW)
        assert card.template_id == cards[0].id
        assert price == shop.card_price(cards[0].base_ovr)
        with pytest.raises(AlreadyDone):
            await shop.buy_daily(s, user, 0, NOW)
        with pytest.raises(GameError):
            await shop.buy_daily(s, user, 3, NOW)  # the 4th card is FACEOFF+ only
        assert (await s.get(User, uid)).coins == before - price
        assert await shop.bought_today(s, uid, NOW) == {0}


async def test_daily_gift_once_and_plus_bonus(session_factory):
    sf = session_factory
    uid = await new_player(sf, 5502)
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        got = await shop.daily_gift(s, user, NOW, random.Random(1))
        assert got
        with pytest.raises(AlreadyDone):
            await shop.daily_gift(s, user, NOW)
        with pytest.raises(GameError):
            await shop.plus_bonus(s, user, NOW)
        await admin.give_plus(s, 999, "5502", 30, NOW - timedelta(days=1))
        got = await shop.plus_bonus(s, user, NOW)
        assert got[0] == f"{economy.PLUS_DAILY_COINS} монет" and len(got) == 2
        with pytest.raises(AlreadyDone):
            await shop.plus_bonus(s, user, NOW)
        weekly = [
            p for p in await packs.list_unopened(s, uid) if p.source_key.startswith("plusweek")
        ]
        assert weekly and packs.full_list(weekly[0])  # paid: the whole list


async def test_free_reward_offers_three_cards_bought_shows_all(session_factory):
    sf = session_factory
    uid = await new_player(sf, 5503)
    async with sf() as s, s.begin():
        free = await packs.grant_pack(s, uid, "standard", "trophy:x:6")
        await admin.give_coins(s, 999, "5503", 5000)
        bought = await packs.buy_pack_with_coins(s, uid, "k1", "standard")
        p_free = await packs.get_pack(s, uid, free)
        p_bought = await packs.get_pack(s, uid, bought)
        three = await packs.eligible(s, uid, p_free)
        assert len(three) == 3 and three == await packs.eligible(s, uid, p_free)
        assert len(await packs.eligible(s, uid, p_bought)) > 3
        await packs.pick(s, uid, free, three[0].id)
        await s.refresh(p_free)
        assert len(await packs.eligible(s, uid, p_free)) == 3  # a new trio for the next pick


def test_shop_screens_render(monkeypatch):
    when = datetime(2026, 10, 12, tzinfo=UTC)
    # only the hand-sold bundle is shown while the payment provider is off
    assert [o.code for o in shop.offers(when)] == ["bs_bundle"]
    assert "Ранний доступ" not in str(keyboards.halloween(False, False, "on"))
    monkeypatch.setattr(economy, "PAYMENTS_ON", True)
    offers = shop.offers(when)
    assert [o.code for o in offers] == ["bs_bundle", "hw_bundle", "plus"]
    for code in ("hw_bundle", "sp_bundle", "bs_bundle", "plus", "cap_hit"):
        assert rendering.render_summary(texts.offer_text(code), "offer")[:2] == b"\xff\xd8"
        assert "доступно позже" in str(keyboards.offer(code)) or code == "plus"
    assert "больше" in texts.plus_text(None)
