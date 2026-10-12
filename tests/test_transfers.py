"""Transfers collection: cards with images, the free card in the shop, transfer challenges."""

from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timedelta

import pytest
from sqlalchemy import select

from hockey_bot.bot import keyboards, texts
from hockey_bot.bot.announce import POSTS
from hockey_bot.bot.handlers import sbc as sbc_handlers
from hockey_bot.bot.rendering import asset_name
from hockey_bot.db.models import CardTemplate, User, UserCard
from hockey_bot.game import economy, sbc, shop, transfers
from hockey_bot.game.cards import COLLECTION_NAMES, add_card
from hockey_bot.game.errors import AlreadyDone, GameError
from hockey_bot.paths import project_root

from .test_game_services import new_player

GIFT_ON = datetime.fromisoformat(economy.TRANSFER_GIFT[0]) + timedelta(days=1)


def _catalog():
    return json.loads((project_root() / "data/catalog.json").read_text(encoding="utf-8"))["cards"]


def test_transfers_cards_have_images_and_default_club_names():
    cards = _catalog()
    found = [c for c in cards if c["collection"] == "transfers"]
    assert Counter(c["league"] for c in found) == {"KHL": 7, "NHL": 6}
    clubs = {(c["league"], c["club"]) for c in cards if c["collection"] == "default"}
    for c in found:
        assert (c["league"], c["club"]) in clubs  # same spelling as the default cards
        assert 72 <= c["base_ovr"] <= 76
        for level in range(6):
            assert (project_root() / "data/season_cards" / asset_name(c["id"], level)).exists()
    # every card has a challenge, and its old club exists in its league
    assert sorted(t for t, _, _, _ in economy.TRANSFER_SBC) == sorted(c["id"] for c in found)
    for tid, _, old, _ in economy.TRANSFER_SBC:
        assert (tid.split(":")[1][:3], old) in clubs
    assert "transfers:KHL_TORPEDO_DYBLENKO" in {c["id"] for c in found}
    assert COLLECTION_NAMES["transfers"] == "Transfers"


def test_gift_is_fixed_per_player_and_shown_before_taking():
    assert transfers.gift_card(5) == transfers.gift_card(5)
    assert len({transfers.gift_card(i) for i in range(200)}) == len(economy.TRANSFER_SBC)
    a, b = (datetime.fromisoformat(x) for x in economy.TRANSFER_GIFT)
    assert transfers.gift_on(a) and not transfers.gift_on(b)
    assert not transfers.gift_on(a - timedelta(seconds=1))
    assert any(p.code == "transfers" for p in POSTS)
    assert (project_root() / "data/announce/transfers.jpg").exists()


def test_transfer_challenge_conditions_and_list():
    spec = sbc.BY_CODE["trf_marchenko"]
    assert spec.group == "transfers" and spec.club == "COLUMBUS" and spec.league == "NHL"
    assert "Коламбус" in ", ".join(sbc.conditions(spec))
    assert sbc.reward_text(spec) == "карта Transfers · Кирилл Марченко"
    card = sbc.Card(1, "default:x", "X", 66, "LW", "NHL", "COLUMBUS", "Коламбус")
    other = sbc.Card(2, "default:y", "Y", 66, "C", "NHL", "TORONTO", "Торонто")
    pool = [card, other, sbc.Card(3, "default:z", "Z", 67, "D", "NHL", "COLUMBUS", "Коламбус")]
    assert sbc.autofill(spec, pool) is None  # only two Columbus cards
    pool.append(sbc.Card(4, "default:w", "W", 70, "G", "NHL", "COLUMBUS", "Коламбус"))
    assert {c.id for c in sbc.autofill(spec, pool)} == {1, 3, 4}
    rows = [sbc.Row(s, False, False, None) for s in sbc.SPECS]
    assert "Трансферные сборки" in sbc_handlers.list_text(rows, GIFT_ON)
    assert "Марченко" in sbc_handlers.transfers_text(rows)
    assert "tlist" in str(keyboards.sbc_list([], "Трансферы · 0/13"))


@pytest.mark.db
async def test_gift_once_and_in_the_shop(session_factory):
    sf = session_factory
    uid = await new_player(sf, 6801)
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        view = await shop.view(s, user, GIFT_ON)
        assert view.transfer_gift == transfers.gift_name(uid)
        assert "Подарок Transfers" in texts.shop_text(view, 0, GIFT_ON)
        assert "shop_trf" in str(keyboards.shop(view, []))
        await transfers.claim_gift(s, user, GIFT_ON)
        with pytest.raises(AlreadyDone):
            await transfers.claim_gift(s, user, GIFT_ON)
        assert (await shop.view(s, user, GIFT_ON)).transfer_gift is None
        owned = (await s.scalars(select(UserCard.template_id).where(UserCard.user_id == uid))).all()
        assert transfers.gift_card(uid) in owned
        after = datetime.fromisoformat(economy.TRANSFER_GIFT[1])
        with pytest.raises(GameError):
            await transfers.claim_gift(s, user, after)


@pytest.mark.db
async def test_transfer_challenge_hands_in_old_club_cards(session_factory):
    sf = session_factory
    uid = await new_player(sf, 6802)
    now = GIFT_ON
    async with sf() as s, s.begin():
        columbus = (
            await s.scalars(
                select(CardTemplate.id)
                .where(CardTemplate.collection == "default", CardTemplate.club == "COLUMBUS")
                .order_by(CardTemplate.id)
                .limit(3)
            )
        ).all()
        assert len(columbus) == 3
        for tid in columbus:
            await add_card(s, uid, tid, source="test")
        spec, cards, done = await sbc.proposal(s, uid, "trf_marchenko", now)
        assert cards and not done and all(c.club == "COLUMBUS" for c in cards)
        user = await s.get(User, uid)
        _, _, got = await sbc.complete(s, user, "trf_marchenko", sbc.selection_hash(cards), now)
        assert got
        owned = (await s.scalars(select(UserCard.template_id).where(UserCard.user_id == uid))).all()
        assert "transfers:NHL_TORONTO_MARCHENKO" in owned
        with pytest.raises(AlreadyDone):
            await sbc.complete(s, user, "trf_marchenko", "x", now)


def _plain_emoji(html: str) -> list[str]:
    """Emoji outside <tg-emoji> tags (premium emoji keep a plain fallback inside the tag)."""
    import re

    bare = re.sub(r"<tg-emoji[^>]*>.*?</tg-emoji>", "", html)
    return re.findall(r"[\U0001F000-\U0001FAFF☀-➿⭐⬜▫▪]", bare)


def test_transfers_texts_use_premium_emoji_only():
    from hockey_bot.bot.announce import transfers_text
    from hockey_bot.game import realsources

    assert realsources.ui_emoji_id("cards")  # the set is there, so icons are premium
    rows = [sbc.Row(s, i % 2 == 0, i % 3 == 0, None) for i, s in enumerate(sbc.SPECS)]
    for html in (transfers_text(), sbc_handlers.transfers_text(rows)):
        assert "<tg-emoji" in html and _plain_emoji(html) == []
