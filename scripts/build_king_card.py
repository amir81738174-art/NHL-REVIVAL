"""Render «Король Хэллоуина» (economy.TRICK_KING), the one prize card of «Trick or Treating».

    python scripts/build_king_card.py [king1|king2|king3]

Draws the six levels with Card Studio (template King of Halloween, look LOOK by default) through
scripts/render_staff_cards.cjs and imports them into data/season_cards/. The player is the
catalog entry; the photo is data/special_photos/<photo_key>.png.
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

from hockey_bot.game import economy  # noqa: E402

LOOK = "king2"  # Haunted Throne, purple


def main() -> None:
    look = sys.argv[1] if len(sys.argv) > 1 else LOOK
    card = next(
        c
        for c in json.loads((ROOT / "data/catalog.json").read_text("utf-8"))["cards"]
        if c["id"] == economy.TRICK_KING
    )
    job = {
        "id": card["id"],
        "collection": look,
        "firstName": card["first_name"],
        "lastName": card["last_name"],
        "league": card["league"],
        "position": card["position"],
        "number": card.get("number") or 0,
        "club": card["club"].replace("_", " "),
        "ovr": card["base_ovr"],
        "stats": [card["stats"][k] for k in ("SKT", "SHT", "PAS", "HND", "DEF", "PHY")],
        "role": "",
        "accent": "#ff8c1a",
        "photo": str(ROOT / "data/special_photos" / f"{card['photo_key']}.png"),
    }
    with tempfile.TemporaryDirectory() as tmp:
        jobs = Path(tmp) / "jobs.json"
        jobs.write_text(json.dumps([job]), "utf-8")
        out = Path(tmp) / "png"
        subprocess.run(
            ["node", str(ROOT / "scripts/render_staff_cards.cjs"), str(jobs), str(out)], check=True
        )
        import_png(out)


if __name__ == "__main__":
    main()
