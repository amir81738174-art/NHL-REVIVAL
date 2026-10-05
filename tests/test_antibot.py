"""Anti-autoclicker: behaviour flags, the drag check judge, signed Mini App requests."""

from __future__ import annotations

import hashlib
import hmac
import json
import math
import random
import time
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode

import pytest
from aiohttp.test_utils import TestClient, TestServer
from sqlalchemy import update

from hockey_bot.bot import check_page, keyboards, web
from hockey_bot.db.models import Match, User
from hockey_bot.game import antibot, matchmaking
from hockey_bot.game.matches import Timing, create_match

from .conftest import fast_settings
from .test_game_services import new_player

SETTINGS = fast_settings(bot_token="42:TEST")
TIMING = Timing.from_settings(SETTINGS)
PARAMS = {
    "puck": [0.5, 0.85],
    "goal": [0.5, 0.15],
    "defender": [0.5, 0.5],
    "r": 0.12,
    "aspect": 1.5,
}


def human_path(seed=1):
    """Curve around the defender's right side, finger wobble, uneven speed and timing."""
    rng = random.Random(seed)
    pts, t = [], 0.0
    n = 60
    for i in range(n + 1):
        k = i / n
        x = 0.5 + math.sin(k * math.pi) * 0.26 + rng.uniform(-0.004, 0.004)
        y = 0.85 - 0.70 * (k - 0.08 * math.sin(2 * math.pi * k))
        t += rng.uniform(8, 30) * (1.6 if 0.3 < k < 0.7 else 1.0)
        pts.append([x, y, t])
    return pts


def test_judge_accepts_human_and_rejects_scripts():
    assert antibot.judge(PARAMS, human_path()) is None
    straight = [[0.5, 0.85 - 0.7 * i / 50, i * 16] for i in range(51)]
    assert antibot.judge(PARAMS, straight) is not None  # through the defender
    robot = [[p[0], p[1], i * 16] for i, p in enumerate(human_path())]
    assert antibot.judge(PARAMS, robot) == "machine-regular events"
    assert antibot.judge(PARAMS, human_path()[:10]) is not None
    missed = human_path()
    missed[-1] = [0.9, 0.9, missed[-1][2]]
    assert antibot.judge(PARAMS, missed) is not None


def test_tactic_buttons_are_shuffled():
    orders = {
        tuple(b.text for b in keyboards.tactics(1, stage, "home").inline_keyboard[0])
        for stage in range(1, 9)
    }
    assert len(orders) > 1
    a = keyboards.tactics(5, 2, "home").inline_keyboard[0]
    b = keyboards.tactics(5, 2, "home").inline_keyboard[0]
    assert [x.text for x in a] == [x.text for x in b]  # stable while the board is edited


def signed(tg_id: int, token: str = "42:TEST") -> str:
    data = {"auth_date": str(int(time.time())), "user": json.dumps({"id": tg_id}), "query_id": "q"}
    check = "\n".join(f"{k}={v}" for k, v in sorted(data.items()))
    secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    data["hash"] = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    return urlencode(data)


def test_init_data_signature():
    assert check_page.telegram_user_id(signed(77), "42:TEST") == 77
    assert check_page.telegram_user_id(signed(77, "other"), "42:TEST") is None
    assert check_page.telegram_user_id("user=%7B%22id%22%3A1%7D&hash=00", "42:TEST") is None


@pytest.mark.db
async def test_afk_farming_requires_check_and_passing_it(session_factory):
    sf = session_factory
    a, b = await new_player(sf, 6601), await new_player(sf, 6602, "KHL")
    now = datetime.now(UTC)
    async with sf() as s, s.begin():
        for i in range(antibot.AFK_MATCHES):
            m = await create_match(s, a, b, "ranked", TIMING, now)
            await s.execute(
                update(Match)
                .where(Match.id == m.id)
                .values(status="finished", phase="done", finished_at=now - timedelta(minutes=i))
            )
            await s.execute(update(User).where(User.id.in_([a, b])).values(active_match_id=None))
        user = await s.get(User, a)
        await antibot.after_match(s, user, now)
        assert antibot.needs_check(user) and user.check_reason.startswith("afk")
    async with sf() as s, s.begin():
        with pytest.raises(antibot.CheckRequired):
            await matchmaking.join_queue(s, a, 6601, TIMING, now)
        check = await antibot.new_check(s, a, now)
        check.params = PARAMS
        token = check.token
    async with TestClient(TestServer(web.build_app(sf, SETTINGS, None))) as client:
        assert (await client.get("/check", params={"t": token})).status == 200
        bad = await client.post(
            "/api/check", json={"token": token, "initData": "", "points": human_path()}
        )
        assert bad.status == 403
        other = await client.post(
            "/api/check", json={"token": token, "initData": signed(6602), "points": human_path()}
        )
        assert (await other.json())["ok"] is False
        robot = [[p[0], p[1], i * 16] for i, p in enumerate(human_path())]
        r = await client.post(
            "/api/check", json={"token": token, "initData": signed(6601), "points": robot}
        )
        assert (await r.json())["ok"] is False
        r = await client.post(
            "/api/check", json={"token": token, "initData": signed(6601), "points": human_path()}
        )
        assert (await r.json())["ok"] is True
    async with sf() as s, s.begin():
        assert not antibot.needs_check(await s.get(User, a))
        assert (await matchmaking.join_queue(s, a, 6601, TIMING, now)).match is None
