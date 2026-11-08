"""«Альбом»: pages of clubs and collections, a reward once per full page and league."""

from __future__ import annotations

import pytest
from sqlalchemy import func, select

from hockey_bot.bot.handlers import album as screens
from hockey_bot.db.models import CardTemplate, Pack, User
from hockey_bot.game import album, economy
from hockey_bot.game.cards import add_card

from .test_pass_plus import player

pytestmark = pytest.mark.db


async def _club(s, league: str = "NHL") -> list[CardTemplate]:
    first = await s.scalar(
        select(CardTemplate)
        .where(CardTemplate.collection == "default", CardTemplate.league == league)
        .order_by(CardTemplate.id)
    )
    return list(
        (
            await s.scalars(
                select(CardTemplate).where(
                    CardTemplate.collection == "default",
                    CardTemplate.league == league,
                    CardTemplate.club == first.club,
                    CardTemplate.enabled.is_(True),
                )
            )
        ).all()
    )


async def test_club_page_reward_once(session_factory):
    sf = session_factory
    uid = await player(sf, 8301)
    async with sf() as s, s.begin():
        club = await _club(s)
        code = f"club:NHL:{club[0].club}"
        page = next(p for p in await album.pages(s, uid) if p.code == code)
        assert page.total == len(club) == 6
        for t in club[:-1]:
            await add_card(s, uid, t.id, source="test")
    async with sf() as s, s.begin():
        page = next(p for p in await album.pages(s, uid) if p.code == code)
        assert page.owned == 5 and not page.done
        await add_card(s, uid, club[-1].id, source="test")
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        before = user.coins
        assert await album.ready_count(s, uid) == 1
        got = await album.claim(s, user)
        assert len(got) == 1 and "300" in got[0]
        assert await album.claim(s, user) == []  # once
        assert (await s.get(User, uid)).coins == before + economy.ALBUM_CLUB_REWARD[1]
        assert await album.ready_count(s, uid) == 0
        done, total = await album.summary(s, uid)
        assert done == 1 and total > 54


async def test_league_reward_needs_every_club(session_factory):
    sf = session_factory
    uid = await player(sf, 8302)
    async with sf() as s, s.begin():
        khl = (
            await s.scalars(
                select(CardTemplate).where(
                    CardTemplate.collection == "default",
                    CardTemplate.league == "KHL",
                    CardTemplate.enabled.is_(True),
                )
            )
        ).all()
        for t in khl:
            await add_card(s, uid, t.id, source="test")
    async with sf() as s, s.begin():
        got = await album.claim(s, await s.get(User, uid))
        clubs = {t.club for t in khl}
        plain = [g for g in got if not g.startswith("Эксклюзив")]
        assert len(plain) == len(clubs) + 1  # every KHL club and the league
        # 22 pages: the exclusives of 10 pages and of every KHL club, not 25 pages yet
        assert len(got) - len(plain) == 2
        packs = (
            await s.scalars(
                select(Pack).where(Pack.user_id == uid, Pack.source_key == "album:league:KHL")
            )
        ).all()
        assert len(packs) == 1 and packs[0].pack_type == economy.ALBUM_LEAGUE_REWARD[1]


def test_collection_reward_bounds():
    low, high = economy.ALBUM_COLLECTION_COINS
    assert album.collection_reward(1) == ("coins", low)
    assert album.collection_reward(1000) == ("coins", high)


async def test_screens(session_factory):
    sf = session_factory
    uid = await player(sf, 8303)
    async with sf() as s:
        all_pages = await album.pages(s, uid)
    text = screens.home_text(all_pages, 0, [])
    assert "Альбом" in text and "Клубы НХЛ" in text and "<tg-emoji" in text
    nhl = [p for p in all_pages if p.section == "nhl"]
    kb = screens.section_kb("nhl", nhl, 99)  # out of range: the last screen
    actions = [b.callback_data for row in kb.inline_keyboard for b in row]
    assert any("alb_p_nhl_" in a for a in actions)
    assert all(len(a.encode()) <= 64 for a in actions)
    assert "Недостающие" in screens.page_text(nhl[0])


async def test_milestone_exclusive_once(session_factory, monkeypatch):
    sf = session_factory
    uid = await player(sf, 8304)
    code, _cond, title, card = economy.ALBUM_MILESTONES[0]
    monkeypatch.setattr(economy, "ALBUM_MILESTONES", ((code, ("pages", 1), title, card),))
    async with sf() as s, s.begin():
        for t in await _club(s):
            await add_card(s, uid, t.id, source="test")
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        assert await album.ready_count(s, uid) == 2  # the page and the exclusive
        got = await album.claim(s, user)
        assert any("Эксклюзив" in g for g in got)
        assert await album.claim(s, user) == []
        from hockey_bot.db.models import UserCard

        owned = await s.scalar(
            select(func.count()).where(UserCard.user_id == uid, UserCard.template_id == card)
        )
        assert owned == 1
        assert card.split(":")[0] in economy.TRADE_LOCKED_COLLECTIONS


def test_album_closed_until_the_new_year():
    from datetime import UTC, datetime, timedelta

    from hockey_bot.bot import keyboards

    opens = datetime.fromisoformat(economy.ALBUM_OPEN_AT)
    assert not album.is_open(opens - timedelta(seconds=1)) and album.is_open(opens)
    if not album.is_open(datetime.now(UTC)):
        assert "m:album" not in str(keyboards.tasks_menu())
