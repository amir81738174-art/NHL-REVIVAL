"""FACEOFF Pass season 2 «Вальхалла»: the XP curve, bonus levels, runes, the theme, the first win
of the day and the last week."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest
from sqlalchemy import select

from hockey_bot.db.models import User, UserCard
from hockey_bot.game import economy, nhlpass, plus, themes

from .test_pass_plus import player

SEASON = next(s for s in economy.NHL_PASS_SEASONS if s[0] == "s2")
START, END = datetime.fromisoformat(SEASON[2]), datetime.fromisoformat(SEASON[3])
DAY3 = START + timedelta(days=3, hours=10)


def test_the_curve_and_bonus_levels():
    curve = economy.PASS_RULES["s2"]["curve"]
    assert len(curve) == economy.PASS_MAX_LEVEL and sum(curve) == 26_000
    assert nhlpass.progress(0, "s2") == (0, 0, 400)
    assert nhlpass.progress(4_000, "s2") == (10, 0, 800)  # first ten levels: 400 each
    assert nhlpass.progress(26_000, "s2") == (30, 0, 2_000)
    assert nhlpass.progress(26_000 + 5_000, "s2") == (32, 1_000, 2_000)  # bonus levels
    assert nhlpass.progress(800 * 40, "s1") == (30, 0, 0)  # season 1 stops at 30


def test_rewards_of_season_two():
    free = [economy.pass_rewards("free", lvl, "s2") for lvl in range(1, 31)]
    paid = [economy.pass_rewards("plus", lvl, "s2") for lvl in range(1, 31)]
    assert all(("runes", 10) in r for r in free) and all(("runes", 20) in r for r in paid)
    assert free[29][0] == ("card", "valhalla")
    assert ("theme", "valhalla") in paid[0]
    templates = [k for r in paid for k, _ in r if k == "template"]
    totw = [r for r in paid if ("card", "totw") in r]
    picks = [r for r in paid if ("pack", "pick75") in r]
    assert (len(templates), len(totw), len(picks)) == (3, 4, 9)
    assert economy.pass_rewards("plus", 35, "s2") == [("pack", "pick72"), ("runes", 30)]
    assert economy.pass_rewards("free", 35, "s2") == [("coins", 300), ("runes", 30)]
    assert economy.pass_rewards("free", 31, "s1") == []  # season 1 has no bonus levels
    # nothing random anywhere on either track
    kinds = {k for r in free + paid for k, _ in r}
    assert kinds <= {"coins", "pack", "card", "template", "theme", "runes", "lineup_xp"}


@pytest.mark.db
async def test_pass_plus_of_valhalla(session_factory):
    sf = session_factory
    uid = await player(sf, 8101)
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        await plus.grant(s, user, 30, DAY3, "test:plus")
        added, notes = await nhlpass.add_xp(s, user, 7_000, DAY3, is_plus=False)
        assert added == 7_000 and nhlpass.level_of(7_000, "s2") == 13
        assert notes == ["FACEOFF Pass · уровень 13: награда ждёт, заберите её в «Пассе»"]
        got = await nhlpass.claim(s, user, DAY3)
        assert len(got) == 26  # 13 levels on both tracks
        assert await nhlpass.claim(s, user, DAY3) == []  # once
        season = nhlpass.season_at(DAY3)
        assert await nhlpass.get_runes(s, uid, season) == 13 * (10 + 20)
        assert "valhalla" in await themes.owned(s, uid)
        assert (await s.get(User, uid)).theme == "valhalla"
        exclusive = (
            await s.scalars(
                select(UserCard.template_id).where(
                    UserCard.user_id == uid, UserCard.template_id.like("valhalla_pass:%")
                )
            )
        ).all()
        assert sorted(exclusive) == sorted(
            [economy.VALHALLA_PASS_CARDS[1], economy.VALHALLA_PASS_CARDS[12]]
        )
        view = await nhlpass.view(s, uid, DAY3)
        assert view.level == 13 and view.need == 800 and view.runes == 390 and view.has_rules


@pytest.mark.db
async def test_bonus_levels_after_thirty(session_factory):
    sf = session_factory
    uid = await player(sf, 8102)
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        _, notes = await nhlpass.add_xp(s, user, 26_000 + 4_100, DAY3, is_plus=False)
        assert notes == ["FACEOFF Pass · бонусный уровень 32: награда ждёт, заберите её в «Пассе»"]
        got = await nhlpass.claim(s, user, DAY3)
        assert got[-1].startswith("FACEOFF Pass · бонусный уровень 32: 300 монет")
        season = nhlpass.season_at(DAY3)
        assert await nhlpass.get_runes(s, uid, season) == 30 * 10 + 2 * 30


@pytest.mark.db
async def test_first_win_of_the_day_and_the_last_week(session_factory):
    sf = session_factory
    uid = await player(sf, 8103)
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        assert (await nhlpass.first_win_bonus(s, user, DAY3, False))[0] == 100
        assert (await nhlpass.first_win_bonus(s, user, DAY3 + timedelta(hours=1), False))[0] == 0
        assert (await nhlpass.first_win_bonus(s, user, DAY3 + timedelta(days=1), False))[0] == 100
        late = END - timedelta(days=2)
        assert nhlpass.final_week(nhlpass.season_at(late), late)
        assert (await nhlpass.add_xp(s, user, 100, late, is_plus=False))[0] == 150
        assert (await nhlpass.add_xp(s, user, 100, DAY3, is_plus=False))[0] == 100


@pytest.mark.db
async def test_pass_boost(session_factory):
    from hockey_bot.bot import keyboards, rendering, texts
    from hockey_bot.game import admin, shop
    from hockey_bot.game.errors import GameError

    sf = session_factory
    uid = await player(sf, 8104)
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        await nhlpass.add_xp(s, user, 1_000, DAY3, is_plus=False)  # level 2 and 200 XP more
        _, levels = await admin.give_pass_boost(s, 1, f"#{uid}", DAY3)
        assert levels == economy.PASS_BOOST_LEVELS
        view = await nhlpass.view(s, uid, DAY3)
        assert view.level == 12 and view.in_level == 200 and view.is_plus  # Pass+ opened too
        _, again = await admin.give_pass_boost(s, 1, f"#{uid}", DAY3)
        assert again == 0  # once a season
        with pytest.raises(GameError):  # season 1 has no «Рывок»
            await nhlpass.boost(s, uid, START - timedelta(hours=1), {})
    assert "pass_boost" in [o.code for o in shop.offers(DAY3)]
    assert "pass_boost" not in [o.code for o in shop.offers(START - timedelta(hours=1))]
    buy = keyboards.offer("pass_boost").inline_keyboard[0][0]
    assert buy.url and "799" in buy.text
    assert rendering.render_summary(texts.offer_text("pass_boost"), "offer")[:2] == b"\xff\xd8"


def test_the_season_post():
    import re

    from hockey_bot.bot import announce

    post = next(p for p in announce.POSTS if p.code == "valhalla_start")
    assert post.dm and post.public_buttons is not None and post.at == economy.PASS_S2_POST_AT
    assert START <= datetime.fromisoformat(post.at) < END
    text = post.text()
    assert len(re.sub(r"<[^>]+>", "", text)) <= 1024
    bare = re.sub(r"<tg-emoji[^>]*>.*?</tg-emoji>", "", text)
    assert not re.findall(r"[\U0001F000-\U0001FAFF☀-➿]", bare)
    assert "Кузн" in text and str(economy.PASS_BOOST_PRICE_RUB) in text
