"""«Trick or Treating»: doors, knocks from matches, the ghost match, streets, prizes, chat posts."""

from __future__ import annotations

import random
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select

from hockey_bot.bot import texts, tricksync
from hockey_bot.db.models import Notice, Pack, TrickPlayer, User, UserCard
from hockey_bot.game import economy, trick
from hockey_bot.game.errors import AlreadyDone, GameError

from .test_game_services import TIMING, new_player, play_match_to_end


@pytest.fixture
def day(monkeypatch):
    """Shift the day so that the real clock is inside it (matches use real created_at)."""
    now = datetime.now(UTC)
    monkeypatch.setattr(trick, "START", now - timedelta(hours=1))
    monkeypatch.setattr(trick, "END", now + timedelta(hours=20))
    monkeypatch.setattr(economy, "TRICK_WITCHING_MSK", ())  # no x2 by chance
    return now


def doors_of(uid: int, street: int = 1) -> list[str]:
    return [trick.door_kind(uid, street, d) for d in range(1, economy.TRICK_DOORS + 1)]


def test_doors_are_fixed_and_the_last_is_haunted():
    assert doors_of(5) == doors_of(5)
    assert doors_of(5)[-1] == "haunted"
    kinds = [trick.door_kind(u, 1, 1) for u in range(2000)]
    share = {k: kinds.count(k) / len(kinds) for k in ("treat", "trick", "surprise")}
    assert 0.48 < share["treat"] < 0.62 and 0.28 < share["trick"] < 0.42
    assert 0.06 < share["surprise"] < 0.14


def test_witching_hours_and_chat_slots():
    noon = datetime.fromisoformat("2026-10-31T09:05:00+00:00")  # 12:05 MSK
    assert trick.witching(noon) and not trick.witching(noon + timedelta(minutes=20))
    assert trick.candies("treat", 1, noon) == 2 * economy.TRICK_CANDIES["treat"]
    assert trick.candies("treat", 3, noon + timedelta(hours=1)) == 15  # +25 % per street
    assert trick.next_witching(noon + timedelta(minutes=30)) == noon.replace(hour=15, minute=0)
    assert trick.due_slot(trick.START + timedelta(minutes=3)) == "start"
    assert trick.due_slot(trick.START + timedelta(hours=2)) == "start"  # a late deploy
    assert trick.due_slot(trick.START + timedelta(hours=4)) is None
    assert trick.due_slot(noon) == "witch:12"
    assert trick.due_slot(noon.replace(minute=32)) == "top:12"
    assert trick.due_slot(noon.replace(minute=45)) is None  # a late restart skips the post
    assert trick.due_slot(trick.END + timedelta(minutes=3)) == "final"
    assert "Король Хэллоуина — A" in tricksync.post_text("final", [("A", 300), ("B", 200)])
    assert "×2" in tricksync.post_text("witch:18", [])


async def test_knocks_doors_and_the_ghost_match(session_factory, day):
    sf = session_factory
    uid = await new_player(sf, 7301)
    kinds = doors_of(uid)
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        for _ in range(economy.TRICK_START_KNOCKS):
            await trick.knock(s, user, day)
        p = await s.get(TrickPlayer, uid)
        if not p.pending:
            with pytest.raises(GameError, match="Стуки закончились"):
                await trick.knock(s, user, day)
        p.knocks_earned = 20
        got = []
        while not (await s.get(TrickPlayer, uid)).pending:
            got.append(await trick.knock(s, user, day))
        p = await s.get(TrickPlayer, uid)
        door = p.door
        assert kinds[door - 1] in ("trick", "haunted")
        assert all(k.kind in ("treat", "surprise") for k in got[:-1])
        again = await trick.knock(s, user, day)  # a waiting trick is shown, not knocked again
        assert again.door == door and again.candies == 0
        used = p.knocks_used
        assert (await s.get(TrickPlayer, uid)).knocks_used == used
        match = await trick.start_match(s, uid, TIMING, day, random.Random(1))
        assert match.mode == "trick"
        mid = match.id
    with pytest.raises(AlreadyDone):
        async with sf() as s, s.begin():
            await trick.start_match(s, uid, TIMING, day, random.Random(2))
    before = None
    async with sf() as s:
        before = await trick.total(s, uid)
    done = await play_match_to_end(sf, mid, day)
    info = done.rewards["home"]
    won = done.winner_user_id == uid
    assert info["rating"] == 0  # ghost matches never move the rating
    assert info["trick"]["candies"] == economy.TRICK_CANDIES["trick_win" if won else "trick_loss"]
    assert texts.trick_match_line(info["trick"]).startswith("Trick or Treating: +")
    async with sf() as s:
        p = await s.get(TrickPlayer, uid)
        assert not p.pending and p.pending_match_id is None and p.door == door + 1
        assert await trick.total(s, uid) == before + info["trick"]["candies"]


