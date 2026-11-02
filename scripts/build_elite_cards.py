"""The cards of the event «Элита FACEOFF»: add them to data/catalog.json and draw them.

    python scripts/build_elite_cards.py [--catalog-only]

Six NHL players (photos are NHL headshots in data/special_photos/<KEY>.png), all untradable:
* elite (1, OVR 74) — the start card, given at the entry into the elite;
* elite_pick (3, OVR 77) — the choice of the shop and of the top 2–5;
* elite_gold (1, OVR 80) — the shared goal «40 в элите»;
* elite_crown (1, OVR 82) — the one card of the top-1.
Stats follow the player's source card, raised by the OVR difference. Images: Card Studio template
«Pink Elite · Duotone» (pink1, the whole art in the pink of the avatar), the pill holds the label,
through scripts/render_staff_cards.cjs, imported into data/season_cards/.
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
# collection, source card id, OVR, photo key, position, the pill on the card
CARDS = (
    ("elite", "live:NHL_ANAHEIM_61_GAUTHIER", 74, "GAUTHIER", "LW", "COMMUNITY ELITE"),
    ("elite_pick", "cap_hit:NHL_CHICAGO_98_BEDARD", 77, "BEDARD", "C", "COMMUNITY ELITE"),
    ("elite_pick", "tots:NHL_MINNESOTA_43_HUGHES", 77, "HUGHES", "LD", "COMMUNITY ELITE"),
    ("elite_pick", "default:NHL_EDMONTON_2_BOUCHARD", 77, "BOUCHARD", "RD", "COMMUNITY ELITE"),
    ("elite_gold", "default:NHL_BOSTON_88_PASTRNAK", 80, "PASTRNAK", "RW", "ELITE · 40"),
    ("elite_crown", "tots:NHL_EDMONTON_97_MCDAVID", 82, "MCDAVID", "C", "ELITE · TOP 1"),
)
NUMBERS = {"GAUTHIER": 61, "BEDARD": 98, "HUGHES": 43, "BOUCHARD": 2, "PASTRNAK": 88, "MCDAVID": 97}


def entries(catalog: dict) -> list[dict]:
    by_id = {c["id"]: c for c in catalog["cards"]}
    out = []
    for collection, source_id, ovr, key, position, label in CARDS:
        src = by_id[source_id]
        club = src["club"].replace(" ", "_")
        number = src.get("number") or NUMBERS[key]
        diff = ovr - src["base_ovr"]
        out.append(
            {
                "id": f"{collection}:NHL_{club}_{number}_{key}",
                "collection": collection,
                "league": "NHL",
                "club": club,
                "club_ru": src["club_ru"],
                "first_name": src["first_name"],
                "last_name": src["last_name"],
                "number": number,
                "position": position,
                "base_ovr": ovr,
                "stats": {k: min(99, src["stats"][k] + diff) for k in KEYS},
                "has_photo": True,
                "photo_key": key,
                "accent": "#ff4fa3",
                "images": {"archive": "season_cards", "files": []},
                "_label": label,
            }
        )
    return out


def main() -> None:
    path = ROOT / "data/catalog.json"
    catalog = json.loads(path.read_text("utf-8"))
    new = entries(catalog)
    labels = {c["id"]: c.pop("_label") for c in new}
    ours = {c["id"] for c in new}
    catalog["cards"] = [c for c in catalog["cards"] if c["id"] not in ours] + new
    path.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", "utf-8")
    print(f"catalog: {len(new)} Elite cards:", ", ".join(sorted(ours)))
    if "--catalog-only" in sys.argv:
        return
    jobs = [
        {
            "id": card["id"],
            "collection": "pink1",
            "firstName": card["first_name"],
            "lastName": card["last_name"],
            "league": "NHL",
            "position": card["position"],
            "number": card["number"],
            "club": card["club"].replace("_", " "),
            "ovr": card["base_ovr"],
            "stats": [card["stats"][k] for k in KEYS],
            "role": labels[card["id"]],
            "accent": card["accent"],
            "photo": str(ROOT / "data/special_photos" / f"{card['photo_key']}.png"),
            "exclusive": False,  # the orange fire does not go with the pink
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
