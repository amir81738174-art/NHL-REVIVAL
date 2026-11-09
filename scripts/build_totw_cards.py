"""Team of the Week (from Week 05) and Team of the Month cards: add them to the catalog, draw them.

    python scripts/build_totw_cards.py [--catalog-only]

Weeks 01–04 keep their old images (the dark gold Studio template). From Week 05 the cards are
drawn with the Card Studio look «Team of the Week · Holo» (tw2, card-studio/dist/tm.js), the
week in the header pill. Team of the Month (collection `totm`, OVR 81–83) uses «Team of the
Month · Platinum» (totm2) with the month in the pill; its id suffix is the month (_OCT).
Stats are shaped by position from the OVR, like the earlier weeks.
NHL photos are NHL headshots in data/special_photos/<KEY>.png; a player without one gets the
Studio placeholder (initials, NO PHOTO). A jersey number we could not confirm stays empty.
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
# stat offsets from the OVR, the same shapes as Week 04
SHAPE = {
    "C": (1, 1, 4, 3, -3, -2),
    "LW": (3, 3, 1, 2, -6, -3),
    "RW": (3, 3, 1, 2, -6, -3),
    "D": (-1, -4, 1, -2, 5, 4),
    "G": (2, 1, 0, 1, -1, 2),
}
# suffix -> (collection, Studio look, header text, players)
# player: league, club (as on the Default cards), first, last, number, position, OVR, photo key
SETS = {
    # 02.11–08.11, ratings 80–82 (one below Team of the Month). NHL: boxscores of all 51 games,
    # nobody from an earlier week (Quinn Hughes is left to Team of the Month). KHL: the league's
    # players of week 9 (Boyarkin, Rafikov, Legare; the rookie Zagrebin was TOTW in Week 03) and the
    # week's reviews: Gusev (the OT winner over Dinamo Minsk, an 11-game point streak, a club
    # record), Korobkin (two goals, one shorthanded, in Metallurg 8:1 Neftekhimik), Dronov (a goal
    # in Traktor's 5:3 comeback over Ak Bars).
    "_W06": (
        "totw",
        "tw2",
        "WEEK 06",
        (
            ("NHL", "NEW JERSEY", "JESPER", "BRATT", 63, "LW", 80, "BRATT"),
            ("NHL", "ANAHEIM", "MIKAEL", "GRANLUND", 64, "C", 82, "GRANLUND"),
            ("NHL", "ANAHEIM", "BECKETT", "SENNECKE", 45, "RW", 81, "SENNECKE"),
            ("NHL", "TAMPA BAY", "ERIK", "CERNAK", 81, "D", 81, "CERNAK"),
            ("NHL", "DALLAS", "THOMAS", "HARLEY", 55, "D", 80, "HARLEY"),
            ("NHL", "NEW JERSEY", "CONNOR", "HELLEBUYCK", 37, "G", 80, "HELLEBUYCK"),
            ("KHL", "METALLURG", "EGOR", "KOROBKIN", 94, "LW", 80, "KOROBKIN"),
            ("KHL", "SOCHI", "NIKITA", "GUSEV", None, "C", 81, "GUSEV"),
            ("KHL", "TRAKTOR", "NATHAN", "LEGARE", 29, "RW", 81, "LEGARE"),
            ("KHL", "LOKOMOTIV", "RUSHAN", "RAFIKOV", 87, "D", 81, "RAFIKOV"),
            ("KHL", "TRAKTOR", "GRIGORIY", "DRONOV", 2, "D", 80, "DRONOV"),
            ("KHL", "ADMIRAL", "NIKITA", "BOYARKIN", 1, "G", 82, "BOYARKIN"),
        ),
    ),
    # 26.10–01.11. NHL: boxscores of all 47 games, nobody from an earlier week. KHL: the league's
    # players of week 8 (Motorygin, Machulin, Vinogradov; the rookie Zagrebin was TOTW in Week 03),
    # Sovsport's team of the week (Massie, Mamin; McLeod was TOTW in Week 03) and Fiore (1+2 in
    # Lokomotiv 6:2 Sochi, 29.10).
    "_W05": (
        "totw",
        "tw2",
        "WEEK 05",
        (
            ("NHL", "ANAHEIM", "CUTTER", "GAUTHIER", 61, "LW", 78, "GAUTHIER"),
            ("NHL", "BUFFALO", "TAGE", "THOMPSON", 72, "C", 78, "THOMPSON"),
            ("NHL", "CALGARY", "MATT", "CORONATO", 27, "RW", 77, "CORONATO"),
            ("NHL", "LOS ANGELES", "DREW", "DOUGHTY", 8, "D", 77, "DOUGHTY"),
            ("NHL", "ANAHEIM", "JACKSON", "LACOMBE", 2, "D", 76, "LACOMBE"),
            ("NHL", "CAROLINA", "PYOTR", "KOCHETKOV", 52, "G", 77, "KOCHETKOV"),
            ("KHL", "TORPEDO", "YEGOR", "VINOGRADOV", 92, "LW", 78, "VINOGRADOV"),
            ("KHL", "LOKOMOTIV", "GIOVANNI", "FIORE", 13, "C", 76, "FIORE"),
            ("KHL", "CSKA", "MAXIM", "MAMIN", 98, "RW", 77, "MAMIN"),
            ("KHL", "AMUR", "VASILY", "MACHULIN", 23, "D", 77, "MACHULIN"),
            ("KHL", "BARYS", "JAKE", "MASSIE", 2, "D", 76, "MASSIE"),
            ("KHL", "DINAMO MOSCOW", "MAXIM", "MOTORYGIN", 99, "G", 78, "MOTORYGIN"),
        ),
    ),
    # October 2026. NHL: boxscores of all 218 games of the month (points, wins). KHL: the league's
    # players of October (Shutov, Kaldis, Todd, the rookie Zagrebin), the scoring leader Bailey and
    # Dronov, one of the top scoring defencemen.
    "_OCT": (
        "totm",
        "totm2",
        "OCTOBER",
        (
            ("NHL", "MINNESOTA", "KIRILL", "KAPRIZOV", 97, "LW", 82, "KAPRIZOV"),
            ("NHL", "EDMONTON", "CONNOR", "MCDAVID", 97, "C", 83, "MCDAVID"),
            ("NHL", "BOSTON", "DAVID", "PASTRNAK", 88, "RW", 81, "PASTRNAK"),
            ("NHL", "MINNESOTA", "QUINN", "HUGHES", 43, "D", 82, "HUGHES"),
            ("NHL", "EDMONTON", "EVAN", "BOUCHARD", 2, "D", 81, "BOUCHARD"),
            ("NHL", "CAROLINA", "PYOTR", "KOCHETKOV", 52, "G", 81, "KOCHETKOV"),
            ("KHL", "BARYS", "JUSTIN", "BAILEY", 8, "LW", 81, "BAILEY"),
            ("KHL", "SALAVAT YULAEV", "MAXIM", "ZAGREBIN", 37, "C", 81, "ZAGREBIN"),
            ("KHL", "METALLURG", "NATHAN", "TODD", 27, "RW", 82, "TODD"),
            ("KHL", "SEVERSTAL", "YANNI", "KALDIS", 8, "D", 82, "KALDIS"),
            ("KHL", "TRAKTOR", "GRIGORIY", "DRONOV", 2, "D", 81, "DRONOV"),
            ("KHL", "BARYS", "ANDREI", "SHUTOV", 43, "G", 82, "SHUTOV"),
        ),
    ),
}


def entries(catalog: dict) -> list[tuple[dict, str, str]]:
    club_ru = {c["club"]: c["club_ru"] for c in catalog["cards"] if c["collection"] == "default"}
    out = []
    for suffix, (collection, look, issue, players) in SETS.items():
        for league, club, first, last, number, position, ovr, photo in players:
            card = {
                "id": f"{collection}:{league}_{club.replace(' ', '_')}_{last}{suffix}",
                "collection": collection,
                "league": league,
                "club": club,
                "club_ru": club_ru[club],
                "first_name": first,
                "last_name": last,
                "number": number,
                "position": position,
                "base_ovr": ovr,
                "stats": {k: ovr + d for k, d in zip(KEYS, SHAPE[position], strict=True)},
                "has_photo": photo is not None,
                "photo_key": photo,
                "accent": "#0b0b0c",
                "images": {"archive": "season_cards", "files": []},
            }
            out.append((card, look, issue))
    return out


def main() -> None:
    path = ROOT / "data/catalog.json"
    catalog = json.loads(path.read_text("utf-8"))
    new = entries(catalog)
    ours = {card["id"] for card, _, _ in new}
    catalog["cards"] = [c for c in catalog["cards"] if c["id"] not in ours] + [c for c, _, _ in new]
    path.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", "utf-8")
    print(f"catalog: {len(new)} Team of the Week / Month cards")
    if "--catalog-only" in sys.argv:
        return
    jobs = [
        {
            "id": card["id"],
            "collection": look,
            "firstName": card["first_name"],
            "lastName": card["last_name"],
            "league": card["league"],
            "position": card["position"],
            "number": card["number"] or "",
            "club": card["club"],
            "ovr": card["base_ovr"],
            "stats": [card["stats"][k] for k in KEYS],
            "role": issue,  # the header pill (editionLabel)
            "accent": card["accent"],
            "photo": str(ROOT / "data/special_photos" / f"{card['photo_key']}.png")
            if card["photo_key"]
            else None,
        }
        for card, look, issue in new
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