async def test_matches_give_knocks(session_factory, day):
    sf = session_factory
    uid = await new_player(sf, 7302)
    async with sf() as s, s.begin():
        from hockey_bot.game import bots

        match = await bots.start_match(s, uid, TIMING, day, random.Random(3))
        mid = match.id
        other = match.away_user_id if match.home_user_id == uid else match.home_user_id
        assert (await s.get(User, other)).is_bot
    done = await play_match_to_end(sf, mid, day)
    side = "home" if done.home_user_id == uid else "away"
    assert done.rewards[side]["trick"] == {"knocks": economy.TRICK_KNOCKS_BOT}
    async with sf() as s:
        view = await trick.view(s, await s.get(User, uid), day)
        assert view.knocks == economy.TRICK_START_KNOCKS + economy.TRICK_KNOCKS_BOT


async def test_street_end_pack_and_prizes_once(session_factory, day, monkeypatch):
    sf = session_factory
    # after the real end other tests that tick the runner pay the prizes for real: own marker
    monkeypatch.setattr(trick, "DONE_KEY", f"trick_test:{datetime.now(UTC).timestamp()}")
    uids = [await new_player(sf, 7400 + i) for i in range(7)]
    async with sf() as s, s.begin():
        user = await s.get(User, uids[0])
        p = await trick.player(s, user.id)
        p.door = economy.TRICK_DOORS
        extra = await trick._advance(s, p, user)
        assert p.street == 2 and p.door == 1 and extra and "Первая улица" in extra[0]
        assert await trick._advance(s, p, user) == []
        for i, uid in enumerate(uids):
            await trick._add(s, await s.get(User, uid), 100 - i, f"test:{i}")
    late = trick.END + timedelta(minutes=1)
    async with sf() as s, s.begin():
        assert await trick.finish(s, trick.END - timedelta(minutes=1)) == []
        paid = await trick.finish(s, late)
        assert [uid for uid, _ in paid] == uids  # places 6–20 get coins
        assert await trick.finish(s, late) == []
    async with sf() as s:
        king = await s.scalars(select(UserCard).where(UserCard.template_id == economy.TRICK_KING))
        assert [c.user_id for c in king.all()] == [uids[0]]
        sent = (await s.scalars(select(Notice).where(Notice.kind == "trick_prize"))).all()
        assert sorted(n.payload["place"] for n in sent) == list(range(1, 8))
        packs = select(func.count()).select_from(Pack).where(Pack.user_id == uids[0])
        assert await s.scalar(packs) >= 1  # the first street walked to the end


def test_king_card_in_catalog_and_untradable():
    from hockey_bot.bot.rendering import asset_name
    from hockey_bot.game.catalog_sync import load_catalog_file
    from hockey_bot.paths import project_root

    card = next(c for c in load_catalog_file()["cards"] if c["id"] == economy.TRICK_KING)
    assert card["last_name"] == "KOPITAR" and card["base_ovr"] == 79
    assert card["collection"] in economy.TRADE_LOCKED_COLLECTIONS
    for level in range(6):
        assert (
            project_root() / "data/season_cards" / asset_name(economy.TRICK_KING, level)
        ).is_file()


def test_screen_texts(day):
    view = trick.View(True, 2, 13, 4, "haunted", 120, 3, False, None)
    text = texts.trick_text(view, day)
    assert "Улица <b>2</b>" in text and "Дом с привидениями" in text and "<tg-emoji" in text


def test_the_guide_video_goes_everywhere():
    from hockey_bot.bot import announce
    from hockey_bot.paths import project_root

    post = next(p for p in announce.POSTS if p.code == "trick_soon")
    assert post.video and (project_root() / "data" / post.video).is_file()
    assert post.public_buttons is not None and post.dm  # chat, channel and every player
    assert post.until > economy.TRICK_START  # still goes out after a late deploy
    text = announce.trick_soon_text()
    assert "видео" in text and len(text) < 1024
