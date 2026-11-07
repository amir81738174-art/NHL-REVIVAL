"""The exclusive cards of the «Альбом»: add them to data/catalog.json and draw them.

    python scripts/build_album_cards.py [--catalog-only]

Five cards, collection `album`, one per milestone of game/album.py (economy.ALBUM_MILESTONES):
10 pages — Nečas 77, 25 pages — Bedard 79, every KHL club — Barabanov 80, every NHL club —
MacKinnon 81, the whole album — Ovechkin 82. Stats follow the player's source card raised by
the OVR difference. Images: Card Studio template «Album · Leather Book» (alb3) with the fire of
the exclusives, through scripts/render_staff_cards.cjs, imported into data/season_cards/.
Photos: data/special_photos/<KEY>.png (NHL headshots; Barabanov from the Card Studio photos).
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
LOOK = "alb3"
# source card id, OVR, photo key
CARDS = (
    ("default:NHL_COLORADO_88_NECAS", 77, "NECAS"),
    ("cap_hit:NHL_CHICAGO_98_BEDARD", 79, "BEDARD"),
    ("cap_hit:KHL_AVTOMOBILIST_0_BARABANOV", 80, "BARABANOV"),
    ("default:NHL_COLORADO_29_MACKINNON", 81, "MACKINNON"),
    ("career:NHL_WASHINGTON_8_OVECHKIN", 82, "OVECHKIN"),
)


def card_id(src: dict, key: str) -> str:
    return f"album:{src['league']}_{src['club'].replace(' ', '_')}_{src.get('number') or 0}_{key}"


def entries(catalog: dict) -> list[dict]:
    by_id = {c["id"]: c for c in catalog["cards"]}
    out = []
    for source_id, ovr, key in CARDS:
        src = by_id[source_id]
        diff = ovr - src["base_ovr"]
        out.append(
            {
                "id": card_id(src, key),
                "collection": "album",
                "league": src["league"],
                "club": src["club"].replace(" ", "_"),
                "club_ru": src["club_ru"],
                "first_name": src["first_name"],
                "last_name": src["last_name"],
                "number": src.get("number") or 0,
                "position": src["position"],
                "base_ovr": ovr,
                "stats": {k: min(99, src["stats"][k] + diff) for k in KEYS},
                "has_photo": True,
                "photo_key": key,
                "accent": "#e2b65a",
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
    print(f"catalog: {len(new)} album cards")
    if "--catalog-only" in sys.argv:
        return
    jobs = [
        {
            "id": card["id"],
            "collection": LOOK,
            "firstName": card["first_name"],
            "lastName": card["last_name"],
            "league": card["league"],
            "position": card["position"],
            "number": card["number"],
            "club": card["club"].replace("_", " "),
            "ovr": card["base_ovr"],
            "stats": [card["stats"][k] for k in KEYS],
            "role": "",
            "accent": card["accent"],
            "photo": str(ROOT / "data/special_photos" / f"{card['photo_key']}.png"),
            "exclusive": True,  # the fire of the exclusives (card-studio/dist/fire.js)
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
