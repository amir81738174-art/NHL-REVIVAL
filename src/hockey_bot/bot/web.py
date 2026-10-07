"""Tiny public site with the documents (needed by the payment provider and Telegram)."""

from __future__ import annotations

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


def _routes(app: web.Application, sf, settings, bot) -> None:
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
        _routes(app, sf, settings, bot)
    return app


async def start(port: int, sf=None, settings=None, bot=None) -> web.AppRunner:
    runner = web.AppRunner(build_app(sf, settings, bot), access_log=None)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", port).start()
    log.info("web started", extra={"count": port})
    return runner
