"""The cards of FACEOFF Pass season 2 «Вальхалла»: add them to data/catalog.json and draw them.

    python scripts/build_valhalla_cards.py [--catalog-only]

Ten Nordic NHL players (data from the public NHL API, 2026/27; photos are NHL headshots in
data/special_photos/<KEY>.png):
* valhalla (6, OVR 76) — the season collection: a free-track choice at level 30, the Forge;
* valhalla_pass (3, OVR 77/78/80) — Pass+ exclusives at levels 1/12/30;
* valhalla_legend (1, OVR 82) — the legend of the Forge, one per player.
Stats follow the player's Default card, raised by the OVR difference. Images: Card Studio
template «Valhalla» (looks val1 / val2 / val3) with the fire of the exclusives on the Pass+ cards
and the legend, through scripts/render_staff_cards.cjs, imported into data/season_cards/.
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
# collection, Studio look, Default card id, OVR, photo key, position on the card
CARDS = (
    ("valhalla", "val1", "default:NHL_NY_RANGERS_93_ZIBANEJAD", 76, "ZIBANEJAD", "C"),
    ("valhalla", "val1", "achievements:NHL_TORONTO_88_NYLANDER", 76, "NYLANDER", "RW"),
    ("valhalla", "val1", "default:NHL_CAROLINA_27_EHLERS", 76, "EHLERS", "LW"),
    ("valhalla", "val1", "first_line:NHL_TAMPA_BAY_HEDMAN", 76, "HEDMAN", "LD"),
    ("valhalla", "val1", "default:NHL_DALLAS_4_HEISKANEN", 76, "HEISKANEN", "RD"),
    ("valhalla", "val1", "default:NHL_NASHVILLE_74_SAROS", 76, "SAROS", "G"),
    ("valhalla_pass", "val2", "default:NHL_VANCOUVER_40_PETTERSSON", 77, "PETTERSSON", "C"),
    ("valhalla_pass", "val2", "default:NHL_BUFFALO_26_DAHLIN", 78, "DAHLIN", "LD"),
    ("valhalla_pass", "val2", "default:NHL_DALLAS_96_RANTANEN", 80, "RANTANEN", "RW"),
    ("valhalla_legend", "val3", "default:NHL_FLORIDA_16_BARKOV", 82, "BARKOV", "C"),
)
NUMBERS = {"HEDMAN": 77, "NYLANDER": 88}  # cards whose source has no number


def entries(catalog: dict) -> list[dict]:
    by_id = {c["id"]: c for c in catalog["cards"]}
    out = []
    for collection, _look, source_id, ovr, key, position in CARDS:
        src = by_id[source_id]
        club = src["club"].replace(" ", "_")
        number = src.get("number") or NUMBERS.get(key, 0)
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
                "accent": "#7fd4ff",
                "images": {"archive": "season_cards", "files": []},
            }
        )
    return out


def main() -> None:
    path = ROOT / "data/catalog.json"
    catalog = json.loads(path.read_text("utf-8"))
    new = entries(catalog)
    ours = {c["id"] for c in new}
    catalog["cards"] = [c for c in catalog["cards"] if c["id"] not in ours] + new
    path.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", "utf-8")
    print(f"catalog: {len(new)} Valhalla cards")
    if "--catalog-only" in sys.argv:
        return
    looks = {c[4]: c[1] for c in CARDS}
    jobs = [
        {
            "id": card["id"],
            "collection": looks[card["photo_key"]],
            "firstName": card["first_name"],
            "lastName": card["last_name"],
            "league": "NHL",
            "position": card["position"],
            "number": card["number"],
            "club": card["club"].replace("_", " "),
            "ovr": card["base_ovr"],
            "stats": [card["stats"][k] for k in KEYS],
            "role": "",
            "accent": card["accent"],
            "photo": str(ROOT / "data/special_photos" / f"{card['photo_key']}.png"),
            # the fire of the exclusives (card-studio/dist/fire.js): Pass+ cards and the legend
            "exclusive": card["collection"] in ("valhalla_pass", "valhalla_legend"),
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
