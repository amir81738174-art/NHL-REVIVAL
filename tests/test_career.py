"""«Путь в Зал славы»: career points, retro rewards for players who farmed before, leaderboards."""

from __future__ import annotations

import pytest
from sqlalchemy import func, select

from hockey_bot.db.models import CardTemplate, Pack, User, UserCard
from hockey_bot.game import career, economy, trades
from hockey_bot.game.cards import _owned

from .test_game_services import new_player

pytestmark = pytest.mark.db


def test_ranks_and_steps():
    assert career.rank_of(0) == "Дворовый лёд"
    assert career.rank_of(15_000) == "Основа"
    assert career.rank_of(100_000) == "Зал славы"
    assert economy.CAREER_STEPS[-1][0] == 100_000
    needs = [n for n, _, _ in economy.CAREER_STEPS]
    assert needs == sorted(needs) and len(set(needs)) == len(needs)


async def test_retro_claim_and_exclusive_is_untradable(session_factory):
    sf = session_factory
    uid = await new_player(sf, 7801)
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        user.career_points = 5_200  # farmed before the road appeared
        got = await career.claim(s, user)
        assert len(got) == 7  # steps 500 … 5 000
        assert await career.claim(s, user) == []  # paid once
        singles = await s.scalar(
            select(func.count())
            .select_from(Pack)
            .where(Pack.user_id == uid, Pack.source_key.like("career:%"))
        )
        assert singles == 3  # 1 000, 2 000 (singles) + 4 000 (3-card pack)
        row = await s.scalar(
            select(UserCard).where(
                UserCard.user_id == uid, UserCard.template_id == "career:KHL_METALLURG_22_ISKHAKOV"
            )
        )
        assert row is not None
        tpl = await s.get(CardTemplate, row.template_id)
        assert trades.lock_reason(_owned(row, tpl), 10_000) is not None
        view = await career.view(s, user)
        assert view.rank == "Фарм-клуб" and view.next_need == 6_000
        assert len(await career.exclusive_cards(s)) == 6


async def test_add_points_and_leaderboards(session_factory):
    sf = session_factory
    a = await new_player(sf, 7802)
    b = await new_player(sf, 7803)
    async with sf() as s, s.begin():
        ua, ub = await s.get(User, a), await s.get(User, b)
        assert career.add_points(ua, [10, 9, -3, 0]) == 19
        ub.career_points = 500
        top = await career.leaderboard(s, 10)
        assert [u.id for u in top] == [b, a]
        assert await career.place(s, ua) == 2
        card = await s.scalar(select(UserCard).where(UserCard.user_id == a).limit(1))
        card.trophies = 120
        rows = await career.card_leaderboard(s, card.template_id)
        assert rows[0][0].id == a and rows[0][1] == 120


async def test_backfill_sql_matches_live_points(session_factory):
    import importlib.util
    import random
    from datetime import UTC, datetime
    from pathlib import Path

    from sqlalchemy import text

    from hockey_bot.game import bots

    from .test_game_services import TIMING, play_match_to_end

    spec = importlib.util.spec_from_file_location(
        "m0018", Path(__file__).parents[1] / "migrations/versions/0018_career_points.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    sf = session_factory
    uid = await new_player(sf, 7804)
    t0 = datetime.now(UTC)
    async with sf() as s, s.begin():
        m = await bots.start_match(s, uid, TIMING, t0, random.Random(4))
    await play_match_to_end(sf, m.id, t0)
    async with sf() as s, s.begin():
        live = (await s.get(User, uid)).career_points
        await s.execute(text("UPDATE users SET career_points = 0"))
        await s.execute(text(mod.BACKFILL_SQL))
    async with sf() as s:
        assert (await s.get(User, uid)).career_points == live


def test_hidden_before_release(monkeypatch):
    from hockey_bot.bot import keyboards
    from hockey_bot.game import career, economy

    monkeypatch.setattr(economy, "CAREER_START", "2999-01-01T00:00:00+00:00")
    assert not career.is_open()
    assert "Путь в Зал славы" not in str(keyboards.play_more())
    assert "top_career" not in str(keyboards.tops("top"))
