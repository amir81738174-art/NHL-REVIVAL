"""Promo cards of bloggers (collection «promo»): add them to data/catalog.json and draw them.

    python scripts/build_promo_cards.py [--catalog-only]

Every card is the player's usual card raised to the promo OVR, in the Card Studio template
«Promo · Sunset» (promo1) with the blogger's handle on the coupon. It is given once per account
by the blogger's code (economy.PROMO_CODES). Photos: data/special_photos/<KEY>.png. Alexander
Zharovsky (@zharrikk) was drawn before this script and is left as it is.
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
# usual card, promo OVR, photo key, the handle on the coupon
CARDS = (("default:KHL_SKA_87_GOLDOBIN", 74, "GOLDOBIN", "@memeroster"),)


def entries(catalog: dict) -> list[tuple[dict, str]]:
    by_id = {c["id"]: c for c in catalog["cards"]}
    out = []
    for source_id, ovr, key, handle in CARDS:
        src = by_id[source_id]
        diff = ovr - src["base_ovr"]
        club = src["club"].replace(" ", "_")
        card = {
            "id": f"promo:{src['league']}_{club}_{src['number']}_{src['last_name']}",
            "collection": "promo",
            "league": src["league"],
            "club": src["club"],
            "club_ru": src["club_ru"],
            "first_name": src["first_name"],
            "last_name": src["last_name"],
            "number": src["number"],
            "position": src["position"],
            "base_ovr": ovr,
            "stats": {k: min(99, src["stats"][k] + diff) for k in KEYS},
            "has_photo": True,
            "photo_key": key,
            "accent": src.get("accent") or "#0b0b0c",
            "images": {"archive": "season_cards", "files": []},
        }
        out.append((card, handle))
    return out


def main() -> None:
    path = ROOT / "data/catalog.json"
    catalog = json.loads(path.read_text("utf-8"))
    new = entries(catalog)
    ours = {c["id"] for c, _ in new}
    catalog["cards"] = [c for c in catalog["cards"] if c["id"] not in ours] + [c for c, _ in new]
    path.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", "utf-8")
    print(f"catalog: {len(new)} promo cards")
    if "--catalog-only" in sys.argv:
        return
    jobs = []
    for card, handle in new:
        photo = ROOT / "data/special_photos" / f"{card['photo_key']}.png"
        jobs.append(
            {
                "id": card["id"],
                "collection": "promo1",
                "firstName": card["first_name"],
                "lastName": card["last_name"],
                "league": card["league"],
                "position": card["position"],
                "number": card["number"],
                "club": card["club"],
                "ovr": card["base_ovr"],
                "stats": [card["stats"][k] for k in KEYS],
                "role": handle,  # the «Блогер» field: the handle on the coupon
                "accent": card["accent"],
                "photo": str(photo) if photo.is_file() else None,
            }
        )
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
