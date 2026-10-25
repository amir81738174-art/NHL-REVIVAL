"""Partner contest FPHL × FACEOFF: join once after 3 matches, tickets for matches, one draw."""

from __future__ import annotations

import random
from datetime import timedelta

import pytest
from sqlalchemy import delete, func, select, update

from hockey_bot.bot.handlers import contest as screens
from hockey_bot.db.models import AppSetting, Notice, User, UserCard
from hockey_bot.game import contest
from hockey_bot.game.errors import AlreadyDone, GameError

from .test_game_services import new_player

DURING = contest.START + timedelta(hours=1)


async def played(sf, uid: int, n: int) -> None:
    async with sf() as s, s.begin():
        await s.execute(update(User).where(User.id == uid).values(matches_played=n))


def test_tickets_grow_with_matches_up_to_the_cap():
    c = contest.C
    assert contest.tickets(0) == 1
    assert contest.tickets(c["matches_per_ticket"]) == 2
    assert contest.tickets(10_000) == c["max_tickets"]


async def test_join_after_matches_once_and_tickets(session_factory):
    sf = session_factory
    uid = await new_player(sf, 8901)
    with pytest.raises(GameError, match="Сыграйте ещё 3"):
        async with sf() as s, s.begin():
            await contest.join(s, await s.get(User, uid), DURING)
    await played(sf, uid, 3)
    with pytest.raises(GameError, match="не идёт"):
        async with sf() as s, s.begin():
            await contest.join(s, await s.get(User, uid), contest.END)
    async with sf() as s, s.begin():
        await contest.join(s, await s.get(User, uid), DURING)
    with pytest.raises(AlreadyDone):
        async with sf() as s, s.begin():
            await contest.join(s, await s.get(User, uid), DURING)
    await played(sf, uid, 3 + 7)
    async with sf() as s:
        user = await s.get(User, uid)
        entry = await contest.entry(s, user)
        assert entry.joined and entry.tickets == 2 and entry.to_next == 3
        text = screens.screen_text(
            user, {chat: True for _, chat in contest.C["chats"]}, entry, DURING
        )
        assert "билетов: <b>2</b>" in text and "<tg-emoji" in text


async def test_draw_once_two_winners_get_the_card(session_factory):
    sf = session_factory
    async with sf() as s, s.begin():  # a job of another test may have drawn on the real clock
        await s.execute(delete(AppSetting).where(AppSetting.key == f"{contest.KEY}:done"))
    ids = [await new_player(sf, 8910 + i) for i in range(4)]
    for uid in ids:
        await played(sf, uid, 5)
        async with sf() as s, s.begin():
            await contest.join(s, await s.get(User, uid), DURING)
    assert await _finish(sf, contest.END - timedelta(seconds=1)) is None  # not over yet
    winners = await _finish(sf, contest.END)
    assert len(winners) == contest.C["winners"] and len(set(winners)) == len(winners)
    assert await _finish(sf, contest.END + timedelta(hours=1)) is None  # drawn once
    async with sf() as s:
        got = await s.scalar(
            select(func.count())
            .select_from(UserCard)
            .where(UserCard.template_id == contest.C["prize"])
        )
        assert got == contest.C["winners"]
        assert (
            await s.scalar(
                select(func.count()).select_from(Notice).where(Notice.kind == "contest_win")
            )
            == contest.C["winners"]
        )


async def _finish(sf, now):
    async with sf() as s, s.begin():
        return await contest.finish(s, now, random.Random(3))


def test_the_channel_post_and_the_win_text():
    from hockey_bot.bot import announce

    post = next(p for p in announce.POSTS if p.code == "contest_fphl")
    assert post.channel_only and not post.dm and post.at is None
    assert "start=c_fphl" in post.public_buttons("nhlplay_bot")[0].url
    text = announce.contest_fphl_text()
    assert "@FPHL_PUCK, @nexcoreteam и @nhl_card" in text and "обмотка в игре Puck" in text
    assert text.count("<tg-emoji") == 6
    assert "@mbmbmb82" in screens.win_text(1)


async def test_stats_count_entries_and_tickets(session_factory):
    sf = session_factory
    a, b = await new_player(sf, 8931), await new_player(sf, 8932)
    for uid in (a, b):
        await played(sf, uid, 3)
        async with sf() as s, s.begin():
            await contest.join(s, await s.get(User, uid), DURING)
    await played(sf, a, 3 + 5)
    async with sf() as s:
        st = await contest.stats(s)
    assert st.entries == 2 and st.tickets == 3
