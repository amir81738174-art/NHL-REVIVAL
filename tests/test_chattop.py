"""Daily chat top-3: counting, only bot players, admins excluded, paid once."""

from __future__ import annotations

from datetime import date

import pytest

from hockey_bot.bot.chattop import top_text
from hockey_bot.db.models import User
from hockey_bot.game import chattop, economy

from .test_game_services import new_player

pytestmark = pytest.mark.db


async def test_top3_paid_once(session_factory):
    sf = session_factory
    ids = [await new_player(sf, 7400 + i) for i in range(5)]
    day = date(2026, 10, 6)
    async with sf() as s, s.begin():
        tg = {uid: (await s.get(User, uid)).tg_id for uid in ids}
        plan = {ids[0]: 30, ids[1]: 25, ids[2]: 20, ids[3]: 5, ids[4]: 40}  # ids[4] is an admin
        for uid, n in plan.items():
            for _ in range(n):
                await chattop.record(s, tg[uid], f"p{uid}", day)
        for _ in range(50):
            await chattop.record(s, 999_000_111, "not a player", day)
        coins = {uid: (await s.get(User, uid)).coins for uid in ids}
    async with sf() as s, s.begin():
        top = await chattop.finish(s, day, {tg[ids[4]]})
        assert [p.user.id for p in top] == ids[:3]
        assert [p.messages for p in top] == [30, 25, 20]
        assert await chattop.finish(s, day, {tg[ids[4]]}) is None  # never twice
    async with sf() as s:
        for place, uid in enumerate(ids[:3], 1):
            reward = dict(economy.CHAT_TOP_REWARDS[place])["coins"]
            assert (await s.get(User, uid)).coins == coins[uid] + reward
        assert (await s.get(User, ids[3])).coins == coins[ids[3]]
    assert "Топ чата" in top_text(day, top, final=True)
    assert "Никто" in top_text(day, [], final=True)


def test_counts_filter():
    assert not chattop.counts("ок", False)
    assert chattop.counts("привет", False)
    assert chattop.counts(None, True)
