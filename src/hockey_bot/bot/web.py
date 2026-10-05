"""Tiny public site with the documents (needed by the payment provider and Telegram)."""

from __future__ import annotations

import hmac
import logging
from datetime import UTC, datetime

from aiohttp import web

from hockey_bot.bot import legal

log = logging.getLogger(__name__)

ROUTES = {
    "/agreement": "terms",
    "/terms": "terms",
    "/privacy": "privacy",
    "/prices": "prices",
    "/plans": "prices",
    "/support": "support",
}


def _authorized(request: web.Request, settings) -> bool:
    key = getattr(settings, "partner_api_key", "") if settings else ""
    given = request.headers.get("X-Partner-Key", "")
    return bool(key) and hmac.compare_digest(given.encode(), key.encode())


def _partner_routes(app: web.Application, sf, settings, bot) -> None:
    from sqlalchemy import select

    from hockey_bot.db.models import User
    from hockey_bot.game import economy, partner

    async def progress(request: web.Request) -> web.Response:
        if not _authorized(request, settings):
            return web.json_response({"error": "unauthorized"}, status=401)
        raw = request.query.get("tg_id", "")
        if not raw.isdigit():
            return web.json_response({"error": "tg_id"}, status=400)
        tg_id = int(raw)
        async with sf() as session:
            matches = await partner.matches_by_tg(session, tg_id)
            active = await partner.is_active(session, datetime.now(UTC))
        return web.json_response(
            {
                "event": economy.PARTNER_EVENT_CODE,
                "tg_id": tg_id,
                "matches": matches,
                "need": economy.PARTNER_EVENT_MATCHES,
                "active": active,
            }
        )

    async def done(request: web.Request) -> web.Response:
        """The partner says the player has finished his games there."""
        if not _authorized(request, settings):
            return web.json_response({"error": "unauthorized"}, status=401)
        try:
            data = await request.json()
            tg_id = int(data["tg_id"])
        except (ValueError, KeyError, TypeError):
            return web.json_response({"error": "body"}, status=400)
        if data.get("event") != economy.PARTNER_EVENT_CODE:
            return web.json_response({"error": "event"}, status=400)
        now = datetime.now(UTC)
        async with sf() as session, session.begin():
            if not await partner.is_active(session, now):
                return web.json_response({"ok": False, "reason": "inactive"})
            user_id = await session.scalar(
                select(User.id).where(User.tg_id == tg_id, User.is_bot.is_(False))
            )
            if user_id is None:
                return web.json_response({"ok": False, "reason": "unknown user"})
            await partner.save_partner_count(session, user_id, economy.PARTNER_EVENT_MATCHES, now)
        given = False
        if bot is not None:
            from hockey_bot.bot.partner_sync import reward_and_notify

            given = await reward_and_notify(bot, sf, user_id, tg_id)
        return web.json_response({"ok": True, "rewarded": given})

    async def check_page(request: web.Request) -> web.Response:
        from hockey_bot.bot import check_page as cp
        from hockey_bot.db.models import HumanCheck

        token = request.query.get("t", "")[:32]
        async with sf() as session:
            check = await session.get(HumanCheck, token) if token else None
        if check is None:
            return web.Response(text="Проверка не найдена", status=404)
        return web.Response(text=cp.render(check.params), content_type="text/html")

    async def check_api(request: web.Request) -> web.Response:
        from hockey_bot.bot import check_page as cp
        from hockey_bot.game import antibot

        try:
            data = await request.json()
            token, points = str(data["token"])[:32], data["points"]
        except (ValueError, KeyError, TypeError):
            return web.json_response({"ok": False, "message": "Ошибка данных"}, status=400)
        tg_id = cp.telegram_user_id(str(data.get("initData", "")), settings.bot_token)
        if tg_id is None:
            return web.json_response(
                {"ok": False, "message": "Открой проверку из бота в Telegram."}, status=403
            )
        async with sf() as session, session.begin():
            ok, message, user = await antibot.verify(
                session, token, tg_id, points if isinstance(points, list) else [], datetime.now(UTC)
            )
        if ok and bot is not None and user is not None:
            try:
                from hockey_bot.bot import keyboards

                await bot.send_message(
                    user.tg_id,
                    "✅ Проверка пройдена — можно играть!",
                    reply_markup=keyboards.after_match(),
                )
            except Exception:
                log.warning("check notify failed")
        return web.json_response({"ok": ok, "message": message})

    app.router.add_get("/check", check_page)
    app.router.add_post("/api/check", check_api)
    app.router.add_get("/api/partner/v1/progress", progress)
    app.router.add_post("/api/partner/v1/done", done)


def build_app(sf=None, settings=None, bot=None) -> web.Application:
    async def page(request: web.Request) -> web.Response:
        key = ROUTES[request.path.rstrip("/").removesuffix(".html")]
        return web.Response(text=legal.as_html(key), content_type="text/html")

    async def index(_: web.Request) -> web.Response:
        return web.Response(text=legal.index_html(), content_type="text/html")

    async def health(_: web.Request) -> web.Response:
        return web.Response(text="ok")

    app = web.Application()
    app.router.add_get("/", index)
    app.router.add_get("/health", health)
    for path in ROUTES:
        app.router.add_get(path, page)
        app.router.add_get(path + ".html", page)
    if sf is not None:
        _partner_routes(app, sf, settings, bot)
    return app


async def start(port: int, sf=None, settings=None, bot=None) -> web.AppRunner:
    runner = web.AppRunner(build_app(sf, settings, bot), access_log=None)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", port).start()
    log.info("web started", extra={"count": port})
    return runner
