"""Tiny public site with the documents (needed by the payment provider and Telegram)."""

from __future__ import annotations

import logging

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


def build_app() -> web.Application:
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
    return app


async def start(port: int) -> web.AppRunner:
    runner = web.AppRunner(build_app(), access_log=None)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", port).start()
    log.info("web started", extra={"count": port})
    return runner
