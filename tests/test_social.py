"""Cards for joining the channel / chat: hidden until configured, given once."""

from __future__ import annotations

import pytest

from hockey_bot.bot import keyboards
from hockey_bot.db.models import CardTemplate, User
from hockey_bot.game import economy, social

from .test_game_services import new_player

pytestmark = pytest.mark.db


def test_buttons():
    assert "Наши соцсети" in str(keyboards.main_menu())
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
