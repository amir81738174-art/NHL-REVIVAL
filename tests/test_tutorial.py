"""Tutorial: five steps checked against real actions, rewards once, skippable."""

from __future__ import annotations

import re
from datetime import UTC, datetime

import pytest
from sqlalchemy import select, update

from hockey_bot.bot import keyboards, texts
from hockey_bot.db.models import CardTemplate, RewardGrant, User, UserCard
from hockey_bot.game import cards, economy, tutorial
from hockey_bot.game.errors import AlreadyDone, GameError

from .test_game_services import new_player


def test_texts_and_buttons():
    view = tutorial.View(0, False)
    text = texts.tutorial_text(view)
    assert "шаг 1 из 5" in text and "Давление бьёт Баланс" in text and "пропустить" in text
    bare = re.sub(r"<tg-emoji[^>]*>.*?</tg-emoji>", "", text)
    assert not re.findall(r"[\U0001F000-\U0001FAFF☀-➿▫]", bare)
    kb = str(keyboards.tutorial(view))
    assert "tut_skip" in kb and "Найти соперника" in kb
    assert "tut_claim" in str(keyboards.tutorial(tutorial.View(0, True)))
    assert "Открыть коллекцию" in str(keyboards.tutorial(tutorial.View(4, False)))
    menu = str(keyboards.main_menu("Обучение · шаг 1 из 5"))
    assert "action=tut" in menu or ":tut" in menu
    assert "Обучение пройдено" in texts.tutorial_text(None)


@pytest.mark.db
async def test_five_steps_in_order_rewards_once(session_factory):
    sf = session_factory
    uid = await new_player(sf, 7201)
    async with sf() as s, s.begin():
        user = await s.get(User, uid)
        coins = user.coins
        assert await tutorial.view(s, user) == tutorial.View(0, False)
        with pytest.raises(GameError):
            await tutorial.claim(s, user)
        user.matches_played = 1
        view, _ = await tutorial.claim(s, user)  # step 1: a match
        assert view == tutorial.View(1, False)
        await s.refresh(user)
        assert user.coins == coins + 100
        s.add(RewardGrant(user_id=uid, source_key="gift:2026-10-15", payload={}))
        await s.flush()
        view, _ = await tutorial.claim(s, user)  # step 2: the daily gift
        assert view == tutorial.View(2, False)  # only starter cards in the line
        tpl = await s.scalar(
            select(CardTemplate).where(
                CardTemplate.collection == "default", CardTemplate.position == "C"
            )
        )
        new = await cards.add_card(s, uid, tpl.id, source="test")
        await cards.set_slot(s, uid, "C", new.id)
        view, _ = await tutorial.claim(s, user)  # step 3: a new card in the line
        assert view == tutorial.View(3, False)
        s.add(RewardGrant(user_id=uid, source_key="sbc:first", payload={}))
        await s.flush()
        view, _ = await tutorial.claim(s, user)  # step 4: a squad building challenge
        assert view == tutorial.View(4, False)
        await s.execute(update(UserCard).where(UserCard.id == new.id).values(level=1))
        view, reward = await tutorial.claim(s, user)  # step 5: an upgrade
        assert view is None and reward
        with pytest.raises(GameError):
            await tutorial.claim(s, user)


@pytest.mark.db
async def test_skip_and_old_players(session_factory):
    sf = session_factory
    uid = await new_player(sf, 7202)
    old = await new_player(sf, 7203)
    async with sf() as s, s.begin():
        assert await tutorial.skip(s, uid)
        assert not await tutorial.skip(s, uid)
        assert await tutorial.view(s, await s.get(User, uid)) is None
        veteran = await s.get(User, old)
        veteran.created_at = datetime(2026, 10, 1, tzinfo=UTC)
        veteran.matches_played = economy.TUTORIAL_MAX_MATCHES
        assert await tutorial.view(s, veteran) is None
        with pytest.raises((GameError, AlreadyDone)):
            await tutorial.claim(s, veteran)
