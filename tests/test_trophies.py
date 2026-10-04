"""Card trophies: bands, match changes, total, leaderboard and the season cut."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest
from sqlalchemy import select, update

from hockey_bot.db.models import User, UserCard
from hockey_bot.game import economy, stats, trophies
from hockey_bot.game.matches import create_match

from .test_game_services import TIMING, new_player, now, play_match_to_end


def test_higher_trophies_are_harder():
    gains = [economy.trophy_band(t)[0] for t in range(0, 1001, 10)]
    losses = [economy.trophy_band(t)[1] for t in range(0, 1001, 10)]
    assert gains == sorted(gains, reverse=True) and losses == sorted(losses)
    assert economy.trophy_delta(0, won=False) == 0
    assert economy.trophy_delta(998, won=True) == 2  # capped at TROPHY_MAX
    assert economy.trophy_delta(650, won=False, overtime=True) == -3
    assert economy.trophy_delta(60, won=False) == -1


@pytest.mark.db
async def test_ranked_match_moves_card_trophies(session_factory):
    sf = session_factory
    a = await new_player(sf, 8801)
    b = await new_player(sf, 8802, "KHL")
    t0 = now()
    async with sf() as s, s.begin():
        mid = (await create_match(s, a, b, "ranked", TIMING, t0, seed=77)).id
    m = await play_match_to_end(sf, mid, t0)
    winner = m.winner_user_id
    side = "home" if winner == m.home_user_id else "away"
    cups = m.rewards[side]["trophies"]
    assert cups["delta"] == 6 * economy.TROPHY_BANDS[0][1] and cups["total"] == cups["delta"]
    loser_side = "away" if side == "home" else "home"
    assert m.rewards[loser_side]["trophies"]["delta"] == 0
    async with sf() as s:
        top = await stats.leaderboard(s, 10)
        assert top[0][0].id == winner and top[0][1] == cups["total"]
        assert await stats.rank_of(s, await s.get(User, winner)) == 1


@pytest.mark.db
async def test_friendly_match_keeps_trophies(session_factory):
    sf = session_factory
    a = await new_player(sf, 8811)
    b = await new_player(sf, 8812)
    t0 = now()
    async with sf() as s, s.begin():
        mid = (await create_match(s, a, b, "friendly", TIMING, t0, seed=5)).id
    m = await play_match_to_end(sf, mid, t0)
    assert "trophies" not in m.rewards["home"] and "trophies" not in m.rewards["away"]


@pytest.mark.db
async def test_season_cut_pays_coins_once(session_factory):
    sf = session_factory
    uid = await new_player(sf, 8821)
    async with sf() as s, s.begin():
        card_id = await s.scalar(select(UserCard.id).where(UserCard.user_id == uid).limit(1))
        await s.execute(update(UserCard).where(UserCard.id == card_id).values(trophies=500))
        coins = (await s.get(User, uid)).coins
    end = datetime.fromisoformat(economy.NHL_PASS_SEASONS[0][3])
    async with sf() as s, s.begin():
        assert await trophies.season_reset(s, end - timedelta(minutes=1)) == []
    async with sf() as s, s.begin():
        done = [r for r in await trophies.season_reset(s, end) if r[0] == uid]
    assert done == [(uid, 100, economy.NHL_PASS_SEASONS[0][0])]
    async with sf() as s, s.begin():
        assert not [r for r in await trophies.season_reset(s, end) if r[0] == uid]
    async with sf() as s:
        assert (await s.get(UserCard, card_id)).trophies == 400
        assert (await s.get(User, uid)).coins == coins + 100
