"""Event «Steampunk»: gears, pack, equipment in the sim, upgrades, craft and the bundle."""

from __future__ import annotations

import random
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select

from hockey_bot.bot import keyboards, rendering, texts
from hockey_bot.db.models import CardTemplate, Pack, User, UserCard
from hockey_bot.game import economy, packs, steampunk
from hockey_bot.game.cards import get_lineup, require_full_lineup
from hockey_bot.game.errors import GameError
from hockey_bot.sim.engine import replay
from hockey_bot.sim.types import Lineup, Tactic

from .test_game_services import new_player

pytestmark = pytest.mark.db


@pytest.fixture
def live(monkeypatch):
    now = datetime.now(UTC)
    monkeypatch.setattr(economy, "SP_START", (now - timedelta(days=1)).isoformat())
    monkeypatch.setattr(economy, "SP_END", (now + timedelta(days=5)).isoformat())
    monkeypatch.setattr(
        economy, "SP_BUNDLE_SALE", ((now - timedelta(days=2)).isoformat(), economy.SP_END)
    )
    return now


async def test_gears_from_matches_with_daily_cap(session_factory, live):
    sf = session_factory
    uid = await new_player(sf, 6601)
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        first = await steampunk.on_match(s, user, 1, True, live)
        assert first == {"gears": economy.SP_GEARS_WIN, "left": 24}
        assert await steampunk.on_match(s, user, 1, True, live) is None  # once per match
        for m in range(2, 26):
            await steampunk.on_match(s, user, m, False, live)
        capped = await steampunk.on_match(s, user, 99, True, live)
        assert capped == {"gears": 0, "left": 0}
        w = await steampunk.wallet(s, uid)
        assert w.gears == economy.SP_GEARS_WIN + 24 * economy.SP_GEARS_LOSS
        tomorrow = await steampunk.on_match(s, user, 100, True, live + timedelta(days=1))
        assert tomorrow["gears"] == economy.SP_GEARS_WIN


async def test_no_gears_outside_the_event(session_factory):
    sf = session_factory
    uid = await new_player(sf, 6602)
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        assert await steampunk.on_match(s, user, 1, True, datetime(2026, 11, 1, tzinfo=UTC)) is None


async def test_pack_slot_and_card_odds(session_factory, live):
    sf = session_factory
    uid = await new_player(sf, 6603)
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        with pytest.raises(GameError):
            await steampunk.buy_pack(s, user, live)  # no gears yet
        await steampunk._add(s, uid, gears=economy.SP_PACK_PRICE * 40)
        extras, cols = [], []
        for i in range(40):
            pack_id = await steampunk.buy_pack(s, user, live)
            opened = await packs.open_pack(s, uid, pack_id, random.Random(i))
            assert len(opened.cards) == 1 and len(opened.extras) == 1
            extras.append(opened.extras[0])
            cols.append(opened.cards[0].collection)
        assert (await steampunk.wallet(s, uid)).gears >= 0
        assert any(e == "Чертёж" for e in extras)
        assert any(e.startswith(("Снаряжение", "Повтор")) for e in extras)
        assert "default" in cols  # Steampunk is not guaranteed
        w = await steampunk.wallet(s, uid)
        assert w.blueprints == sum(e == "Чертёж" for e in extras)


async def test_pack_waits_for_the_start(session_factory, monkeypatch):
    sf = session_factory
    uid = await new_player(sf, 6604)
    future = datetime.now(UTC) + timedelta(days=3)
    monkeypatch.setattr(economy, "SP_START", future.isoformat())
    async with sf() as s, s.begin():
        pack_id = await packs.grant_pack(s, uid, "steampunk", "test:sp")
        with pytest.raises(GameError):
            await packs.open_pack(s, uid, pack_id)


async def test_duplicates_upgrade_and_gear_in_the_line(session_factory, live):
    sf = session_factory
    uid = await new_player(sf, 6605)
    async with sf() as s, s.begin():
        assert "Сталь" in await steampunk.drop_gear(s, uid, "steam_shot", 1)
        assert "Повтор" in await steampunk.drop_gear(s, uid, "steam_shot", 1)
        assert (await steampunk.wallet(s, uid)).gears == economy.SP_DUPLICATE_GEARS
        assert "улучшение" in await steampunk.drop_gear(s, uid, "steam_shot", 2)
        await steampunk.drop_gear(s, uid, "lucky_gear", 1)
        await steampunk.drop_gear(s, uid, "boiler_mask", 1)
        with pytest.raises(GameError):
            await steampunk.upgrade(s, uid, "lucky_gear")  # 10 gears < 40
        await steampunk._add(s, uid, gears=200)
        assert await steampunk.upgrade(s, uid, "lucky_gear") == 2
        lineup = await get_lineup(s, uid)
        c, g = lineup["C"], lineup["G"]
        outside = await s.scalar(
            select(UserCard.id).where(
                UserCard.user_id == uid, UserCard.id.not_in([x.id for x in lineup.values()])
            )
        )
        if outside:
            with pytest.raises(GameError):
                await steampunk.equip(s, uid, "steam_shot", outside)
        await steampunk.equip(s, uid, "steam_shot", c.id)
        await steampunk.equip(s, uid, "lucky_gear", g.id)
        with pytest.raises(GameError):
            await steampunk.equip(s, uid, "boiler_mask", lineup["LW"].id)  # 2 at most
        await steampunk.equip(s, uid, "boiler_mask", c.id)  # replaces the piece on that card
        worn = await steampunk.worn(s, uid)
        assert worn == {c.id: "boiler_mask:1", g.id: "lucky_gear:2"}
        sim = await require_full_lineup(s, uid)
        assert sim.gear == {"boiler_mask": 1, "lucky_gear": 2}
        stored = Lineup.from_list(sim.to_list())
        assert stored.gear == sim.gear
        user = await s.get(User, uid)
        got = await steampunk.on_match(s, user, 7, True, live)
        assert got["gears"] == round(economy.SP_GEARS_WIN * 1.15)


