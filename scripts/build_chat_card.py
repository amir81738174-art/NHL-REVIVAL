"""The card of the chat event «Буст чата»: add it to data/catalog.json and draw it.

    python scripts/build_chat_card.py [--catalog-only]

Kirill Kaprizov 81 (collection «chat_boost», untradable), the reward of the last step (50 000
messages) for the players who wrote at least one message in the chat during the event:
economy.COMMUNITY_EVENTS «community» → "card". Stats follow his TOTS exclusive (79) raised by 2.
Image: Card Studio template «Chat Boost · Leather Book» (alb4, the leather album look) without
the fire of the exclusives, through scripts/render_staff_cards.cjs, into data/season_cards/.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from build_season_cards import import_png  # noqa: E402

KEYS = ("SKT", "SHT", "PAS", "HND", "DEF", "PHY")
SOURCE, OVR, KEY = "tots_exclusive:NHL_MINNESOTA_97_KAPRIZOV", 81, "KAPRIZOV"
CARD_ID = "chat_boost:NHL_MINNESOTA_97_KAPRIZOV"


def entry(catalog: dict) -> dict:
    src = next(c for c in catalog["cards"] if c["id"] == SOURCE)
    diff = OVR - src["base_ovr"]
    return {
        "id": CARD_ID,
        "collection": "chat_boost",
        "league": "NHL",
        "club": src["club"].replace(" ", "_"),
        "club_ru": src["club_ru"],
        "first_name": src["first_name"],
        "last_name": src["last_name"],
        "number": src.get("number") or 97,
        "position": src["position"],
        "base_ovr": OVR,
        "stats": {k: min(99, src["stats"][k] + diff) for k in KEYS},
        "has_photo": True,
        "photo_key": KEY,
        "accent": "#e2b65a",
        "images": {"archive": "season_cards", "files": []},
    }


def main() -> None:
    path = ROOT / "data/catalog.json"
    catalog = json.loads(path.read_text("utf-8"))
    card = entry(catalog)
    catalog["cards"] = [c for c in catalog["cards"] if c["id"] != CARD_ID] + [card]
    path.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", "utf-8")
    print("catalog: the chat card")
    if "--catalog-only" in sys.argv:
        return
    job = {
        "id": CARD_ID,
        "collection": "alb4",
        "firstName": card["first_name"],
        "lastName": card["last_name"],
        "league": "NHL",
        "position": card["position"],
        "number": card["number"],
        "club": card["club"].replace("_", " "),
        "ovr": OVR,
        "stats": [card["stats"][k] for k in KEYS],
        "role": "",
        "accent": card["accent"],
        "photo": str(ROOT / "data/special_photos" / f"{KEY}.png"),
        "exclusive": False,  # not an exclusive: no fire
    }
    with tempfile.TemporaryDirectory() as tmp:
        jobs_file = Path(tmp) / "jobs.json"
        jobs_file.write_text(json.dumps([job]), "utf-8")
        out = Path(tmp) / "png"
        subprocess.run(
            ["node", str(ROOT / "scripts/render_staff_cards.cjs"), str(jobs_file), str(out)],
            check=True,
        )
        import_png(out)


if __name__ == "__main__":
    main()
