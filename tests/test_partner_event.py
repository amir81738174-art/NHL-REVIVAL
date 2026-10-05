"""Partner event FACEOFF & ICE Cards: counting, API, reward once, screen."""

from __future__ import annotations

from datetime import timedelta

import pytest
from aiohttp.test_utils import TestClient, TestServer
from sqlalchemy import select, update

from hockey_bot.bot import web
from hockey_bot.db.models import Match, UserCard
from hockey_bot.game import economy, partner, trades
from hockey_bot.game.matches import Timing, create_match

from .conftest import fast_settings
from .test_game_services import new_player

pytestmark = pytest.mark.db
SETTINGS = fast_settings(partner_api_key="secret-key")
TIMING = Timing.from_settings(SETTINGS)
IN_EVENT = partner.START + timedelta(days=1)


async def finished_matches(sf, a: int, b: int, n: int, when=IN_EVENT, mode="ranked") -> None:
    async with sf() as s, s.begin():
        for _ in range(n):
            m = await create_match(s, a, b, mode, TIMING, when)
            await s.execute(
                update(Match)
                .where(Match.id == m.id)
                .values(status="finished", phase="done", finished_at=when)
            )
            from hockey_bot.db.models import User

            await s.execute(update(User).where(User.id.in_([a, b])).values(active_match_id=None))


async def test_counting_and_reward_once(session_factory):
    sf = session_factory
    a, b = await new_player(sf, 4401), await new_player(sf, 4402, "KHL")
    await finished_matches(sf, a, b, 9)
    await finished_matches(sf, a, b, 3, mode="friendly")  # not counted
    await finished_matches(sf, a, b, 2, when=partner.START - timedelta(hours=1))  # before
    async with sf() as s, s.begin():
        assert await partner.own_matches(s, a) == 9
        assert await partner.matches_by_tg(s, 4401) == 9
        assert await partner.matches_by_tg(s, 123) == 0
        await partner.save_partner_count(s, a, 10, IN_EVENT)
        assert await partner.try_reward(s, a, IN_EVENT) is None  # only 9 here
    await finished_matches(sf, a, b, 1)
    async with sf() as s, s.begin():
        assert [u for u, _ in await partner.candidates(s)] == sorted([a, b])
        await partner.save_partner_count(s, a, 3, IN_EVENT)  # never goes back
        assert await partner.partner_count(s, a) == 10
        card = await partner.try_reward(s, a, IN_EVENT)
        assert card is not None and card.template_id == economy.PARTNER_EVENT_CARD
        assert await partner.try_reward(s, a, IN_EVENT) is None
    async with sf() as s:
        owned = (
            await s.scalars(
                select(UserCard).where(
                    UserCard.user_id == a, UserCard.template_id == economy.PARTNER_EVENT_CARD
                )
            )
        ).all()
        assert len(owned) == 1
        assert [u for u, _ in await partner.candidates(s)] == [b]
        assert "newsmaker" in economy.TRADE_LOCKED_COLLECTIONS
        from hockey_bot.game.cards import get_card

        mine = await get_card(s, a, owned[0].id)
        assert trades.lock_reason(mine, 999) is not None


async def test_switch_and_api(session_factory):
    sf = session_factory
    a, b = await new_player(sf, 4411), await new_player(sf, 4412, "KHL")
    await finished_matches(sf, a, b, 10)
    async with sf() as s, s.begin():
        assert not await partner.is_active(s, IN_EVENT)
        await partner.set_enabled(s, True)
        assert await partner.is_active(s, IN_EVENT)
        assert not await partner.is_active(s, partner.END)
    try:
        async with TestClient(TestServer(web.build_app(sf, SETTINGS, None))) as client:
            url = "/api/partner/v1/progress"
            assert (await client.get(url, params={"tg_id": "4411"})).status == 401
            bad = {"X-Partner-Key": "wrong"}
            assert (await client.get(url, params={"tg_id": "4411"}, headers=bad)).status == 401
            ok = {"X-Partner-Key": "secret-key"}
            data = await (await client.get(url, params={"tg_id": "4411"}, headers=ok)).json()
            assert data["event"] == economy.PARTNER_EVENT_CODE
            assert data["matches"] == 10 and data["tg_id"] == 4411
            assert (await client.get(url, params={"tg_id": "x"}, headers=ok)).status == 400
            body = {"event": economy.PARTNER_EVENT_CODE, "tg_id": 4411}
            resp = await client.post("/api/partner/v1/done", json=body, headers=ok)
            assert resp.status == 200
    finally:
        async with sf() as s, s.begin():
            await partner.set_enabled(s, False)


async def test_screen_and_menu_button(session_factory):
    from hockey_bot.bot import keyboards

    from .test_e2e_bot import make_world, onboard

    tg, bot, dp, runner, settings = await make_world(session_factory)
    try:
        p = await onboard(tg, dp, bot, 4421, "Лёша", "Играть за НХЛ")
        await p.send("/ice")
        text = tg.last(4421).text
        assert "ICE Cards" in text and "0/10" in text and "ещё не начался" in text
        assert "Задоров" in text
        keyboards.PARTNER_EVENT_ON = True
        assert "FACEOFF & ICE Cards" in str(keyboards.main_menu())
    finally:
        keyboards.PARTNER_EVENT_ON = False
        await runner.stop()
