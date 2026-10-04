"""Referral pass: attaching invited players, qualification, one-time level rewards."""

from __future__ import annotations

import random
from datetime import UTC, datetime

import pytest
from sqlalchemy import select, update

from hockey_bot.bot import texts
from hockey_bot.bot.rendering import caption, render_cards
from hockey_bot.db.models import Pack, User, UserCard
from hockey_bot.game import economy, referrals, users

pytestmark = pytest.mark.db


async def player(sf, tg_id: int, side: str | None = "NHL") -> int:
    async with sf() as s, s.begin():
        user, _ = await users.get_or_create_user(s, tg_id, f"Игрок {tg_id}")
        if side:
            await users.choose_side(s, user.id, side, random.Random(tg_id))
        return user.id


async def test_attach_only_fresh_accounts(session_factory):
    sf = session_factory
    inviter = await player(sf, 9001)
    veteran = await player(sf, 9002)
    newbie = await player(sf, 9003, side=None)
    now = datetime.now(UTC)
    async with sf() as s, s.begin():
        assert not await referrals.attach(s, await s.get(User, veteran), inviter, now)
        assert not await referrals.attach(s, await s.get(User, inviter), inviter, now)
        assert await referrals.attach(s, await s.get(User, newbie), inviter, now)
        assert not await referrals.attach(s, await s.get(User, newbie), veteran, now)
    assert referrals.parse(referrals.payload(inviter)) == inviter
    assert referrals.parse("ch_abc") is None


async def test_qualification_and_levels_paid_once(session_factory):
    sf = session_factory
    inviter = await player(sf, 9101)
    friend = await player(sf, 9102, side=None)
    now = datetime.now(UTC)
    async with sf() as s, s.begin():
        assert await referrals.attach(s, await s.get(User, friend), inviter, now)
    async with sf() as s, s.begin():
        await users.choose_side(s, friend, "KHL", random.Random(1))
    coins_before = None
    async with sf() as s:
        coins_before = (await s.get(User, inviter)).coins
    for i in range(economy.REFERRAL_QUALIFY_MATCHES):
        async with sf() as s, s.begin():
            text = await referrals.on_ranked_match(s, await s.get(User, friend), now)
        assert (text is not None) == (i == economy.REFERRAL_QUALIFY_MATCHES - 1)
    async with sf() as s:
        inv = await s.get(User, inviter)
        assert inv.referral_level == 1 and inv.coins == coins_before + 500
        packs = (await s.scalars(select(Pack).where(Pack.user_id == friend))).all()
        assert any(p.source_key == "referral:friend" for p in packs)

    # nine more qualified friends -> level 10 with Gavin McKenna at +2
    for n in range(9):
        fid = await player(sf, 9200 + n, side=None)
        async with sf() as s, s.begin():
            await s.execute(
                update(User)
                .where(User.id == fid)
                .values(referrer_id=inviter, referral_qualified_at=now)
            )
    async with sf() as s, s.begin():
        await referrals.claim(s, inviter)
    async with sf() as s, s.begin():
        assert await referrals.claim(s, inviter) == []
    async with sf() as s:
        inv = await s.get(User, inviter)
        assert inv.referral_level == 10
        mck = (
            await s.scalars(
                select(UserCard).where(
                    UserCard.user_id == inviter, UserCard.template_id == economy.MCKENNA
                )
            )
        ).all()
        assert len(mck) == 1 and mck[0].level == 2
        view = await referrals.view(s, inv, "nhlplay_bot")
        heroes = await referrals.hero_cards(s)
    assert view.friends == 10 and view.next_need == 13
    text = texts.referral_text(view)
    assert len(caption(text)) < 1024
    assert len(heroes) == 2 and render_cards(text, heroes, "referral")[:2] == b"\xff\xd8"
    async with sf() as s, s.begin():
        notes = await referrals.pending_notifications(s)
    mine = [t for uid, t in notes if uid == inviter]
    assert mine and any("Маккенна" in x for x in mine[0])
    async with sf() as s, s.begin():
        assert not [n for n in await referrals.pending_notifications(s) if n[0] == inviter]


async def test_contributor_card_only_from_giver(session_factory):
    from hockey_bot.game import contrib
    from hockey_bot.game.errors import AlreadyDone, Forbidden, NotFound

    sf = session_factory
    target = await player(sf, 9301)
    giver = next(iter(economy.CONTRIBUTOR_CARD_GIVERS))
    async with sf() as s, s.begin():
        with pytest.raises(Forbidden):
            await contrib.give(s, 9301, "9301")
    async with sf() as s, s.begin():
        with pytest.raises(NotFound):
            await contrib.give(s, giver, "123")
    async with sf() as s, s.begin():
        user, card = await contrib.give(s, giver, "9301")
    assert user.id == target and card.template_id == economy.AHO
    assert card.level == 0 and card.ovr == 75
    async with sf() as s, s.begin():
        with pytest.raises(AlreadyDone):
            await contrib.give(s, giver, "9301")
