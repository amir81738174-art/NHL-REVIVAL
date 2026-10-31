"""«Кузня»: the season shop for runes and coins."""

from __future__ import annotations

from datetime import timedelta

import pytest
from sqlalchemy import select

from hockey_bot.bot.handlers import forge as screens
from hockey_bot.db.models import User, UserCard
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
