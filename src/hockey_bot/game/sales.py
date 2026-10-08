"""Fixed-period sales on coin prices (economy.SALES). Nothing random, nothing sold for money.

The same price is shown on every screen and charged: callers use `price(amount, scope, now)`.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

from hockey_bot.game import economy


@dataclass(frozen=True, slots=True)
class Sale:
    percent: int
    title: str
    ends: datetime


def active(scope: str, now: datetime | None = None) -> Sale | None:
    now = now or datetime.now(UTC)
    best = None
    for start, end, percent, title, sc in economy.SALES:
        s, e = datetime.fromisoformat(start), datetime.fromisoformat(end)
        if sc == scope and s <= now < e and (best is None or percent > best.percent):
            best = Sale(percent, title, e)
    return best


def price(amount: int, scope: str, now: datetime | None = None) -> int:
    sale = active(scope, now)
    return amount if sale is None else round(amount * (100 - sale.percent) / 100)


def banner(now: datetime | None = None) -> str | None:
    """«Скидки выходного дня: −30 % на магазин, −25 % на улучшения · до 12.10 00:00 МСК»."""
    from datetime import timedelta

    shop, upgrade = active("shop", now), active("upgrade", now)
    if shop is None and upgrade is None:
        return None
    parts = []
    if shop:
        parts.append(f"−{shop.percent}% на карты в магазине")
    if upgrade:
        parts.append(f"−{upgrade.percent}% на улучшения")
    sale = shop or upgrade
    ends = (sale.ends + timedelta(hours=economy.DAILY_RESET_UTC_OFFSET_HOURS)).strftime(
        "%d.%m %H:%M"
    )
    return f"{sale.title}: " + ", ".join(parts) + f" · до {ends} МСК"
