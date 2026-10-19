"""HYPER cards: taken free once, +1 per 100 matches up to +10, then HYPER for coins."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest
from sqlalchemy import update

from hockey_bot.bot import keyboards, rendering, texts
from hockey_bot.db.models import User, UserCard
from hockey_bot.game import cards, economy, hyper, shop
from hockey_bot.game.errors import AlreadyDone, Forbidden, GameError, NotEnoughCoins
from hockey_bot.game.matches import (
    ability_of,
    create_match,
    export_for_replay,
    load_segments,
    use_ability,
)
from hockey_bot.paths import project_root
from hockey_bot.sim.engine import new_match_state, replay, simulate_segment
from hockey_bot.sim.sample import flat_lineup
from hockey_bot.sim.types import Lineup, Side, Tactic

from .test_game_services import TIMING, new_player, now, play_match_to_end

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
    await played(sf, uid, 60)
    async with sf() as s:
        card = await cards.get_card(s, uid, card.id)
        assert card.level == 2 and card.ovr == 72 and card.xp_needed is None
        assert "До +3: 15" in texts.card_details(card, False, None, 60)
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


def test_iron_captain_works_only_in_the_segment_it_is_switched_on():
    home, away = flat_lineup(76, "A"), flat_lineup(76, "B")
    captain = Lineup(
        tuple(
            p.__class__(**{**p.to_dict(), "gear": "iron_captain:1"}) if p.slot == "LD" else p
            for p in home.players
        )
    )
    state = new_match_state()
    plain = simulate_segment(state, home, away, Tactic.BALANCE, Tactic.BALANCE, 7)
    owned = simulate_segment(state, captain, away, Tactic.BALANCE, Tactic.BALANCE, 7)
    assert owned.state.to_dict() == plain.state.to_dict()  # the card alone changes nothing
    on = simulate_segment(state, captain, away, Tactic.BALANCE, Tactic.BALANCE, 7, {Side.HOME})
    assert on.state.home.fatigue < plain.state.home.fatigue
    without = simulate_segment(state, home, away, Tactic.BALANCE, Tactic.BALANCE, 7, {Side.HOME})
    assert without.state.to_dict() == plain.state.to_dict()  # no card: the switch does nothing


async def test_once_per_match_button_and_replay(session_factory):
    sf = session_factory
    a, b = await new_player(sf, 8811), await new_player(sf, 8812, "KHL")
    async with sf() as s, s.begin():
        card = await hyper.take(s, a, PANIN)
        await s.execute(update(UserCard).where(UserCard.id == card.id).values(level=12))
        await cards.set_slot(s, a, "LD", card.id)
    t0 = now()
    async with sf() as s, s.begin():
        match = await create_match(s, a, b, "ranked", TIMING, t0, seed=91)
        mid, stage = match.id, match.stage
        assert ability_of(match, Side.HOME) == "iron_captain"
        assert ability_of(match, Side.AWAY) is None
        labels = [
            b.text
            for row in keyboards.tactics(mid, stage, "home", "iron_captain").inline_keyboard
            for b in row
        ]
        assert any("Железный капитан" in t for t in labels)
    with pytest.raises(Forbidden):
        async with sf() as s, s.begin():
            await use_ability(s, mid, b, stage, t0)
    async with sf() as s, s.begin():
        assert await use_ability(s, mid, a, stage, t0) == "iron_captain"
    with pytest.raises(AlreadyDone):
        async with sf() as s, s.begin():
            await use_ability(s, mid, a, stage, t0)
    match = await play_match_to_end(sf, mid, t0)
    assert match.abilities == {"home": 0}
    async with sf() as s:
        data = export_for_replay(match, await load_segments(s, mid))
    assert data["tactics"][0][2] == ["home"] and data["tactics"][1][2] == []
    home, away = Lineup.from_list(data["home_lineup"]), Lineup.from_list(data["away_lineup"])
    items = [(Tactic(t[0]), Tactic(t[1]), {Side(x) for x in t[2]}) for t in data["tactics"]]
    state, _ = replay(data["seed"], home, away, items)
    assert [state.home.score, state.away.score] == data["final_score"]


def test_quick_start_then_slow_growth():
    assert [hyper.level_for(n) for n in (0, 24, 25, 124, 125, 224, 225, 624, 625, 5000)] == [
        0,
        0,
        1,
        4,
        5,
        5,
        6,
        9,
        10,
        10,
    ]
