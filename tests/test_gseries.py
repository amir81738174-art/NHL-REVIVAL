"""«Пак Global Series»: one card of the three the player lacks, never twice, untradable."""

from __future__ import annotations

import random
from datetime import UTC, datetime

import pytest
from sqlalchemy import select

from hockey_bot.bot.creator_texts import notice
from hockey_bot.bot.rendering import asset_name
from hockey_bot.db.models import Notice, User, UserCard
from hockey_bot.game import admin, economy, gseries, shop
from hockey_bot.game.catalog_sync import load_catalog_file
from hockey_bot.game.errors import GameError
from hockey_bot.paths import project_root

from .test_game_services import new_player

NOW = datetime(2026, 11, 15, tzinfo=UTC)


def test_the_cards_are_in_the_catalog_and_drawn():
    by_id = {c["id"]: c for c in load_catalog_file()["cards"]}
    ours = [c for c in by_id.values() if c["collection"] == economy.GS_COLLECTION]
    assert sorted(c["id"] for c in ours) == sorted(economy.GS_CARDS)
    assert max(c["base_ovr"] for c in ours) == 83
    for template_id in economy.GS_CARDS:
        for level in range(economy.MAX_LEVEL + 1):
            assert (project_root() / "data/season_cards" / asset_name(template_id, level)).is_file()
    assert economy.GS_COLLECTION in economy.TRADE_LOCKED_COLLECTIONS
    assert any(p.startswith("gspack") for p in economy.PAID_GRANT_PREFIXES)


async def test_three_packs_give_the_whole_collection_then_refuse(session_factory):
    sf = session_factory
    uid = await new_player(sf, 7301)
    got = []
    for _ in range(3):
        async with sf() as s, s.begin():
            user = await s.get(User, uid)
            got.append(await gseries.grant(s, user, random.Random(1)))
    async with sf() as s:
        owned = (
            await s.scalars(
                select(UserCard.template_id).where(
                    UserCard.user_id == uid, UserCard.template_id.in_(economy.GS_CARDS)
                )
            )
        ).all()
        assert sorted(owned) == sorted(economy.GS_CARDS)  # no repeats
        assert not await gseries.available(s, uid, NOW)
        offers = await shop._offers_for(s, uid, NOW)
        assert "gs_pack" not in [o.code for o in offers]
        sent = (await s.scalars(select(Notice).where(Notice.kind == "gs_pack"))).all()
        assert len(sent) == 3
        assert "Global Series" in notice("gs_pack", sent[0].payload, None, None, None, {})
    with pytest.raises(GameError):
        async with sf() as s, s.begin():
            await admin.give_gs_pack(s, 1, str(7301))


async def test_the_offer_shows_while_a_card_is_missing(session_factory):
    sf = session_factory
    uid = await new_player(sf, 7302)
    async with sf() as s:
        assert await gseries.available(s, uid, NOW)
        assert not await gseries.available(s, uid, datetime(2026, 11, 13, tzinfo=UTC))
        assert "gs_pack" in [o.code for o in await shop._offers_for(s, uid, NOW)]
    async with sf() as s, s.begin():
        user, text = await admin.give_gs_pack(s, 1, str(7302))
        assert "OVR" in text
    async with sf() as s:
        assert len(await gseries.missing(s, uid)) == 2


def test_offer_screens():
    from hockey_bot.bot import keyboards, rendering, texts

    assert "Ахо" in texts.offer_text("gs_pack")
    buy = keyboards.offer("gs_pack").inline_keyboard[0][0]
    assert buy.text == "Купить за 150 ₽" and buy.url.startswith("https://t.me/")
    assert rendering.offer_art("gs_pack").size[0] == 1080
