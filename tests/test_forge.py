"""«Кузня»: the season shop for runes and coins."""

from __future__ import annotations

from datetime import timedelta

import pytest
from sqlalchemy import select

from hockey_bot.bot.handlers import forge as screens
from hockey_bot.db.models import Pack, User, UserCard
from hockey_bot.game import economy, forge, nhlpass
from hockey_bot.game.errors import GameError
from hockey_bot.game.ledger import change_coins

from .test_pass_plus import player
from .test_pass_valhalla import DAY3, END, START

pytestmark = pytest.mark.db


async def _runes(s, uid: int, amount: int) -> None:
    await nhlpass.add_runes(s, uid, nhlpass.season_at(DAY3), amount)


async def test_buy_for_runes_and_coins(session_factory):
    sf = session_factory
    uid = await player(sf, 8201)
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        with pytest.raises(GameError):  # no runes yet
            await forge.buy(s, user, "legend", "runes", DAY3)
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        await _runes(s, uid, 1000)
        got = await forge.buy(s, user, "legend", "runes", DAY3)
        assert "BARKOV" in got.upper() or "Барков" in got
        assert await nhlpass.get_runes(s, uid, nhlpass.season_at(DAY3)) == 100
        with pytest.raises(GameError):  # one legend a player
            await forge.buy(s, user, "legend", "runes", DAY3)
        with pytest.raises(GameError):  # the legend is for runes only
            await forge.buy(s, user, "legend", "coins", DAY3)
        legend = await s.scalar(
            select(UserCard.id).where(
                UserCard.user_id == uid, UserCard.template_id == economy.VALHALLA_LEGEND
            )
        )
        assert legend is not None
        await change_coins(s, uid, 10_000, "test", "test:forge")
        before = (await s.get(User, uid)).coins
        await forge.buy(s, user, "lineup", "coins", DAY3)
        assert (await s.get(User, uid)).coins == before - economy.FORGE_ITEMS["lineup"][2]
    async with sf() as s:
        v = await forge.view(s, uid, DAY3)
        bought = {g.code: g.bought for g in v.goods}
        assert bought["legend"] == 1 and bought["lineup"] == 1 and v.runes == 100
        user = await s.get(User, uid)
        text = screens.screen_text(v, user)
        assert "Кузня" in text and "Руны: <b>100</b>" in text
        assert "fg_legend_r" not in str(screens.screen_kb(v))  # sold out for this player


async def test_limits_and_season_end(session_factory):
    sf = session_factory
    uid = await player(sf, 8202)
    limit = economy.FORGE_ITEMS["valhalla"][3]
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        await _runes(s, uid, 150 * (limit + 1))
        for _ in range(limit):
            await forge.buy(s, user, "valhalla", "runes", DAY3)
        with pytest.raises(GameError):
            await forge.buy(s, user, "valhalla", "runes", DAY3)
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        assert forge.open_season(END + timedelta(minutes=1)) is None or (
            forge.open_season(END + timedelta(minutes=1)).code != "s2"
        )
        assert forge.open_season(START - timedelta(minutes=1)) is None  # season 1: no Forge
        with pytest.raises(GameError):
            await forge.buy(s, user, "pick74", "runes", START - timedelta(minutes=1))


async def test_reward_already_there_rolls_the_price_back(session_factory):
    """After a test reset the opened choice keeps its key: no runes are taken for nothing."""
    from hockey_bot.game import testmode

    sf = session_factory
    uid = await player(sf, 8203)
    season = nhlpass.season_at(DAY3)
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        await _runes(s, uid, 300)
        await forge.buy(s, user, "valhalla", "runes", DAY3)
        pack = await s.scalar(
            select(Pack).where(
                Pack.user_id == uid, Pack.source_key == f"forge:{season.code}:valhalla:1"
            )
        )
        pack.status = "opened"  # the card was taken
        await testmode.reset(s, user, DAY3)
        await _runes(s, uid, 300)
    with pytest.raises(GameError):
        async with sf() as s, s.begin():
            await forge.buy(s, await s.get(User, uid), "valhalla", "runes", DAY3)
    async with sf() as s:
        assert await nhlpass.get_runes(s, uid, season) == 300


def test_buttons_name_the_good_and_the_price():
    v = forge.View(
        nhlpass.season_at(DAY3),
        0,
        [forge.Good("valhalla", "Карта Вальхаллы на выбор · 76", 150, 5000, 5, 0)],
    )
    labels = [b.text for row in screens.screen_kb(v).inline_keyboard for b in row]
    assert "Карта Вальхаллы на выбор · 76 · 150 рун" in labels
    assert "Карта Вальхаллы на выбор · 76 · 5000 монет" in labels
    assert "Карта Вальхаллы на выбор · 76" not in labels  # no label-only button
    styles = {b.style for row in screens.screen_kb(v).inline_keyboard for b in row}
    assert "success" not in styles


def test_shop_shows_every_kind_of_choice():
    from types import SimpleNamespace

    from hockey_bot.bot.handlers.collection import shop_choice_rows

    unopened = [SimpleNamespace(id=i, pack_type="pick74") for i in range(1, 7)]
    unopened.append(SimpleNamespace(id=7, pack_type="pick:valhalla"))
    rows = shop_choice_rows(unopened)
    assert rows[0][0] == 1 and rows[0][1].endswith("×6")
    assert (7, "Карта Вальхалла на выбор") in rows
