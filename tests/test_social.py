"""Cards for joining the channel / chat: hidden until configured, given once."""

from __future__ import annotations

import pytest

from hockey_bot.bot import keyboards
from hockey_bot.db.models import CardTemplate, User
from hockey_bot.game import economy, social

from .test_game_services import new_player

pytestmark = pytest.mark.db


def test_buttons():
    assert "Наши соцсети" in str(keyboards.more_menu())
    kb = str(keyboards.social(set()))
    assert "https://t.me/nexcoreteam" in kb and "https://t.me/nhl_card" in kb
    assert "Я подписался" in kb
    assert "Я подписался" not in str(keyboards.social({"channel", "chat"}))


async def test_claim_once(session_factory):
    uid = await new_player(session_factory, 7301)
    async with session_factory() as s, s.begin():
        user = await s.get(User, uid)
        card = await social.claim(s, user, "channel")
        assert card is not None and card.template_id == economy.GEEKIE
        assert await social.claim(s, user, "channel") is None
        assert await social.claimed(s, uid) == {"channel"}
        for tid in (economy.GEEKIE, economy.MOROZOV):
            tpl = await s.get(CardTemplate, tid)
            assert tpl.collection == "nhl_make" and not tpl.in_packs


async def test_reminders_every_5_days(session_factory):
    from datetime import UTC, datetime, timedelta

    uid = await new_player(session_factory, 7302)
    now = datetime.now(UTC)
    async with session_factory() as s, s.begin():
        assert uid in {u for u, _ in await social.due(s, now)}
        await social.mark_pinged(s, uid, now)
        assert uid not in {u for u, _ in await social.due(s, now + timedelta(days=4))}
        assert uid in {u for u, _ in await social.due(s, now + timedelta(days=5, minutes=1))}
        await social.mark_pinged(s, uid, now + timedelta(days=5, minutes=1))
        assert uid not in {u for u, _ in await social.due(s, now + timedelta(days=6))}
        user = await s.get(User, uid)
        await social.claim(s, user, "channel")
        await social.claim(s, user, "chat")
        assert uid not in {u for u, _ in await social.due(s, now + timedelta(days=30))}


async def test_prediction_points_never_negative(session_factory):
    from datetime import UTC, datetime, timedelta

    from hockey_bot.db.models import Prediction, RealMatch
    from hockey_bot.game import predictions

    uid = await new_player(session_factory, 7601)
    now = datetime.now(UTC)
    async with session_factory() as s, s.begin():
        season = await predictions.current_season(s, now)
        for i, pts in enumerate([-3, -3, 2, -3, 2, 2]):
            m = RealMatch(
                league="NHL",
                source="t",
                external_id=f"neg{i}",
                starts_at=season.starts_at + timedelta(hours=i + 1),
                home_code="A",
                away_code="B",
                home_name="A",
                away_name="B",
                status="finished",
            )
            s.add(m)
            await s.flush()
            s.add(Prediction(user_id=uid, real_match_id=m.id, pick="home", points=pts))
        await s.flush()
        points, settled, correct = await predictions.season_points(s, uid, season)
    # 0 -> 0 -> 0 -> 2 -> 0 -> 2 -> 4
    assert (points, settled, correct) == (4, 6, 3)
