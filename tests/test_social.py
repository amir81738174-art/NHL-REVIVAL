"""Cards for joining the channel / chat: hidden until configured, given once."""

from __future__ import annotations

import pytest

from hockey_bot.bot import keyboards
from hockey_bot.db.models import CardTemplate, User
from hockey_bot.game import economy, social

from .test_game_services import new_player

pytestmark = pytest.mark.db


def test_hidden_until_configured(monkeypatch):
    assert "Карты за подписку" not in str(keyboards.friends("https://t.me/x"))
    conf = dict(economy.SOCIAL_CARDS)
    conf["channel"] = (conf["channel"][0], "@faceoff_test", conf["channel"][2])
    monkeypatch.setattr(economy, "SOCIAL_CARDS", conf)
    assert "Карты за подписку" in str(keyboards.friends("https://t.me/x"))
    assert "https://t.me/faceoff_test" in str(keyboards.social(set()))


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
