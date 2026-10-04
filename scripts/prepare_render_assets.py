"""Build compact card assets from the user's existing exports (never generate photos)."""

from __future__ import annotations

import argparse
import json
from contextlib import ExitStack
from pathlib import Path
from zipfile import ZipFile

from PIL import Image

from hockey_bot.bot.rendering import asset_name
from hockey_bot.paths import project_root


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("archives", type=Path)
    args = parser.parse_args()
    root = project_root()
    destination = root / "data" / "render_cards"
    destination.mkdir(parents=True, exist_ok=True)
    catalog = json.loads((root / "data/catalog.json").read_text(encoding="utf-8"))
    count = 0
    with ExitStack() as stack:
        archives = {}
        for card in catalog["cards"]:
            info = card["images"]
            archive = info["archive"]
            if archive == "season_cards":  # rendered by scripts/build_season_cards.py
                continue
            if archive not in archives:
                archives[archive] = stack.enter_context(ZipFile(args.archives / archive))
            for level, filename in enumerate(info["files"]):
                with archives[archive].open(filename) as stream, Image.open(stream) as source:
                    image = source.convert("RGB")
                    image.thumbnail((520, 728), Image.Resampling.LANCZOS)
                    image.save(
                        destination / asset_name(card["id"], level), quality=88, optimize=True
                    )
                    image.close()
                count += 1
    print(f"Prepared {count} card images")


if __name__ == "__main__":
    main()
