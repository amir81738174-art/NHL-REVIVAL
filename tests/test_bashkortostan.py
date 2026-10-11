"""Bundle «Земля Салавата»: two exclusive fire cards, the Bashkortostan theme and coins."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from io import BytesIO

import pytest
from PIL import Image
from sqlalchemy import select

from hockey_bot.bot import keyboards, rendering, texts
from hockey_bot.db.models import User, UserCard
from hockey_bot.game import bashkortostan, economy, shop, themes
from hockey_bot.paths import project_root

from .test_game_services import new_player


def test_exclusives_are_in_the_catalog_with_images_and_untradable():
    cards = json.loads((project_root() / "data/catalog.json").read_text(encoding="utf-8"))["cards"]
    by_id = {c["id"]: c for c in cards}
    for template_id in economy.BS_BUNDLE_EXCLUSIVES:
        card = by_id[template_id]
        assert card["collection"] == "bashkortostan_exclusive"
        assert card["images"]["archive"] == "season_cards"
        images = project_root() / "data/season_cards"
        for level in range(6):
            assert (images / rendering.asset_name(template_id, level)).exists()
    assert "bashkortostan_exclusive" in economy.TRADE_LOCKED_COLLECTIONS
    # same club string as the default cards, so the exclusives keep their chemistry
    clubs = {c["club"] for c in cards if c["collection"] == "default"}
    assert all(by_id[t]["club"] in clubs for t in economy.BS_BUNDLE_EXCLUSIVES)


def test_sale_window_offer_and_screens(monkeypatch):
    a, b = (datetime.fromisoformat(x) for x in economy.BS_BUNDLE_SALE)
    assert bashkortostan.bundle_state(a - timedelta(seconds=1)) == "soon"
    assert bashkortostan.bundle_state(a) == "on"
    assert bashkortostan.bundle_state(b) == "over"
    monkeypatch.setattr(economy, "PAYMENTS_ON", False)
    assert all(o.code != "bs_bundle" for o in shop.offers(a))  # nothing sold before payments
    monkeypatch.setattr(economy, "PAYMENTS_ON", True)
    assert "bs_bundle" in [o.code for o in shop.offers(a)]
    assert "bs_bundle" not in [o.code for o in shop.offers(b)]
    text = texts.offer_text("bs_bundle")
    assert "Василевский" in text and "Жаровский" in text and "5000 монет" in text
    assert f"{economy.BS_BUNDLE_PRICE_RUB} ₽" in str(keyboards.offer("bs_bundle"))
    with Image.open(BytesIO(rendering.render_offer(text))) as art:
        assert art.width == rendering.WIDTH
    assert rendering.offer_banner("bs_bundle", 1000).size == (1000, 300)


@pytest.mark.db
async def test_bundle_gives_exclusives_coins_and_theme_once(session_factory):
    sf = session_factory
    uid = await new_player(sf, 6701)
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        coins = user.coins
        got = await bashkortostan.grant_bundle(s, user, "pay:1")
        assert len(got) == 4  # two exclusives, the coins, the theme
        assert await bashkortostan.grant_bundle(s, user, "pay:1") == []
        await s.refresh(user)
        assert user.coins == coins + economy.BS_BUNDLE_COINS
        assert await themes.owned(s, uid) == ["bashkortostan"]
        assert user.theme == "bashkortostan"
        owned = (await s.scalars(select(UserCard.template_id).where(UserCard.user_id == uid))).all()
        assert sorted(t for t in owned if t in economy.BS_BUNDLE_EXCLUSIVES) == sorted(
            economy.BS_BUNDLE_EXCLUSIVES
        )


def test_sale_dates_are_utc_midnights_in_moscow():
    for value in economy.BS_BUNDLE_SALE:
        moment = datetime.fromisoformat(value).astimezone(UTC) + timedelta(hours=3)
        assert (moment.hour, moment.minute) == (0, 0)
