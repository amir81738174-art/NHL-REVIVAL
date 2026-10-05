"""Prepare a clean Railway upload including Git-ignored card assets, never secrets."""

import argparse
import json
import shutil
from pathlib import Path

from hockey_bot.bot.rendering import asset_name
from hockey_bot.paths import project_root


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
    for name in [
        "src/hockey_bot",
        "migrations",
        "data/render_cards",
        "data/season_cards",
        "data/halloween",
    ]:
        shutil.copytree(
            root / name,
            args.destination / name,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        )
    for name in ("catalog.json", "clubs.json", "club_emoji.json", "ui_emoji.json"):
        shutil.copyfile(root / "data" / name, args.destination / "data" / name)
    print(f"Release ready: {args.destination}; {len(expected)} card assets")


if __name__ == "__main__":
    main()
