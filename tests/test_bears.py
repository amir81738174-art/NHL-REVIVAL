"""«Розыгрыш мишек»: one finished match enters the draw, three winners once, admins never win."""

from __future__ import annotations

import random
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from hockey_bot.bot import announce, tricksync
from hockey_bot.bot.creator_texts import notice
from hockey_bot.db.models import Notice
from hockey_bot.game import bears, bots, economy
from hockey_bot.paths import project_root

from .test_game_services import TIMING, new_player, play_match_to_end


async def played(sf, uid: int, now: datetime) -> None:
    async with sf() as s, s.begin():
        match = await bots.start_match(s, uid, TIMING, now, random.Random(uid))
        mid = match.id
    assert (await play_match_to_end(sf, mid, now)).status == "finished"


async def test_one_match_enters_and_three_win_once(session_factory, monkeypatch):
    sf = session_factory
    now = datetime.now(UTC)
    monkeypatch.setattr(bears, "START", now - timedelta(hours=1))
    monkeypatch.setattr(bears, "END", now + timedelta(hours=2))
    uids = [await new_player(sf, 7600 + i) for i in range(6)]
    for uid in uids[:5]:
        await played(sf, uid, now)
    async with sf() as s:
        assert await bears.entrants(s) == uids[:5]  # the sixth never played
        assert await bears.entrants(s, exclude_tg=[7600]) == uids[1:5]  # an admin
    async with sf() as s, s.begin():
        assert await bears.finish(s, now, [7600]) is None  # not over yet
    late = bears.END + timedelta(minutes=1)
    async with sf() as s, s.begin():
        won = await bears.finish(s, late, [7600], random.Random(1))
        assert len(won) == economy.BEARS["winners"] and set(won) <= set(uids[1:5])
        assert await bears.finish(s, late, [7600]) is None  # drawn once
        assert await bears.winners(s) == won
    async with sf() as s:
        sent = (await s.scalars(select(Notice).where(Notice.kind == "bear_win"))).all()
        assert sorted(n.user_id for n in sent) == sorted(won)
        assert "мишку" in notice("bear_win", sent[0].payload, None, None, None, {})


def test_post_and_results_texts():
    post = next(p for p in announce.POSTS if p.code == "bears")
    assert post.channel_only and post.dm and post.until == economy.BEARS["end"]
    assert (project_root() / "data" / post.image).is_file()
    assert "1 матч" in announce.bears_text() and "<tg-emoji" in announce.bears_text()
    assert "1. A" in tricksync.bears_post(["A", "B", "C"])
    assert "tg://user?id=5" in tricksync.bears_admin([("A", 5, "#1")])
