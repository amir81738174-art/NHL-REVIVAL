"""The Global Series · Finland 2026 cards: add them to data/catalog.json and draw them.

    python scripts/build_global_series_cards.py [--catalog-only]

The three stars of Carolina for the Finland games, collection «global_series», OVR 82–83,
every one exclusive: only the Global Series pack gives them
(game/gseries.py), they are untradable and in no other pack or choice. Stats are shaped by position
from the OVR, like the Team of the Week cards. Images: Card Studio «Global Series · Finland» (gs1,
card-studio/dist/gs.js) with the fire of the exclusives, through scripts/render_staff_cards.cjs,
into data/season_cards/. Photos: NHL headshots in data/special_photos/GS_<KEY>.png.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from build_season_cards import import_png  # noqa: E402

KEYS = ("SKT", "SHT", "PAS", "HND", "DEF", "PHY")
SHAPE = {  # the same shapes as the Team of the Week cards
    "C": (1, 1, 4, 3, -3, -2),
    "LW": (3, 3, 1, 2, -6, -3),
    "RW": (3, 3, 1, 2, -6, -3),
    "D": (-1, -4, 1, -2, 5, 4),
    "G": (2, 1, 0, 1, -1, 2),
}
COLLECTION = "global_series"
# club (as on the Default cards), first, last, number, position, OVR, photo key
PLAYERS = (
    ("CAROLINA", "SEBASTIAN", "AHO", 20, "C", 83, "AHO"),
    ("CAROLINA", "ANDREI", "SVECHNIKOV", 37, "RW", 82, "SVECHNIKOV"),
    ("CAROLINA", "PYOTR", "KOCHETKOV", 52, "G", 82, "KOCHETKOV"),
)
ACCENT = {"CAROLINA": "#CE1126"}


def card_id(club: str, number: int, last: str) -> str:
    return f"{COLLECTION}:NHL_{club.replace(' ', '_')}_{number}_{last}"


def entries(catalog: dict) -> list[dict]:
    club_ru = {c["club"]: c["club_ru"] for c in catalog["cards"] if c["collection"] == "default"}
    return [
        {
            "id": card_id(club, number, last),
            "collection": COLLECTION,
            "league": "NHL",
            "club": club,
            "club_ru": club_ru[club],
            "first_name": first,
            "last_name": last,
            "number": number,
            "position": position,
            "base_ovr": ovr,
            "stats": {k: min(99, ovr + d) for k, d in zip(KEYS, SHAPE[position], strict=True)},
            "has_photo": True,
            "photo_key": f"GS_{photo}",
            "accent": ACCENT[club],
            "images": {"archive": "season_cards", "files": []},
        }
        for club, first, last, number, position, ovr, photo in PLAYERS
    ]


def main() -> None:
    path = ROOT / "data/catalog.json"
    catalog = json.loads(path.read_text("utf-8"))
    new = entries(catalog)
    catalog["cards"] = [c for c in catalog["cards"] if c["collection"] != COLLECTION] + new
    path.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", "utf-8")
    print(f"catalog: {len(new)} Global Series cards")
    if "--catalog-only" in sys.argv:
        return
    jobs = [
        {
            "id": card["id"],
            "collection": "gs1",
            "firstName": card["first_name"],
            "lastName": card["last_name"],
            "league": "NHL",
            "position": card["position"],
            "number": card["number"],
            "club": card["club"],
            "ovr": card["base_ovr"],
            "stats": [card["stats"][k] for k in KEYS],
            "role": "",  # the ribbon: HELSINKI • FINLAND
            "accent": card["accent"],
            "photo": str(ROOT / "data/special_photos" / f"{card['photo_key']}.png"),
            "exclusive": True,  # only from the pack
        }
        for card in new
    ]
    with tempfile.TemporaryDirectory() as tmp:
        jobs_file = Path(tmp) / "jobs.json"
        jobs_file.write_text(json.dumps(jobs), "utf-8")
        out = Path(tmp) / "png"
        subprocess.run(
            ["node", str(ROOT / "scripts/render_staff_cards.cjs"), str(jobs_file), str(out)],
            check=True,
        )
        import_png(out)


if __name__ == "__main__":
    main()
