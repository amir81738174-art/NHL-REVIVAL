from datetime import UTC, datetime, timedelta
from sqlalchemy import update
from hockey_bot.db.models import User
from .test_game_services import new_player


def live_now() -> datetime:
    """Matches take created_at from the database clock: tournament games are started an hour
    after this moment, which must be close to the real time."""
    return datetime.now(UTC) - timedelta(hours=1)


async def veteran(sf, tg_id: int, rating: int = 1000) -> int:
    """A player who may enter tournaments and giveaways: 10+ matches, an old account."""
    uid = await new_player(sf, tg_id)
    async with sf() as s, s.begin():
        await s.execute(
            update(User)
            .where(User.id == uid)
            .values(matches_played=12, rating=rating, created_at=datetime.now(UTC) - timedelta(days=30))
        )
    return uid


