"""Load data/catalog.json into card_templates and seed reference data. Idempotent."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import AppSetting, CardTemplate, GameEvent, Product
from hockey_bot.game import economy
from hockey_bot.game.events import FIRST_LINE_CODE, FIRST_LINE_TITLE
from hockey_bot.paths import catalog_path

FIRST_LINE_DAYS = 14


def load_catalog_file(path: Path | None = None) -> dict[str, Any]:
    return json.loads((path or catalog_path()).read_text("utf-8"))


async def sync_catalog(session: AsyncSession, catalog: dict[str, Any]) -> int:
    rows = [
        {
            "id": c["id"],
            "collection": c["collection"],
            "league": c["league"],
            "club": c["club"],
            "club_ru": c["club_ru"],
            "first_name": c["first_name"],
            "last_name": c["last_name"],
            "number": c.get("number"),
            "position": c["position"],
            "base_ovr": c["base_ovr"],
            "stats": c["stats"],
            "has_photo": c["has_photo"],
            "images": c["images"],
            "in_packs": c["collection"] == "default",
            "enabled": True,
        }
        for c in catalog["cards"]
    ]
    if not rows:
        return 0
    stmt = insert(CardTemplate).values(rows)
    stmt = stmt.on_conflict_do_update(
        index_elements=[CardTemplate.id],
        set_={
            key: stmt.excluded[key] for key in rows[0] if key not in {"id", "enabled", "in_packs"}
        }
        | {"updated_at": func.now()},
    )
    await session.execute(stmt)
    return len(rows)


async def seed_reference_data(session: AsyncSession, now: datetime | None = None) -> None:
    now = now or datetime.now(UTC)
    await session.execute(
        insert(GameEvent)
        .values(
            code=FIRST_LINE_CODE,
            title=FIRST_LINE_TITLE,
            starts_at=now,
            ends_at=now + timedelta(days=FIRST_LINE_DAYS),
            active=True,
        )
        .on_conflict_do_nothing()
    )
    await session.execute(
        insert(GameEvent)
        .values(
            code=economy.HW_CODE,
            title=economy.HW_TITLE,
            starts_at=datetime.fromisoformat(economy.HW_START),
            ends_at=datetime.fromisoformat(economy.HALLOWEEN_EVENT_END),
            active=True,
        )
        .on_conflict_do_nothing()
    )
    await session.execute(
        insert(GameEvent)
        .values(
            code=economy.TRICK_CODE,
            title=economy.TRICK_TITLE,
            starts_at=datetime.fromisoformat(economy.TRICK_START),
            ends_at=datetime.fromisoformat(economy.TRICK_END),
            active=True,
        )
        .on_conflict_do_nothing()
    )
    products = [
        *(
            {
                "code": f"pack_{kind}_coins",
                "title": economy.PICKS[kind][0],
                "kind": "pack",
                "price_coins": price,
                "price_stars": None,
                "payload": {"pack_type": kind},
                "enabled": True,
            }
            for kind, price in (
                *economy.SHOP_PRICES.items(),
                *((p["kind"], p["price"]) for p in economy.promos()),
            )
        ),
        {
            "code": "pack_premium_stars",
            "title": "Премиум-пак",
            "kind": "pack",
            "price_coins": None,
            "price_stars": 50,
            "payload": {"pack_type": "premium"},
            "enabled": False,
        },
        {
            "code": "premium_month",
            "title": "Премиум на 30 дней",
            "kind": "premium",
            "price_coins": None,
            "price_stars": 150,
            "payload": {"days": 30},
            "enabled": False,
        },
        {
            "code": "prediction_pass",
            "title": "Prediction Pass",
            "kind": "pass",
            "price_coins": None,
            "price_stars": 100,
            "payload": {},
            "enabled": False,
        },
    ]
    # Prices follow economy.py on every start; the enabled flag stays under admin control.
    stmt = insert(Product).values(products)
    await session.execute(
        stmt.on_conflict_do_update(
            index_elements=[Product.code],
            set_={
                "title": stmt.excluded.title,
                "price_coins": stmt.excluded.price_coins,
                "price_stars": stmt.excluded.price_stars,
                "payload": stmt.excluded.payload,
            },
        )
    )
    await session.execute(
        insert(AppSetting)
        .values(key="matchmaking", value={"enabled": True})
        .on_conflict_do_nothing()
    )


async def catalog_size(session: AsyncSession) -> int:
    return int(await session.scalar(select(func.count()).select_from(CardTemplate)) or 0)
