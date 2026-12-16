"""Entry point: `python -m hockey_bot` starts the Telegram bot (long polling)."""

from __future__ import annotations

import asyncio
import logging
import signal

from hockey_bot.bot.app import COMMANDS, build_dispatcher, create_bot
from hockey_bot.bot.realsync import RealSync
from hockey_bot.config import load_settings
from hockey_bot.db.session import create_engine, create_session_factory
from hockey_bot.game.catalog_sync import (
    catalog_size,
    load_catalog_file,
    seed_reference_data,
    sync_catalog,
)
from hockey_bot.logging_setup import setup_logging
from hockey_bot.tools.predeploy import upgrade_database

log = logging.getLogger("hockey_bot")


async def run() -> None:
    settings = load_settings()
    setup_logging(settings.log_level)
    if settings.test_mode:  # a test bot: season 2 now, no posts to the real chat and channel
        from hockey_bot.game import testmode

        start = testmode.apply(settings.test_season_start)
        log.warning("TEST MODE: FACEOFF Pass season 2 from %s", start.isoformat())
    if not settings.admin_ids or min(settings.admin_ids) <= 0:
        raise SystemExit("Set positive ADMIN_IDS")
    if not settings.bot_token:
        raise SystemExit("BOT_TOKEN is not set")
    if not settings.database_url:
        raise SystemExit("DATABASE_URL is not set")

    # Migrations run on every start as well (idempotent), so the bot never starts on an
    # empty schema even if the platform skipped the pre-deploy step.
    await asyncio.to_thread(upgrade_database)
    setup_logging(settings.log_level)  # alembic's fileConfig replaces logging handlers

    engine = create_engine(settings.database_url)
    sf = create_session_factory(engine)
    async with sf() as session, session.begin():
        # Upsert on every start: new season collections arrive with a deploy.
        before = await catalog_size(session)
        from hockey_bot.game.public_catalog import ready, validate

        catalog = validate(load_catalog_file())
        count = await sync_catalog(session, catalog)
        log.info("card catalog synced", extra={"count": count, "before": before})
        await seed_reference_data(session)

    if not ready(catalog):
        from hockey_bot.lobby import serve

        try:
            await serve(sf, settings)
        finally:
            await engine.dispose()
        return
    bot = create_bot(settings.bot_token)
    site = None
    runner = None
    realsync = None
    from hockey_bot.loop_watchdog import LoopWatchdog

    watchdog = LoopWatchdog()
    watchdog.start()
    try:
        me = await bot.get_me()
        from hockey_bot.bot import legal
        from hockey_bot.game import economy

        legal.BOT_USERNAME = economy.PUBLIC_BOT = me.username or ""
        dp, runner, _ = build_dispatcher(bot, settings, sf, me.username or "")
        from hockey_bot.bot import presentation

        await presentation.configure(sf)
        await bot.set_my_commands(COMMANDS)
        await bot.delete_webhook(drop_pending_updates=False)

        runner.start()
        if settings.web_port:
            from hockey_bot.bot import web

            site = await web.start(settings.web_port, sf, settings, bot)
        # Background jobs for private campaigns and partner channels are opt-in.
        if settings.stats_api_token:
            realsync = RealSync(sf, settings, bot)
            realsync.start()
        stop = asyncio.Event()
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGTERM, signal.SIGINT):
            try:
                loop.add_signal_handler(sig, stop.set)
            except NotImplementedError:  # Windows
                pass

        polling = asyncio.create_task(
            dp.start_polling(
                bot, allowed_updates=dp.resolve_used_update_types(), handle_signals=False
            )
        )
        log.info("bot started", extra={"count": len(settings.admin_ids)})
        await asyncio.wait(
            [polling, asyncio.create_task(stop.wait())], return_when=asyncio.FIRST_COMPLETED
        )
        log.info("shutting down")
        if not polling.done():
            await dp.stop_polling()
    finally:
        if site is not None:
            await site.cleanup()
        if realsync is not None:
            await realsync.stop()
        if runner is not None:
            await runner.stop()
        await watchdog.stop()
        await bot.session.close()
        await engine.dispose()


def main() -> None:
    asyncio.run(run())


if __name__ == "__main__":
    main()
