"""«Neon Coast: Большой куш»: stars and cash from matches, arrests, laundering, contracts, the shop,
the shared goal, the top and the cards."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from hockey_bot.bot import keyboards, texts
from hockey_bot.bot.handlers import neon as screens
from hockey_bot.db.models import Match, NeonPlayer, Notice, Pack, User, UserCard
from hockey_bot.game import economy, neon
from hockey_bot.paths import project_root

from .test_game_services import new_player

DURING = neon.START + timedelta(days=2, hours=5)


def test_cards_are_at_team_of_the_month_level_but_below_its_best():
    cards = json.loads((project_root() / "data/catalog.json").read_text("utf-8"))["cards"]
    ours = [c for c in cards if c["collection"].startswith("neon_")]
    assert len(ours) == 12
    assert {c["base_ovr"] for c in ours} <= {81, 82}
    best_totm = max(c["base_ovr"] for c in cards if c["collection"] == "totm")
    assert max(c["base_ovr"] for c in ours) < best_totm
    sochi = {c["last_name"] for c in ours if c["league"] == "KHL"}
    assert sochi == {"GUSEV", "GUSKOV", "GRAHAM", "ANDREYANOV"}
    assert all(c["club"] == "SOCHI" for c in ours if c["league"] == "KHL")
    ids = {c["id"] for c in ours}
    assert economy.NEON_TOP_CARD in ids and economy.NEON_MAP_CARD in ids
    for c in ours:
        assert (project_root() / "data/special_photos" / f"{c['photo_key']}.png").is_file()
        assert c["collection"] in economy.TRADE_LOCKED_COLLECTIONS


def test_contracts_rotate_and_match_checks():
    first = neon.contracts_of(neon.msk_day(neon.START))
    second = neon.contracts_of(neon.msk_day(neon.START + timedelta(days=1)))
    assert len(first) == 3 and len(set(first)) == 3 and first != second
    check = neon.contract_done
    assert check("shutout", won=True, vs_bot=True, score=2, against=0, decided="REG")
    assert not check("win_pvp", won=True, vs_bot=True, score=2, against=0, decided="REG")
    assert check("ot_win", won=True, vs_bot=False, score=3, against=2, decided="SO")
    assert check("goals5", won=False, vs_bot=False, score=5, against=6, decided="REG")
    assert neon.stars_line(2) == "★★☆☆☆"


def test_event_button_and_match_line():
    labels = [b.text for b in keyboards._event_buttons(DURING)]
    assert labels[0] == "Neon Coast"
    assert "Neon Coast" not in [b.text for b in keyboards._event_buttons(neon.START - timedelta(1))]
    line = texts.neon_match_line(
        {"cash": 15, "stars": 3, "arrested": 0, "contracts": ["Любая победа"], "contract_cash": 10}
    )
    assert "+15 грязного" in line and "★★★☆☆" in line and "+10 чистого" in line
    assert "арест" in texts.neon_match_line({"arrested": 40, "stars": 0})


def _match(mid: int, mode: str = "ranked") -> Match:
    return Match(id=mid, mode=mode)


async def _play(sf, uid, mid, *, won, vs_bot=False, score=3, against=1, at=DURING, mode="ranked"):
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        return await neon.on_match(
            s,
            user,
            _match(mid, mode),
            won=won,
            vs_bot=vs_bot,
            score=score,
            against=against,
            decided="REG",
            now=at,
        )


@pytest.mark.db
async def test_stars_cash_arrest_and_laundering(session_factory):
    sf = session_factory
    uid = await new_player(sf, 9201)
    got = [await _play(sf, uid, 10_000 + i, won=True, score=2, against=1) for i in range(4)]
    assert [g.cash for g in got] == list(economy.NEON_WIN_CASH[:4])  # 10, 12, 15, 20
    assert got[-1].stars == 4
    assert await _play(sf, uid, 10_000, won=True) is None  # the same match: once
    assert await _play(sf, uid, 10_100, won=True, mode="friendly") is None
    async with sf() as s:
        p = await s.get(NeonPlayer, uid)
        assert p.dirty == 57 and p.clean == p.laundered  # only contracts are clean so far
        contract_cash = p.clean
    lost = await _play(sf, uid, 10_004, won=False, score=1, against=3)
    assert lost.arrested == 28 and lost.stars == 0  # half of 57, rounded down
    async with sf() as s, s.begin():
        cash = await neon.launder(s, await s.get(User, uid), DURING)
        assert cash == 29
        p = await s.get(NeonPlayer, uid)
        assert (p.dirty, p.stars, p.arrests) == (0, 0, 1)
        assert p.clean == contract_cash + 29 and p.laundered == contract_cash + 29
    async with sf() as s, s.begin():
        with pytest.raises(Exception, match="нечего"):
            await neon.launder(s, await s.get(User, uid), DURING)


@pytest.mark.db
async def test_bots_cap_the_stars_and_small_loss_resets(session_factory):
    sf = session_factory
    uid = await new_player(sf, 9202)
    for i in range(5):
        r = await _play(sf, uid, 11_000 + i, won=True, vs_bot=True)
    assert r.stars == economy.NEON_BOT_MAX_STARS and r.cash == economy.NEON_WIN_CASH[3]
    uid2 = await new_player(sf, 9203)
    await _play(sf, uid2, 11_100, won=True)
    await _play(sf, uid2, 11_101, won=True)
    r = await _play(sf, uid2, 11_102, won=False)
    assert r.arrested == 0 and r.stars == 0  # two stars: no arrest, only the chase is over
    async with sf() as s:
        assert (await s.get(NeonPlayer, uid2)).dirty == 22


@pytest.mark.db
async def test_shop_goals_map_and_top(session_factory, monkeypatch):
    sf = session_factory
    a = await new_player(sf, 9211)
    b = await new_player(sf, 9212)
    lurker = await new_player(sf, 9213)
    async with sf() as s, s.begin():
        s.add(
            NeonPlayer(user_id=a, clean=500, laundered=5000, contracts_total=25, reached_at=DURING)
        )
        s.add(NeonPlayer(user_id=b, clean=50, laundered=4600, reached_at=DURING))
        s.add(NeonPlayer(user_id=lurker, clean=0, laundered=10, reached_at=DURING))
    async with sf() as s, s.begin():
        user = await s.get(User, a)
        got = await neon.buy(s, user, "sunset", DURING)
        assert "Sunset" in got or "выберите" in got
        with pytest.raises(Exception, match="Лимит"):
            await neon.buy(s, user, "sunset", DURING)
        assert (await s.get(NeonPlayer, a)).clean == 250
    async with sf() as s, s.begin():
        with pytest.raises(Exception, match="Не хватает"):
            await neon.buy(s, await s.get(User, b), "drive", DURING)
    async with sf() as s:
        packs = (await s.scalars(select(Pack.pack_type).where(Pack.user_id == a))).all()
        assert "pick:neon_sunset" in packs

    # the shared goal: 9610 laundered — every step reached
    async with sf() as s, s.begin():
        assert await neon.latch_goals(s, DURING) == [g[0] for g in economy.NEON_GOALS]
        assert await neon.latch_goals(s, DURING) == []
        kinds = (await s.scalars(select(Notice.user_id).where(Notice.kind == "neon_goal"))).all()
        assert set(kinds) == {a, b}  # not the lurker
    async with sf() as s, s.begin():
        await neon.claim_goal(s, await s.get(User, a), 1000, DURING)
        with pytest.raises(Exception, match="уже"):
            await neon.claim_goal(s, await s.get(User, a), 1000, DURING)
        with pytest.raises(Exception, match="отмыл от"):
            await neon.claim_goal(s, await s.get(User, lurker), 1000, DURING)

    # the Mission Map card for 25 contracts
    async with sf() as s, s.begin():
        await neon.claim_map(s, await s.get(User, a), DURING)
        with pytest.raises(Exception, match="уже"):
            await neon.claim_map(s, await s.get(User, a), DURING)
        with pytest.raises(Exception, match="контрактов"):
            await neon.claim_map(s, await s.get(User, b), DURING)
        aho = await s.scalar(
            select(UserCard).where(
                UserCard.user_id == a, UserCard.template_id == economy.NEON_MAP_CARD
            )
        )
        assert aho is not None

    # the end: what is dirty is laundered, the top is paid once
    async with sf() as s, s.begin():
        (await s.get(NeonPlayer, b)).dirty = 500  # b overtakes a at the end
    async with sf() as s, s.begin():
        assert await neon.finish(s, neon.END - timedelta(seconds=1)) is None
        winners = await neon.finish(s, neon.END)
        assert [w.user_id for w in winners[:2]] == [b, a]
        assert await neon.finish(s, neon.END + timedelta(hours=1)) is None
    async with sf() as s:
        crown = await s.scalar(
            select(UserCard).where(
                UserCard.user_id == b, UserCard.template_id == economy.NEON_TOP_CARD
            )
        )
        assert crown is not None
        note = await s.scalar(select(Notice).where(Notice.user_id == b, Notice.kind == "neon_top"))
        assert note.payload["place"] == 1
    assert "1 месте" in screens.top_notice(1, 3100, "Айкел 82")


def test_screen_texts():
    p = NeonPlayer(user_id=1, stars=4, dirty=80, clean=20, laundered=100)
    text = screens.screen_text(DURING, p, 2, 1200, [])
    assert "★★★★☆" in text and "арест, сгорит 40" in text and "2 место" in text
    assert "Контракты дня" in text and "1000 — 500 монет" in text
    kb = [b.text for row in screens.screen_kb(DURING, p).inline_keyboard for b in row]
    assert "Отмыть 80 кэша" in kb
    assert "Начнётся 07.11" in screens.screen_text(neon.START - timedelta(1), None, None, 0, [])
    assert DURING.tzinfo is UTC and datetime.now(UTC)


def test_steampunk_takes_the_main_button_from_its_start():
    sp = datetime.fromisoformat(economy.SP_START)
    before = [b.text for b in keyboards._event_buttons(sp - timedelta(hours=1))]
    after = [b.text for b in keyboards._event_buttons(sp + timedelta(hours=1))]
    assert before[0] == "Neon Coast"
    assert after[0] == "Стимпанк" and "Neon Coast" in after


def test_the_channel_post():
    import re

    from hockey_bot.bot import announce

    post = next(p for p in announce.POSTS if p.code == "neon_start")
    assert post.channel_only and not post.dm and post.public_buttons is not None
    assert (project_root() / "data" / post.image).is_file()
    text = post.text()
    assert "Айкел 82" in text and "19.11" in text
    assert len(re.sub(r"<[^>]+>", "", text)) <= 1024
    bare = re.sub(r"<tg-emoji[^>]*>.*?</tg-emoji>", "", text)
    assert not re.findall(r"[\U0001F000-\U0001FAFF☀-➿]", bare)
    # it goes before any post still waiting for its time (posts go one after another)
    later = [p for p in announce.POSTS if p.at and p.at > economy.NEON_START]
    assert all(announce.POSTS.index(post) < announce.POSTS.index(p) for p in later)
