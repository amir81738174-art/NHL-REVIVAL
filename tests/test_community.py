"""Community event: chat total within the event days, steps for every player, paid once."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from hockey_bot.bot import texts
from hockey_bot.bot.community_sync import pin_text, step_text
from hockey_bot.db.models import User
from hockey_bot.game import community, economy

from .test_game_services import new_player

pytestmark = pytest.mark.db


async def test_total_steps_and_rewards(session_factory, monkeypatch):
    sf = session_factory
    monkeypatch.setattr(
        economy, "COMMUNITY_STEPS", ((3, (("coins", 1000),)), (6, (("pack", "standard"),)))
    )
    a = await new_player(sf, 7701)
    b = await new_player(sf, 7702)
    first = (community.start() + community.MSK).date()
    async with sf() as s, s.begin():
        for _ in range(4):
            await community.record(s, 1, "x", first)
        await community.record(s, 1, "x", first - timedelta(days=1))  # before the event
        await community.record(s, 1, "x", date(2030, 1, 1))  # after
        assert await community.total(s) == 4
        assert community.reached(4) == [0]
        coins = (await s.get(User, a)).coins
        pending = await community.pending_users(s, 0)
        assert {u.id for u in pending} >= {a, b}
        user = await s.get(User, a)
        assert await community.grant(s, user, 0) is True
        assert await community.grant(s, user, 0) is False
        assert (await s.get(User, a)).coins == coins + 1000
        assert a not in {u.id for u in await community.pending_users(s, 0)}


def test_texts():
    lines = texts.community_lines(12_345, [0])
    assert "12 345 / 100 000" in lines[0]
    assert "Ивент чата" in pin_text(12_345, [0], True)
    assert "10 000" in step_text(0)
    assert community.counts("ок", False) and not community.counts("к", False)


def test_render_picture():
    from hockey_bot.bot.community_sync import picture, targets

    assert picture(0, None)[:2] == b"\xff\xd8"
    assert picture(60_000, 2)[:2] == b"\xff\xd8"
    assert set(targets()) == {"@nhl_card", "@nexcoreteam"}
