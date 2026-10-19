"""Achievements: computed from history, paid once, milestones, Stardust cards, screens."""

from __future__ import annotations

import pytest
from sqlalchemy import func, select

from hockey_bot.bot import keyboards, texts
from hockey_bot.db.models import CardTemplate, RewardGrant, User, UserCard
from hockey_bot.game import achievements, economy
from hockey_bot.game.matches import create_match

from .test_game_services import TIMING, new_player, now, play_match_to_end

pytestmark = pytest.mark.db


def test_data():
    rows = achievements.all_achievements()
    assert len(rows) == 150
    assert len({a.id for a in rows}) == 150
    assert sum(1 for a in rows if a.card) == 12
    assert all(a.cat in achievements.CATEGORIES for a in rows)


async def test_match_unlocks_and_pays_once(session_factory):
    sf = session_factory
    a = await new_player(sf, 7101, "NHL")
    b = await new_player(sf, 7102, "KHL")
    t0 = now()
    async with sf() as s, s.begin():
        m = await create_match(s, a, b, "ranked", TIMING, t0, seed=77)
        mid = m.id
    m = await play_match_to_end(sf, mid, t0)
    lines = m.rewards["home"]["achievements"]
    assert any("Дебют" in t for t in lines)
    assert any("Выбор стороны" in t for t in lines)
    async with sf() as s, s.begin():
        user = await s.get(User, a)
        assert await achievements.check(s, user) == []  # nothing twice
        keys = (
            await s.scalars(
                select(RewardGrant.source_key).where(
                    RewardGrant.user_id == a, RewardGrant.source_key.like("ach:%")
                )
            )
        ).all()
        assert "ach:A-01" in keys and "ach:F-01" in keys
        rows, m_ = await achievements.view(s, a)
        assert m_["matches"] == 1
        text = texts.achievements_text(rows)
        assert "Ачивки" in text
        cat = texts.achievements_cat_text(rows, "A")
        assert "Дебют" in cat and "???" in cat  # hidden ones stay secret


async def test_stardust_card_and_milestone(session_factory, monkeypatch):
    sf = session_factory
    uid = await new_player(sf, 7103)
    rows = achievements.all_achievements()
    target = next(a for a in rows if a.card)
    monkeypatch.setattr(
        achievements,
        "metrics",
        lambda s, u: _const({a.metric: 10**6 for a in rows}),
    )
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        got = await achievements.check(s, user)
        assert sum("Ачивка" in t for t in got) == 150
        assert any("Веха: 150" in t for t in got)
        achs, marks = await achievements.pending(s, uid)
        assert len(achs) == 150 and marks  # unlocked, nothing paid yet
        no_card = await s.scalar(
            select(func.count())
            .select_from(UserCard)
            .where(UserCard.user_id == uid, UserCard.template_id == target.card)
        )
        assert no_card == 0
        paid = await achievements.claim(s, user)
        assert len(paid) == 150 + len(marks)
        assert await achievements.claim(s, user) == []  # once
        assert await achievements.pending(s, uid) == ([], [])
        owned = await s.scalar(
            select(func.count())
            .select_from(UserCard)
            .where(UserCard.user_id == uid, UserCard.template_id == target.card)
        )
        assert owned == 1
        tpl = await s.get(CardTemplate, target.card)
        assert tpl.collection == "achievements" and not tpl.in_packs
    assert "achievements" in economy.TRADE_LOCKED_COLLECTIONS


async def _const(v):
    return v


def test_menu_button_hidden_before_release(monkeypatch):
    assert "Ачивки" in str(keyboards.tasks_menu())
    monkeypatch.setattr(economy, "CAREER_START", "2999-01-01T00:00:00+00:00")
    assert "Ачивки" not in str(keyboards.tasks_menu())
    assert not achievements.is_open()
