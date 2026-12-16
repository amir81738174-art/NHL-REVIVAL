"""`python -m hockey_bot.tools.sync` — load the card catalog and reference data (idempotent).

Run after `alembic upgrade head` on every deploy (Railway pre-deploy command).
"""

from __future__ import annotations

import asyncio

from hockey_bot.config import load_settings
from hockey_bot.db.session import create_engine, create_session_factory
from hockey_bot.game.catalog_sync import load_catalog_file, seed_reference_data, sync_catalog


async def run() -> None:
    settings = load_settings()
    engine = create_engine(settings.database_url)
    sf = create_session_factory(engine)
    async with sf() as session, session.begin():
        from hockey_bot.game.public_catalog import validate

        count = await sync_catalog(session, validate(load_catalog_file()))
        await seed_reference_data(session)
    await engine.dispose()
    print(f"catalog synced: {count} cards")


def main() -> None:
    asyncio.run(run())


if __name__ == "__main__":
    main()
