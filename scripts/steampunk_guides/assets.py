"""Pictures for the Steampunk guide videos: real bot screens, card images and icons.

    python scripts/steampunk_guides/assets.py <out dir>

Then render the videos with scripts/steampunk_guides/render.cjs (see there).
"""

from __future__ import annotations

import shutil
import sys
from datetime import UTC, datetime
from pathlib import Path

from hockey_bot.bot import rendering, texts
from hockey_bot.bot.rendering import asset_name
from hockey_bot.game import economy
from hockey_bot.game import steampunk as sp
from hockey_bot.paths import project_root

CARDS = {
    "mamin": economy.SP_BUNDLE_EXCLUSIVE,
    "mcavoy": economy.SP_CRAFT[0][0],
    "guryanov": economy.SP_CRAFT[1][0],
    "tkachuk": economy.SP_CRAFT[2][0],
    "pick1": "steampunk:NHL_NEW_JERSEY_13_HISCHIER",
    "pick2": "steampunk:KHL_CSKA_10_KOSTIN",
    "pick3": "steampunk:NHL_NASHVILLE_9_FORSBERG",
}


def main(out: Path) -> None:
    root = project_root()
    out.mkdir(parents=True, exist_ok=True)
    for name, template in CARDS.items():
        shutil.copy(root / "data/season_cards" / asset_name(template, 0), out / f"{name}.jpg")
    assets = root / "src/hockey_bot/bot/assets"
    for code in sp.GEAR_ORDER:
        for tier in ("steel", "brass", "gold"):
            shutil.copy(assets / "steampunk" / f"{code}-{tier}.png", out / f"{code}-{tier}.png")
    for icon in ("gears", "blueprints"):
        shutil.copy(assets / "currency" / f"{icon}.png", out / f"{icon}.png")
    items = [("steam_shot", 2, "Ткачук"), ("clockwork", 1, "Мамин"), ("lucky_gear", 1, None)]
    view = sp.View(True, 185, 2, 7, items, set())
    when = datetime.fromisoformat(economy.SP_START).astimezone(UTC)
    (out / "screen_main.jpg").write_bytes(
        rendering.render_summary(texts.steampunk_text(view, when), "steampunk")
    )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
