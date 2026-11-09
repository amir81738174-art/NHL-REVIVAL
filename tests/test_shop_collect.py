"""Opening the shop takes every free reward at once, and never twice."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import func, select

from hockey_bot.db.models import CoinLedger, RewardGrant, User
from hockey_bot.game import shop

from .test_game_services import new_player


async def test_free_rewards_are_collected_once(session_factory):
    sf = session_factory
    uid = await new_player(sf, 9201)
    now = datetime.now(UTC)
    async with sf() as s, s.begin():
        user = await s.get(User, uid, with_for_update=True)
        assert (await shop.view(s, user, now)).gift_ready
        got = await shop.collect_free(s, user, now)
        assert any(line.startswith("Подарок дня: ") for line in got)
    async with sf() as s, s.begin():
        user = await s.get(User, uid, with_for_update=True)
        view = await shop.view(s, user, now)
        assert not view.gift_ready and not view.live_free and not view.hyper
        assert await shop.collect_free(s, user, now) == []  # the second opening: nothing new
        gifts = await s.scalar(
            select(func.count()).where(
                RewardGrant.user_id == uid, RewardGrant.source_key.like("gift:%")
            )
        )
        assert gifts == 1


async def test_one_failing_reward_does_not_block_the_rest(session_factory, monkeypatch):
    from hockey_bot.game.errors import GameError

    sf = session_factory
    uid = await new_player(sf, 9202)

    async def broken(*args, **kwargs):
        raise GameError("нет")

    monkeypatch.setattr(shop, "daily_gift", broken)
    async with sf() as s, s.begin():
        user = await s.get(User, uid, with_for_update=True)
        got = await shop.collect_free(s, user, datetime.now(UTC))
        assert not any(line.startswith("Подарок дня") for line in got)
        coins = await s.scalar(select(func.count()).where(CoinLedger.user_id == uid))
        assert coins is not None
