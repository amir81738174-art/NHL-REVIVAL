"""Add the special collections NHL Make and Cap Hit to data/catalog.json.

    python scripts/build_special_collections.py

Images are rendered afterwards with scripts/render_season_cards.cjs (themes in
scripts/card_themes.js) and imported with build_season_cards.py --from-png.
Players without a good photo get the Card Studio placeholder (initials, NO PHOTO).
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KEYS = ("SKT", "SHT", "PAS", "HND", "DEF", "PHY")
# position-shaped stat offsets from OVR
SHAPE = {
    "C": (1, 1, 3, 2, -3, -2),
    "LW": (2, 3, 0, 2, -4, -1),
    "RW": (2, 3, 0, 2, -4, -1),
    "LD": (0, -2, 1, -1, 4, 2),
    "RD": (0, -2, 1, -1, 4, 2),
    "G": (0, 0, 0, 0, 0, 0),
}
# NHL Make cards credit the fan who made them.
MAKERS = {
    "MCKENNA": "MADE BY FUCKPHYSICS",
    "MAGGIO": "MADE BY FUCKPHYSICS",
    "AHO": "MADE BY TOLCHI37",
    "GEEKIE": "MADE BY EPSTEIN",
    "MOROZOV": "MADE BY EPSTEIN",
}
# collection, league, club, club_ru, first, last, number, position, ovr, photo key
PLAYERS = [
    (
        "nhl_make",
        "NHL",
        "TORONTO",
        "Торонто Мэйпл Лифс",
        "GAVIN",
        "MCKENNA",
        92,
        "LW",
        78,
        "MCKENNA",
    ),
    (
        "nhl_make",
        "NHL",
        "NY_ISLANDERS",
        "Нью-Йорк Айлендерс",
        "MATTHEW",
        "MAGGIO",
        71,
        "RW",
        78,
        "MAGGIO",
    ),
    (
        "nhl_make",
        "NHL",
        "CAROLINA",
        "Каролина Харрикейнз",
        "SEBASTIAN",
        "AHO",
        20,
        "C",
        75,
        "AHO",
    ),
    ("nhl_make", "NHL", "BOSTON", "Бостон Брюинз", "MORGAN", "GEEKIE", 39, "C", 73, "GEEKIE"),
    ("nhl_make", "KHL", "SPARTAK", "Спартак", "IVAN", "MOROZOV", None, "C", 73, "MOROZOV"),
    (
        "cap_hit",
        "NHL",
        "COLORADO",
        "Колорадо Эвеланш",
        "CALE",
        "MAKAR",
        8,
        "RD",
        79,
        "NHL_COLORADO_8_MAKAR",
    ),
    (
        "cap_hit",
        "NHL",
        "SAN_JOSE",
        "Сан-Хосе Шаркс",
        "MACKLIN",
        "CELEBRINI",
        71,
        "C",
        78,
        "NHL_SAN_JOSE_71_CELEBRINI",
    ),
    (
        "cap_hit",
        "NHL",
        "ANAHEIM",
        "Анахайм Дакс",
        "LEO",
        "CARLSSON",
        91,
        "C",
        78,
        "NHL_ANAHEIM_91_CARLSSON",
    ),
    (
        "cap_hit",
        "NHL",
        "MINNESOTA",
        "Миннесота Уайлд",
        "KIRILL",
        "KAPRIZOV",
        97,
        "LW",
        77,
        "KAPRIZOV",
    ),
    ("cap_hit", "NHL", "CHICAGO", "Чикаго Блэкхокс", "CONNOR", "BEDARD", 98, "C", 76, "BEDARD"),
    (
        "cap_hit",
        "NHL",
        "EDMONTON",
        "Эдмонтон Ойлерз",
        "LEON",
        "DRAISAITL",
        29,
        "RW",
        75,
        "NHL_EDMONTON_29_DRAISAITL",
    ),
    (
        "cap_hit",
        "NHL",
        "VEGAS",
        "Вегас Голден Найтс",
        "JACK",
        "EICHEL",
        9,
        "C",
        74,
        "NHL_VEGAS_9_EICHEL",
    ),
    (
        "cap_hit",
        "KHL",
        "AVTOMOBILIST",
        "Автомобилист",
        "ALEXANDER",
        "BARABANOV",
        None,
        "LW",
        79,
        None,
    ),
    ("cap_hit", "KHL", "AVANGARD", "Авангард", "MICHAEL", "MCLEOD", None, "C", 78, None),
    ("cap_hit", "KHL", "AK_BARS", "Ак Барс", "ALEXANDER", "KHMELEVSKI", None, "C", 78, None),
    ("cap_hit", "KHL", "SKA", "СКА", "ROCCO", "GRIMALDI", None, "RW", 77, None),
    (
        "cap_hit",
        "KHL",
        "AVTOMOBILIST",
        "Автомобилист",
        "DANIEL",
        "SPRONG",
        11,
        "LW",
        76,
        "KHL_AVTOMOBILIST_11_SPRONG",
    ),
    ("cap_hit", "KHL", "METALLURG", "Металлург Мг", "VLADIMIR", "TKACHEV", None, "C", 75, None),
    (
        "cap_hit",
        "KHL",
        "AVANGARD",
        "Авангард",
        "KONSTANTIN",
        "OKULOV",
        17,
        "RW",
        74,
        "KHL_AVANGARD_17_OKULOV",
    ),
]


def main() -> None:
    path = ROOT / "data/catalog.json"
    catalog = json.loads(path.read_text(encoding="utf-8"))
    collections = {p[0] for p in PLAYERS}
    cards = [c for c in catalog["cards"] if c["collection"] not in collections]
    for col, league, club, club_ru, first, last, number, pos, ovr, photo in PLAYERS:
        cards.append(
            {
                "id": f"{col}:{league}_{club}_{number or 0}_{last}",
                "collection": col,
                "league": league,
                "club": club,
                "club_ru": club_ru,
                "first_name": first,
                "last_name": last,
                "number": number,
                "position": pos,
                "base_ovr": ovr,
                "stats": {k: min(99, ovr + d) for k, d in zip(KEYS, SHAPE[pos], strict=True)},
                "has_photo": photo is not None,
                "photo_key": photo,
                "accent": "#0b0b0c",
                **({"maker": MAKERS[last]} if last in MAKERS else {}),
                "images": {"archive": "season_cards", "files": []},
            }
        )
    catalog["cards"] = cards
    path.write_text(json.dumps(catalog, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(PLAYERS)} special cards; catalog {len(cards)}")


if __name__ == "__main__":
    main()
