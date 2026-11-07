"""The cards of the event «Neon Coast: Большой куш»: add them to data/catalog.json and draw them.

    python scripts/build_neon_cards.py [--catalog-only]

Thirteen untradable cards at the level of Team of the Month, but below its best (83), in the
Card Studio template «Neon Coast» (card-studio/dist/nc.js), one collection per look and role:

* neon_crown (Wanted, 82) — Jack Eichel, the one card of the top-1;
* neon_wanted (Wanted, 82) — Matthew and Brady Tkachuk, the top 2–3;
* neon_map (Mission Map, 82) — Sebastian Aho, every contract of the week;
* neon_loading (Loading Screen, 82) — Erik Karlsson, Dmitry Orlov: the shop;
* neon_drive (Night Drive, 81) — Pavel Mintyukov, Will Smith: the shop;
* neon_sunset (Sunset, 81) — Sochi: Nikita Gusev, Matvey Guskov, Jesse Graham, Petr Andreyanov:
  the shop and the last shared goal.

Stats follow the player's usual card raised by the OVR difference, or a shape of the position
when the catalog has no card of him. Photos: data/special_photos/<KEY>.png (NHL headshots from the
public NHL API, 2026/27; the Sochi players from hcsochi.ru).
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
LOOKS = {
    "neon_crown": "nc2",
    "neon_wanted": "nc2",
    "neon_map": "nc5",
    "neon_loading": "nc3",
    "neon_drive": "nc4",
    "neon_sunset": "nc1",
}
# a shape around the OVR when the catalog has no usual card of the player
SHAPES = {
    "F": (1, 2, 1, 2, -6, -1),
    "D": (0, -4, 1, -2, 4, 2),
    "G": (-6, -10, -4, -9, 10, 0),
}
CLUBS = {
    "VEGAS": ("Вегас Голден Найтс", "#B4975A"),
    "FLORIDA": ("Флорида Пантерз", "#C8102E"),
    "CAROLINA": ("Каролина Харрикейнз", "#CC0000"),
    "PITTSBURGH": ("Питтсбург Пингвинз", "#FCB514"),
    "SAN_JOSE": ("Сан-Хосе Шаркс", "#006D75"),
    "ANAHEIM": ("Анахайм Дакс", "#F47A38"),
    "SOCHI": ("Сочи", "#00A3E0"),
}
# collection, league, club, first, last, number, position, OVR, photo key, usual card or None
CARDS = (
    ("neon_crown", "NHL", "VEGAS", "JACK", "EICHEL", 9, "C", 82, "EICHEL",
     "default:NHL_VEGAS_9_EICHEL"),
    ("neon_wanted", "NHL", "FLORIDA", "MATTHEW", "TKACHUK", 19, "LW", 82, "MTKACHUK",
     "steampunk_craft:NHL_FLORIDA_19_TKACHUK"),
    ("neon_wanted", "NHL", "FLORIDA", "BRADY", "TKACHUK", 8, "LW", 82, "BTKACHUK",
     "default:NHL_FLORIDA_8_TKACHUK"),
    ("neon_map", "NHL", "CAROLINA", "SEBASTIAN", "AHO", 20, "C", 82, "AHO",
     "nhl_make:NHL_CAROLINA_20_AHO"),
    ("neon_loading", "NHL", "PITTSBURGH", "ERIK", "KARLSSON", 65, "RD", 82, "KARLSSON",
     "default:NHL_PITTSBURGH_65_KARLSSON"),
    ("neon_loading", "NHL", "SAN_JOSE", "DMITRY", "ORLOV", 9, "LD", 82, "ORLOV",
     "achievements:NHL_SAN_JOSE_9_ORLOV"),
    ("neon_drive", "NHL", "ANAHEIM", "PAVEL", "MINTYUKOV", 98, "LD", 81, "MINTYUKOV", None),
    ("neon_drive", "NHL", "SAN_JOSE", "WILL", "SMITH", 2, "C", 81, "WSMITH",
     "default:NHL_SAN_JOSE_2_SMITH"),
    ("neon_sunset", "KHL", "SOCHI", "NIKITA", "GUSEV", 97, "LW", 81, "GUSEV", None),
    ("neon_sunset", "KHL", "SOCHI", "MATVEJ", "GUSKOV", 77, "RW", 81, "GUSKOV",
     "default:KHL_SOCHI_77_GUSKOV"),
    ("neon_sunset", "KHL", "SOCHI", "JESSE", "GRAHAM", 64, "LD", 81, "GRAHAM", None),
    ("neon_sunset", "KHL", "SOCHI", "PETR", "ANDREYANOV", 1, "G", 81, "ANDREYANOV",
     "default:KHL_SOCHI_1_ANDREYANOV"),
)  # fmt: skip


def _group(position: str) -> str:
    return "G" if position == "G" else ("D" if position.endswith("D") else "F")


def stats(ovr: int, position: str, source: dict | None) -> dict[str, int]:
    if source is not None:
        diff = ovr - source["base_ovr"]
        return {k: max(40, min(99, source["stats"][k] + diff)) for k in KEYS}
    shape = SHAPES[_group(position)]
    return {k: max(40, min(99, ovr + d)) for k, d in zip(KEYS, shape, strict=True)}


def entries(catalog: dict) -> list[dict]:
    by_id = {c["id"]: c for c in catalog["cards"]}
    out = []
    for collection, league, club, first, last, number, pos, ovr, key, source_id in CARDS:
        source = by_id.get(source_id) if source_id else None
        if source_id and source is None:
            raise SystemExit(f"{source_id}: not in data/catalog.json")
        club_ru, accent = CLUBS[club]
        out.append(
            {
                "id": f"{collection}:{league}_{club}_{number}_{last}",
                "collection": collection,
                "league": league,
                "club": club,
                "club_ru": club_ru,
                "first_name": first,
                "last_name": last,
                "number": number,
                "position": pos,
                "base_ovr": ovr,
                "stats": stats(ovr, pos, source),
                "has_photo": True,
                "photo_key": key,
                "accent": accent,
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
    print(f"catalog: {len(new)} Neon Coast cards")
    if "--catalog-only" in sys.argv:
        return
    jobs = [
        {
            "id": card["id"],
            "collection": LOOKS[card["collection"]],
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
            "exclusive": card["collection"] == "neon_crown",  # the one card of the top-1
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
