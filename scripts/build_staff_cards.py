"""Rate and render the FACEOFF team cards (collection «staff», Card Studio «Staff · Seraph»).

    python scripts/build_staff_cards.py

For every card of economy.STAFF_CARDS (its player is an entry of data/catalog.json, added by hand
with the photo in data/special_photos/<photo_key>.png) the OVR becomes the best base OVR of every
other collection minus the role's «below», the stats follow the role's shape (game/staff.py).
Then scripts/render_staff_cards.cjs draws the six levels with the Card Studio page in Chromium
(Playwright) and they are imported into data/season_cards/ like the season collections.
Run it again whenever a stronger card joins the catalog: tests/test_staff.py checks it.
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

from hockey_bot.game import economy, staff  # noqa: E402

CATALOG = ROOT / "data/catalog.json"
PHOTOS = ROOT / "data/special_photos"


def main() -> None:
    catalog = json.loads(CATALOG.read_text("utf-8"))
    cards = {c["id"]: c for c in catalog["cards"]}
    top = staff.top_ovr(catalog["cards"])
    jobs = []
    for template_id, (role, _tg) in economy.STAFF_CARDS.items():
        card = cards.get(template_id)
        if card is None:
            raise SystemExit(f"{template_id}: add the player to data/catalog.json first")
        ovr = staff.rating(role, top)
        card["base_ovr"] = ovr
        card["stats"] = staff.stats(role, ovr)
        card["rendered_ovr"] = ovr
        photo = PHOTOS / f"{card['photo_key']}.png"
        jobs.append(
            {
                "id": template_id,
                "firstName": card["first_name"],
                "lastName": card["last_name"],
                "league": card["league"],
                "position": card["position"],
                "number": card.get("number") or 0,
                "club": card["club"].replace("_", " "),
                "ovr": ovr,
                "stats": [card["stats"][k] for k in ("SKT", "SHT", "PAS", "HND", "DEF", "PHY")],
                "role": economy.STAFF_ROLES[role]["title"],
                "accent": card.get("accent") or "#f5c542",
                "photo": str(photo) if photo.is_file() else None,
            }
        )
        print(f"{template_id}: {role} {ovr} (top {top})")
    with tempfile.TemporaryDirectory() as tmp:
        job = Path(tmp) / "jobs.json"
        job.write_text(json.dumps(jobs), "utf-8")
        out = Path(tmp) / "png"
        subprocess.run(
            ["node", str(ROOT / "scripts/render_staff_cards.cjs"), str(job), str(out)], check=True
        )
        import_png(out)
    CATALOG.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