async def test_gear_burns_after_the_event(session_factory, live, monkeypatch):
    sf = session_factory
    uid = await new_player(sf, 6606)
    async with sf() as s, s.begin():
        await steampunk.drop_gear(s, uid, "steam_shot", 3)
        lineup = await get_lineup(s, uid)
        await steampunk.equip(s, uid, "steam_shot", lineup["C"].id)
        assert (await require_full_lineup(s, uid)).gear == {"steam_shot": 3}
        monkeypatch.setattr(economy, "SP_END", (live - timedelta(hours=1)).isoformat())
        assert (await require_full_lineup(s, uid)).gear == {}


async def test_craft_once_and_untradable(session_factory, live):
    sf = session_factory
    uid = await new_player(sf, 6607)
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        with pytest.raises(GameError):
            await steampunk.craft(s, user, 0)
        await steampunk._add(s, uid, gears=1000, blueprints=30)
        text = await steampunk.craft(s, user, 2)
        assert "Ткачук" in text or "Tkachuk" in text
        with pytest.raises(GameError):
            await steampunk.craft(s, user, 2)
        w = await steampunk.wallet(s, uid)
        assert (w.gears, w.blueprints) == (750, 20)
        tpl = await s.get(CardTemplate, economy.SP_CRAFT[2][0])
        assert tpl.base_ovr == 80 and not tpl.in_packs
    assert "steampunk_craft" in economy.TRADE_LOCKED_COLLECTIONS


async def test_bundle_three_cards_two_packs(session_factory, live):
    sf = session_factory
    uid = await new_player(sf, 6608)
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        got = await steampunk.grant_bundle(s, user, "pay:1", random.Random(3))
        assert len(got) == economy.SP_BUNDLE_CARDS + 1
        assert await steampunk.grant_bundle(s, user, "pay:1") == []
        cards = (
            await s.scalars(
                select(UserCard.template_id).where(
                    UserCard.user_id == uid, UserCard.template_id.like("steampunk:%")
                )
            )
        ).all()
        assert len(set(cards)) == economy.SP_BUNDLE_CARDS
        n = await s.scalar(
            select(func.count())
            .select_from(Pack)
            .where(Pack.user_id == uid, Pack.pack_type == "steampunk")
        )
        assert n == economy.SP_BUNDLE_PACKS


async def test_mythic_trophy_blueprint(session_factory, live):
    sf = session_factory
    uid = await new_player(sf, 6609)
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        assert await steampunk.on_mythic_trophy(s, user, "trophy:x:1", live)
        assert await steampunk.on_mythic_trophy(s, user, "trophy:x:1", live) is None
        assert (await steampunk.wallet(s, uid)).blueprints == 1


def _line(gear: str = "") -> Lineup:
    from hockey_bot.sim.sample import flat_lineup

    base = flat_lineup(75)
    if not gear:
        return base
    import dataclasses

    players = tuple(dataclasses.replace(p, gear=gear) if p.slot == "C" else p for p in base.players)
    return Lineup(players)


def test_gear_free_lines_replay_exactly():
    a = replay(7, _line(), _line(), [(Tactic.BALANCE, Tactic.PRESSURE)] * 6)
    b = replay(7, _line(), _line(), [(Tactic.BALANCE, Tactic.PRESSURE)] * 6)
    assert a[0].to_dict() == b[0].to_dict()


def test_gear_effect_is_small():
    """Gold steam shot + clockwork: a few percent of wins, not a different game."""
    wins = {"": 0, "x": 0}
    n = 400
    for key, gear in (("", ""), ("x", "clockwork:3")):
        for seed in range(n):
            home = _line(gear)
            state, _ = replay(seed, home, _line(), [(Tactic.BALANCE, Tactic.BALANCE)] * 6)
            wins[key] += state.winner is not None and state.winner.value == "home"
    diff = (wins["x"] - wins[""]) / n
    assert -0.02 <= diff <= 0.08


def test_screens_render(live):
    view = steampunk.View(True, 135, 4, 7, [("steam_shot", 3, "Hischier")], set())
    for text, kind in (
        (texts.steampunk_text(view, live), "steampunk"),
        (texts.steampunk_gear_text(view), "sp_gear"),
        (texts.steampunk_item_text("steam_shot", 2, None), "sp_gear"),
        (texts.steampunk_bundle_text("on"), "steampunk"),
    ):
        assert rendering.render_summary(text, kind)[:2] == b"\xff\xd8"
    assert "Стимпанк" in str(keyboards.main_menu())
    assert "Купить пак" in str(keyboards.steampunk(True, "on"))
