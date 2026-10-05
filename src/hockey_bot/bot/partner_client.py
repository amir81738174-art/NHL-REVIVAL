"""HTTP client for the partner bot API (ICE Cards). Never raises: None means «unknown»."""

from __future__ import annotations

import logging

import aiohttp

from hockey_bot.game import economy

log = logging.getLogger(__name__)
TIMEOUT = aiohttp.ClientTimeout(total=5)


def configured(settings) -> bool:
    return bool(settings.ice_api_url and settings.ice_api_key)


async def fetch_matches(settings, tg_id: int) -> int | None:
    if not configured(settings):
        return None
    url = settings.ice_api_url.rstrip("/") + "/api/partner/v1/progress"
    try:
        async with aiohttp.ClientSession(timeout=TIMEOUT) as http:
            async with http.get(
                url, params={"tg_id": str(tg_id)}, headers={"X-Partner-Key": settings.ice_api_key}
            ) as resp:
                if resp.status != 200:
                    log.warning("partner progress failed", extra={"count": resp.status})
                    return None
                data = await resp.json(content_type=None)
    except (aiohttp.ClientError, TimeoutError, ValueError):
        log.warning("partner progress unreachable")
        return None
    if data.get("event") != economy.PARTNER_EVENT_CODE or int(data.get("tg_id", 0)) != tg_id:
        return None
    try:
        return max(0, int(data.get("matches", 0)))
    except (TypeError, ValueError):
        return None


async def send_done(settings, tg_id: int) -> bool:
    """Tell the partner that the player finished his games here (optional speed-up)."""
    if not configured(settings):
        return False
    url = settings.ice_api_url.rstrip("/") + "/api/partner/v1/done"
    payload = {"event": economy.PARTNER_EVENT_CODE, "tg_id": tg_id}
    try:
        async with aiohttp.ClientSession(timeout=TIMEOUT) as http:
            async with http.post(
                url, json=payload, headers={"X-Partner-Key": settings.ice_api_key}
            ) as resp:
                return resp.status in (200, 204)
    except (aiohttp.ClientError, TimeoutError):
        return False


async def probe(settings, tg_id: int) -> str:
    """Human-readable connectivity check for /ice_status (no secrets in the output)."""
    if not configured(settings):
        return "не настроен"
    url = settings.ice_api_url.rstrip("/") + "/api/partner/v1/progress"
    try:
        async with aiohttp.ClientSession(timeout=TIMEOUT) as http:
            async with http.get(
                url, params={"tg_id": str(tg_id)}, headers={"X-Partner-Key": settings.ice_api_key}
            ) as resp:
                body = await resp.text()
                if resp.status != 200:
                    return f"ответ {resp.status}"
                data = await resp.json(content_type=None)
    except aiohttp.ClientSSLError:
        return "ошибка сертификата HTTPS"
    except (aiohttp.ClientError, TimeoutError) as exc:
        return f"нет связи ({type(exc).__name__})"
    except ValueError:
        return f"не JSON: {body[:60]}"
    if data.get("event") != economy.PARTNER_EVENT_CODE:
        return f"другой event: {data.get('event')}"
    return f"работает · у вас там {data.get('matches')} игр · active={data.get('active')}"
