"""«Стартовый набор»: the first purchase only, once; an exclusive TOTS card and choices."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from urllib.parse import unquote

import pytest
from sqlalchemy import select

from hockey_bot.bot import keyboards, rendering, texts
from hockey_bot.db.models import Notice, Pack, User, UserCard
from hockey_bot.game import admin, economy, halloween, shop, starter
from hockey_bot.game.errors import GameError
from hockey_bot.paths import project_root

from .test_game_services import new_player

NOW = datetime(2026, 10, 20, 12, tzinfo=UTC)


def test_exclusive_is_in_the_catalog_with_images_and_untradable():
    cards = json.loads((project_root() / "data/catalog.json").read_text(encoding="utf-8"))["cards"]
    card = {c["id"]: c for c in cards}[economy.STARTER_EXCLUSIVE]
    assert card["collection"] == "tots_exclusive" and card["base_ovr"] == 79
    for level in range(6):
        path = project_root() / "data/season_cards" / rendering.asset_name(card["id"], level)
        assert path.exists()
    assert "tots_exclusive" in economy.TRADE_LOCKED_COLLECTIONS
    assert card["club"] in {c["club"] for c in cards if c["collection"] == "default"}
    # nothing random and no coins in a set sold for money
    assert all(kind in ("card", "pack") for kind, _ in economy.STARTER_PICKS)


def test_offer_screen_and_seller_button():
    assert not starter.is_on(datetime.fromisoformat(economy.STARTER_SALE_START) - timedelta(1))
    assert starter.is_on(NOW)
    text = texts.offer_text("starter")
    assert "199 ₽" in text and "первой покупки" in text
    assert rendering.render_summary(text, "offer")[:2] == b"\xff\xd8"
    buy = keyboards.offer("starter").inline_keyboard[0][0]
    assert buy.text == "Купить за 199 ₽" and "Стартовый набор" in unquote(buy.url)


@pytest.mark.db
async def test_first_buyer_gets_it_once(session_factory):
    sf = session_factory
    uid = await new_player(sf, 9701)
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        assert await starter.available(s, uid, NOW)
        view = await shop.view(s, user, NOW)
        assert view.offers[0].code == "starter"
        got_user, got = await admin.give_starter(s, 999, "9701")
        assert got_user.id == uid and len(got) == 5 and got[0].startswith("Эксклюзив")
        _, again = await admin.give_starter(s, 999, "9701")
        assert again == []  # a repeated command gives nothing
        assert not await starter.available(s, uid, NOW)
        assert "starter" not in [o.code for o in (await shop.view(s, user, NOW)).offers]
    async with sf() as s:
        owned = (await s.scalars(select(UserCard.template_id).where(UserCard.user_id == uid))).all()
        assert owned.count(economy.STARTER_EXCLUSIVE) == 1
        picks = (
            await s.scalars(
                select(Pack.pack_type).where(Pack.user_id == uid, Pack.source_key.like("starter:%"))
            )
        ).all()
        assert sorted(picks) == ["pick75", "pick75", "pick75", "pick:totw"]
        kinds = (await s.scalars(select(Notice.kind).where(Notice.user_id == uid))).all()
        assert kinds == ["starter_given"]


@pytest.mark.db
async def test_not_for_an_account_that_bought_before(session_factory):
    sf = session_factory
    uid = await new_player(sf, 9702)
    async with sf() as s, s.begin():
        await halloween.grant_bundle(s, await s.get(User, uid), "sold")
    async with sf() as s, s.begin():
        assert await starter.bought_before(s, uid)
        assert not await starter.available(s, uid, NOW)
        with pytest.raises(GameError, match="только для первой покупки"):
            await admin.give_starter(s, 999, "9702")


@pytest.mark.db
async def test_offer_screen_rechecks_the_first_purchase(session_factory, monkeypatch):
    from hockey_bot.bot.callbacks import MenuCb

    monkeypatch.setattr(economy, "STARTER_SALE_START", "2026-01-01T00:00:00+00:00")

    from .test_e2e_bot import make_world, onboard

    tg, bot, dp, runner, settings = await make_world(session_factory)
    try:
        anna = await onboard(tg, dp, bot, 9703, "Анна", "Играть за НХЛ")
        await anna.send("/menu")
        menu = tg.last(9703)
        await anna.press(menu, MenuCb(action="offer_starter").pack())
        assert "Стартовый набор" in tg.last(9703).text  # a first buyer sees the offer
        async with session_factory() as s, s.begin():
            uid = await s.scalar(select(User.id).where(User.tg_id == 9703))
            await halloween.grant_bundle(s, await s.get(User, uid), "sold")
        answer = await anna.press(tg.last(9703), MenuCb(action="offer_starter").pack())
        assert answer and "только для первой покупки" in answer
    finally:
        await runner.stop()
