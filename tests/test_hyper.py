"""HYPER cards: taken free once, +1 per 100 matches up to +10, then HYPER for coins."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest
from sqlalchemy import update

from hockey_bot.bot import keyboards, rendering, texts
from hockey_bot.db.models import User
from hockey_bot.game import cards, economy, hyper, shop
from hockey_bot.game.errors import AlreadyDone, Forbidden, GameError, NotEnoughCoins
from hockey_bot.paths import project_root
from hockey_bot.sim.engine import simulate_segment
from hockey_bot.sim.sample import flat_lineup
from hockey_bot.sim.types import Lineup, Tactic

from .test_game_services import new_player

PANIN = "hyper:KHL_SALAVAT_YULAEV_11_PANIN"


def test_card_is_in_the_catalog_with_every_level_picture():
    catalog = json.loads((project_root() / "data/catalog.json").read_text(encoding="utf-8"))
    card = next(c for c in catalog["cards"] if c["id"] == PANIN)
    assert card["collection"] == "hyper" and card["base_ovr"] == 70
    assert "hyper" in economy.TRADE_LOCKED_COLLECTIONS
    images = project_root() / "data/season_cards"
    for level in [*range(economy.HYPER_MAX_LEVEL + 1), economy.HYPER_LEVEL]:
        assert (images / rendering.asset_name(PANIN, level)).exists()


async def played(sf, uid: int, n: int) -> None:
    async with sf() as s, s.begin():
        await s.execute(update(User).where(User.id == uid).values(matches_played=n))
        await hyper.on_match(s, uid, n)


async def test_take_once_grow_by_matches_then_hyper_for_coins(session_factory):
    sf = session_factory
    uid = await new_player(sf, 8801)
    now = datetime.now(UTC)
    async with sf() as s:
        view = await shop.view(s, await s.get(User, uid), now)
        assert [t for _, t in view.hyper] == [economy.HYPER_CARDS[PANIN]["title"]]
    async with sf() as s, s.begin():
        card = await hyper.take(s, uid, PANIN)
        assert card.ovr == 70 and card.level == 0 and card.ability == ""
    with pytest.raises(AlreadyDone):
        async with sf() as s, s.begin():
            await hyper.take(s, uid, PANIN)
    async with sf() as s:
        assert (await shop.view(s, await s.get(User, uid), now)).hyper == ()

    # +1 per 100 matches after taking it, never above +10; coins and XP do not upgrade it
    await played(sf, uid, 250)
    async with sf() as s:
        card = await cards.get_card(s, uid, card.id)
        assert card.level == 2 and card.ovr == 72 and card.xp_needed is None
        assert "До +3: 50" in texts.card_details(card, False, None, 250)
        labels = [
            b.text for row in keyboards.card_actions(card, False).inline_keyboard for b in row
        ]
        assert not any("Улучшить" in t or "HYPER" in t for t in labels)
    with pytest.raises(GameError, match="растёт сама"):
        async with sf() as s, s.begin():
            await cards.upgrade_card(s, uid, card.id, 2)
    with pytest.raises(Forbidden):  # HYPER only at +10
        async with sf() as s, s.begin():
            await hyper.hypercharge(s, uid, card.id)
    await played(sf, uid, 5000)
    async with sf() as s:
        card = await cards.get_card(s, uid, card.id)
        assert card.level == economy.HYPER_MAX_LEVEL and card.ovr == 80 and not card.hyper_ready
        labels = [
            b.text for row in keyboards.card_actions(card, False).inline_keyboard for b in row
        ]
        assert any("HYPER" in t for t in labels)

    price = economy.HYPER_CARDS[PANIN]["price"]
    with pytest.raises(NotEnoughCoins):
        async with sf() as s, s.begin():
            await hyper.hypercharge(s, uid, card.id)
    async with sf() as s, s.begin():
        await s.execute(update(User).where(User.id == uid).values(coins=price + 100))
    async with sf() as s, s.begin():
        card = await hyper.hypercharge(s, uid, card.id)
        assert card.hyper_ready and card.ovr == 82 and card.ability == "iron_captain:1"
        assert card.as_player("LD").gear == "iron_captain:1"
    with pytest.raises(AlreadyDone):
        async with sf() as s, s.begin():
            await hyper.hypercharge(s, uid, card.id)
    await played(sf, uid, 6000)  # growth never takes HYPER back
    async with sf() as s:
        card = await cards.get_card(s, uid, card.id)
        assert card.level == economy.HYPER_LEVEL
        assert (await s.get(User, uid)).coins == 100
        assert "способность «Железный капитан»" in texts.card_details(card, False, None, 6000)


def test_iron_captain_slows_fatigue_and_lines_without_it_play_as_before():
    home, away = flat_lineup(76, "A"), flat_lineup(76, "B")
    captain = Lineup(
        tuple(
            p.__class__(**{**p.to_dict(), "gear": "iron_captain:1"}) if p.slot == "LD" else p
            for p in home.players
        )
    )
    from hockey_bot.sim.engine import new_match_state

    plain = simulate_segment(new_match_state(), home, away, Tactic.BALANCE, Tactic.BALANCE, 7)
    again = simulate_segment(new_match_state(), home, away, Tactic.BALANCE, Tactic.BALANCE, 7)
    assert plain.state.home.fatigue == again.state.home.fatigue
    with_it = simulate_segment(new_match_state(), captain, away, Tactic.BALANCE, Tactic.BALANCE, 7)
    assert with_it.state.home.fatigue < plain.state.home.fatigue
