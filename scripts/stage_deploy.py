"""Prepare a clean Railway upload including Git-ignored card assets, never secrets."""

import argparse
import json
import shutil
from pathlib import Path

from hockey_bot.bot.rendering import asset_name
from hockey_bot.paths import project_root

# not read by the bot: work in progress and the source photos of the card builders
SKIP_DATA = {"season_cards_new", "special_photos"}
# Railway refuses an upload above 200 MiB (413 from its edge); the gzip of the release must fit


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("destination", type=Path, help="New directory for this release")
    args = parser.parse_args()
    root = project_root()
    cards = json.loads((root / "data/catalog.json").read_text(encoding="utf-8"))["cards"]
    expected = [asset_name(card["id"], level) for card in cards for level in range(6)]
    missing = [
        name
        for name in expected
        if not (root / "data/render_cards" / name).is_file()
        and not (root / "data/season_cards" / name).is_file()
    ]
    if missing:
        raise SystemExit(f"Missing {len(missing)} card assets. Run prepare_render_assets.py first.")
    args.destination.mkdir(parents=True, exist_ok=False)
    for name in ["pyproject.toml", "README.md", "Dockerfile", "railway.json", "alembic.ini"]:
        shutil.copyfile(root / name, args.destination / name)
    for name in ["src/hockey_bot", "migrations"]:
        shutil.copytree(
            root / name,
            args.destination / name,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        )
    # every data folder and file the bot reads (achievements.json, announce, partner, ...);
    # a missing one broke match results in production, so nothing is listed by hand any more
    (args.destination / "data").mkdir(exist_ok=True)
    for item in sorted((root / "data").iterdir()):
        if item.name in SKIP_DATA or item.name.startswith("."):
            continue
        if item.is_dir():
            shutil.copytree(item, args.destination / "data" / item.name)
        else:
            shutil.copyfile(item, args.destination / "data" / item.name)
    print(f"Release ready: {args.destination}; {len(expected)} card assets")


if __name__ == "__main__":
    main()
