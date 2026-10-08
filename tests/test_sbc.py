"""Сборки (SBC): conditions, autofill, one completion per period; sales on coin prices."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select

from hockey_bot.bot import keyboards, texts
from hockey_bot.bot.handlers import sbc as sbc_screen
from hockey_bot.db.models import CardTemplate, LineupSlot, Pack, User, UserCard
from hockey_bot.game import economy, sales, sbc
from hockey_bot.game.errors import AlreadyDone, GameError

from .test_referrals import player

NOW = datetime(2026, 10, 15, 12, tzinfo=UTC)


async def _line(s, uid):
    q = select(LineupSlot.user_card_id).where(LineupSlot.user_id == uid)
    return set((await s.scalars(q)).all())


async def _count(s, uid):
    q = select(func.count()).select_from(UserCard).where(UserCard.user_id == uid)
    return await s.scalar(q)


def card(i, ovr, pos="C", league="NHL", club="A"):
    return sbc.Card(i, f"t{i}", f"P{i}", ovr, pos, league, club, club)


def test_autofill_takes_the_cheapest_cards_that_fit():
    spec = sbc.Spec("x", "X", "daily", 3, min_avg=70)
    cards = [card(1, 65), card(2, 66), card(3, 68), card(4, 72), card(5, 75), card(6, 80)]
    got = sbc.autofill(spec, cards)
    assert got and sbc.check(spec, got) is None
    assert sum(c.base_ovr for c in got) / 3 >= 70
    assert all(c.base_ovr < 80 for c in got)  # the best card is kept when not needed


def test_conditions_club_league_positions():
    club = sbc.Spec("c", "C", "daily", 3, same_club=True)
    cards = [card(1, 65, club="A"), card(2, 66, club="B"), card(3, 67, club="A")]
    assert sbc.autofill(club, cards) is None
    cards.append(card(4, 69, club="A"))
    assert {c.club for c in sbc.autofill(club, cards)} == {"A"}
    line = sbc.Spec("l", "L", "weekly", 6, positions=("LW", "C", "RW", "LD", "RD", "G"))
    six = [card(i, 66, pos) for i, pos in enumerate(("LW", "C", "RW", "LD", "RD", "G"))]
    assert sbc.check(line, six) is None
    assert sbc.check(line, six[:5] + [card(9, 66, "C")]) is not None
    khl = sbc.Spec("k", "K", "weekly", 1, league="KHL")
    assert sbc.autofill(khl, [card(1, 70)]) is None
    assert all(sbc.conditions(s) and sbc.reward_text(s) for s in sbc.SPECS)


def test_period_keys():
    daily = sbc.BY_CODE["daily"]
    assert sbc.period_key(daily, NOW) != sbc.period_key(daily, NOW + timedelta(days=1))
    weekly = sbc.BY_CODE["nhl"]
    assert sbc.period_key(weekly, NOW) == sbc.period_key(weekly, NOW + timedelta(days=1))
    assert sbc.period_key(sbc.BY_CODE["first"], NOW) == "sbc:first"
    assert sbc.resets_at(daily, NOW) > NOW and sbc.resets_at(sbc.BY_CODE["first"], NOW) is None


@pytest.mark.db
async def test_complete_hands_in_cards_once_and_keeps_the_line(session_factory):
    sf = session_factory
    uid = await player(sf, 9501)
    async with sf() as s, s.begin():
        tpls = (
            await s.scalars(
                select(CardTemplate.id)
                .where(CardTemplate.collection == "default", CardTemplate.base_ovr <= 67)
                .limit(5)
            )
        ).all()
        for t in tpls:
            s.add(UserCard(user_id=uid, template_id=t, level=0, source="test"))
    async with sf() as s:
        line_ids = set(
            (
                await s.scalars(select(LineupSlot.user_card_id).where(LineupSlot.user_id == uid))
            ).all()
        )
        before = await s.scalar(
            select(func.count()).select_from(UserCard).where(UserCard.user_id == uid)
        )
        spec, cards, done = await sbc.proposal(s, uid, "first", NOW)
        assert cards and not done and not ({c.id for c in cards} & line_ids)
        h = sbc.selection_hash(cards)
        rows = await sbc.overview(s, uid, NOW)
        assert any(r.spec.code == "first" and r.ready for r in rows)
        text = sbc_screen.list_text(rows, NOW)
        assert "Сборки" in text and keyboards.sbc_detail("first", h)
    async with sf() as s, s.begin():
        with pytest.raises(GameError):
            await sbc.complete(s, await s.get(User, uid), "first", "wrong", NOW)
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        coins = user.coins
        _, handed, rewards = await sbc.complete(s, user, "first", h, NOW)
        assert len(handed) == 3 and rewards
    async with sf() as s:
        after = await s.scalar(
            select(func.count()).select_from(UserCard).where(UserCard.user_id == uid)
        )
        assert after == before - 3
        assert (
            set(
                (
                    await s.scalars(
                        select(LineupSlot.user_card_id).where(LineupSlot.user_id == uid)
                    )
                ).all()
            )
            == line_ids
        )
        assert (await s.get(User, uid)).coins == coins + 200
        packs = (
            await s.scalars(select(Pack).where(Pack.user_id == uid, Pack.source_key.like("sbc:%")))
        ).all()
        assert [p.pack_type for p in packs] == ["pick72"]
    async with sf() as s, s.begin():
        _, again, _ = await sbc.proposal(s, uid, "first", NOW)
        with pytest.raises((AlreadyDone, GameError)):
            await sbc.complete(
                s, await s.get(User, uid), "first", sbc.selection_hash(again or []), NOW
            )


def test_sales_change_prices_only_inside_the_window():
    inside = datetime.fromisoformat(economy.SALES[0][0]) + timedelta(hours=1)
    outside = datetime.fromisoformat(economy.SALES[0][1]) + timedelta(hours=1)
    assert sales.price(1000, "shop", inside) == 700
    assert sales.price(1000, "upgrade", inside) == 750
    assert sales.price(1000, "shop", outside) == 1000
    assert sales.banner(inside) and sales.banner(outside) is None
    assert "Сборки" in texts.HELP
