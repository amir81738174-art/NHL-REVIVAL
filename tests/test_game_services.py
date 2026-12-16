import random
from datetime import datetime
from hockey_bot.db.models import Match
from hockey_bot.game import users
from hockey_bot.game.matches import Timing, lock_match, advance
from .conftest import fast_settings

SETTINGS = fast_settings()
TIMING = Timing.from_settings(SETTINGS)


async def new_player(sf, tg_id: int, side: str = "NHL") -> int:
    async with sf() as s, s.begin():
        user, created = await users.get_or_create_user(s, tg_id, f"Игрок {tg_id}")
        assert created
        await users.choose_side(s, user.id, side, random.Random(tg_id))
        return user.id


async def play_match_to_end(sf, match_id: int, clock_start: datetime) -> Match:
    """Drive a match by calling advance() with a fake clock that jumps over deadlines."""
    t = clock_start
    for _ in range(500):
        async with sf() as s, s.begin():
            m = await lock_match(s, match_id)
            if m.status != "active":
                return m
            t = max(t, m.phase_deadline)
            await advance(s, m, TIMING, t, SETTINGS)
    raise AssertionError("match did not finish")


