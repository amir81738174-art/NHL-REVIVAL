"""Build the normalized card catalog from the original Hockey Card Studio exports.

The source files are read-only inputs. Usage::

    python -m hockey_bot.catalog.build --main 02_main__cards.json \
        --khl 04_khl_updated__cards.json --events 03_events__cards.json \
        --out data/catalog.json

Rules (see assets/README.md of session S-0029):
* NHL cards come from the main Default archive (02).
* KHL cards come ONLY from the updated KHL archive (04); KHL entries of 02 are ignored.
* First Line ("launch"), TOTW and Prediction Pass come from the events archive (03).
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

STAT_KEYS = ("SKT", "SHT", "PAS", "HND", "DEF", "PHY")
EVENT_COLLECTIONS = {"launch": "first_line", "totw": "totw", "predictions": "prediction_pass"}
ARCHIVES = {
    "main": "02_cards_default_NHL_KHL_MAIN_324p_1944c.zip",
    "khl": "04_cards_default_KHL_UPDATED_132p_792c.zip",
    "events": "03_cards_events_FirstLine_TOTW_PredictionPass_30p_180c.zip",
}


def _slug(value: str) -> str:
    return re.sub(r"[^A-Z0-9]+", "_", value.upper()).strip("_")


def _default_entry(raw: dict[str, Any], archive: str) -> dict[str, Any]:
    player = raw["player"]
    base = raw["levels"][0]
    return {
        "id": f"default:{raw['id']}",
        "collection": "default",
        "league": player["league"],
        "club": player["club"],
        "club_ru": player.get("clubRu") or player["club"].title(),
        "first_name": player["firstName"],
        "last_name": player["lastName"],
        "number": player.get("number"),
        "position": player["position"],
        "base_ovr": int(base["ovr"]),
        "stats": {key: int(base["stats"][key]) for key in STAT_KEYS},
        "has_photo": bool(raw.get("hasPhoto", True)),
        "accent": raw.get("accent"),
        "images": {"archive": archive, "files": [level["file"] for level in raw["levels"]]},
    }


def _event_entry(raw: dict[str, Any], club_ru: dict[str, str]) -> dict[str, Any]:
    player = raw["player"]
    collection = EVENT_COLLECTIONS[raw["collection"]]
    club = player["club"]
    return {
        "id": f"{collection}:{player['league']}_{_slug(club)}_{_slug(player['lastName'])}",
        "collection": collection,
        "league": player["league"],
        "club": club,
        "club_ru": club_ru.get(club, club.title()),
        "first_name": player["firstName"],
        "last_name": player["lastName"],
        "number": player.get("number"),
        "position": player["position"],
        "base_ovr": int(player["ovr"]),
        "stats": dict(zip(STAT_KEYS, (int(v) for v in raw["baseStats"]), strict=True)),
        "has_photo": raw.get("photo", {}).get("status") != "placeholder",
        "accent": None,
        "images": {
            "archive": ARCHIVES["events"],
            "files": [level["file"] for level in raw["levels"]],
        },
    }


def build_catalog(main: dict, khl: dict, events: dict) -> dict[str, Any]:
    cards: list[dict[str, Any]] = []
    for raw in main["players"]:
        if raw["player"]["league"] == "NHL":
            cards.append(_default_entry(raw, ARCHIVES["main"]))
    for raw in khl["players"]:
        if raw["player"]["league"] != "KHL":
            raise ValueError(f"Unexpected league in KHL archive: {raw['id']}")
        cards.append(_default_entry(raw, ARCHIVES["khl"]))
    club_ru = {c["club"]: c["club_ru"] for c in cards}
    for raw in events["players"]:
        cards.append(_event_entry(raw, club_ru))
    ids = [c["id"] for c in cards]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate card ids in catalog")
    return {
        "schema": 1,
        "progression": {"max_level": 5, "ovr_per_level": 1, "stat_per_level": 1, "stat_cap": 99},
        "stat_labels": {
            "SKT": "Скорость",
            "SHT": "Бросок",
            "PAS": "Пас",
            "HND": "Дриблинг",
            "DEF": "Защита",
            "PHY": "Силовая",
        },
        "cards": cards,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--main", required=True, type=Path)
    parser.add_argument("--khl", required=True, type=Path)
    parser.add_argument("--events", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    catalog = build_catalog(
        json.loads(args.main.read_text("utf-8")),
        json.loads(args.khl.read_text("utf-8")),
        json.loads(args.events.read_text("utf-8")),
    )
    args.out.write_text(json.dumps(catalog, ensure_ascii=False, indent=1) + "\n", "utf-8")
    print(f"Wrote {len(catalog['cards'])} cards to {args.out}")


if __name__ == "__main__":
    main()
