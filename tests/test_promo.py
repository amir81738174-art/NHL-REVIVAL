"""Promo codes of bloggers: one card per account, activation limit, link before the side choice."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest
from sqlalchemy import select

from hockey_bot.bot.rendering import asset_name
from hockey_bot.db.models import User, UserCard
from hockey_bot.game import economy, promo
from hockey_bot.game.errors import AlreadyDone, GameError, NotFound
from hockey_bot.paths import project_root

from .test_game_services import new_player

NOW = datetime(2026, 10, 15, tzinfo=UTC)
CARD = "promo:KHL_SALAVAT_YULAEV_ZHAROVSKY"


def test_codes_point_to_promo_cards_with_images():
    cards = json.loads((project_root() / "data/catalog.json").read_text(encoding="utf-8"))["cards"]
    by_id = {c["id"]: c for c in cards}
    assert economy.PROMO_CODES["ZHARRIKK"]["limit"] == 100
    for code, spec in economy.PROMO_CODES.items():
        assert code == promo.normalize(code)
        card = by_id[spec["card"]]
        assert card["collection"] == "promo" and card["base_ovr"] == 74
        for level in range(6):
            assert (project_root() / "data/season_cards" / asset_name(spec["card"], level)).exists()
    assert "promo" in economy.TRADE_LOCKED_COLLECTIONS
    assert promo.parse("p_zharrikk") == "ZHARRIKK" and promo.parse("r_5") is None
    assert promo.link("nhlplay_bot", "ZHARRIKK") == "https://t.me/nhlplay_bot?start=p_ZHARRIKK"


async def _owned(s, uid):
    return (await s.scalars(select(UserCard.template_id).where(UserCard.user_id == uid))).all()


@pytest.mark.db
async def test_code_once_per_account_and_limit(session_factory, monkeypatch):
    monkeypatch.setitem(
        economy.PROMO_CODES, "TEST2", {"card": CARD, "blogger": "@t", "limit": 2, "until": None}
    )
    sf = session_factory
    ids = [await new_player(sf, 7101 + i) for i in range(3)]
    async with sf() as s, s.begin():
        first = await s.get(User, ids[0])
        await promo.redeem(s, first, " test2 ", NOW)
        assert CARD in await _owned(s, ids[0])
        with pytest.raises(AlreadyDone):
            await promo.redeem(s, first, "TEST2", NOW)
        await promo.redeem(s, await s.get(User, ids[1]), "TEST2", NOW)
        with pytest.raises(GameError, match="закончился"):
            await promo.redeem(s, await s.get(User, ids[2]), "TEST2", NOW)
        assert CARD not in await _owned(s, ids[2])
        with pytest.raises(NotFound):
            await promo.redeem(s, first, "NOPE", NOW)
        rows = {r.code: r for r in await promo.stats(s)}
        assert (rows["TEST2"].used, rows["TEST2"].limit) == (2, 2)


@pytest.mark.db
async def test_expired_code_and_link_before_the_side_choice(session_factory, monkeypatch):
    monkeypatch.setitem(
        economy.PROMO_CODES,
        "OLD",
        {"card": CARD, "blogger": "@t", "limit": 5, "until": "2026-10-01T00:00:00+00:00"},
    )
    sf = session_factory
    uid = await new_player(sf, 7111)
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        with pytest.raises(GameError, match="Срок"):
            await promo.redeem(s, user, "OLD", NOW)
        side = user.side
        user.side = None
        with pytest.raises(GameError, match="сторону"):
            await promo.redeem(s, user, "ZHARRIKK", NOW)
        await promo.remember(s, uid, "ZHARRIKK")
        user.side = side
        note = await promo.redeem_waiting(s, user, NOW)
        assert note and note.startswith("Промокод")
        assert CARD in await _owned(s, uid)
        assert await promo.redeem_waiting(s, user, NOW) is None  # used up


def test_menu_button_and_post_code():
    from hockey_bot.bot import keyboards
    from hockey_bot.bot.handlers import promo as promo_handlers

    assert "action=promo" in str(keyboards.main_menu()) or ":promo" in str(keyboards.main_menu())
    assert economy.PROMO_CODES["ZHAR97"]["card"] == CARD
    assert economy.PROMO_CODES["ZHAR97"]["limit"] == 100
    assert "<tg-emoji" in promo_handlers.ASK and "ZHAR97" in promo_handlers.ASK


@pytest.mark.db
async def test_promo_screen_takes_the_next_text_as_a_code(session_factory):
    from datetime import timedelta

    sf = session_factory
    uid = await new_player(sf, 7121)
    async with sf() as s, s.begin():
        assert not await promo.asking(s, uid, NOW)
        await promo.ask(s, uid, NOW)
        assert await promo.asking(s, uid, NOW + timedelta(minutes=5))
        assert not await promo.asking(s, uid, NOW + timedelta(minutes=promo.INPUT_MINUTES))
        await promo.stop_asking(s, uid)
        assert not await promo.asking(s, uid, NOW)


@pytest.mark.db
async def test_success_screen_renders_the_card(session_factory):
    from hockey_bot.bot import rendering
    from hockey_bot.bot.handlers import promo as promo_handlers

    await new_player(session_factory, 7131)
    tile = await promo_handlers._tile(session_factory, "zhar97")
    image = rendering.render_cards(promo_handlers.got_text("Жаровский"), [tile], "card")
    assert image and len(image) > 10_000
