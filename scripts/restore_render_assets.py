"""Restore the pinned private GitHub release assets after verifying their checksum."""

import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

from hockey_bot.bot.rendering import asset_name
from hockey_bot.paths import project_root


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    root = project_root()
    manifest = json.loads((root / "data/render_assets_release.json").read_text())
    with args.archive.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != manifest["sha256"]:
        raise SystemExit("Card archive checksum mismatch")
    cards = json.loads((root / "data/catalog.json").read_text(encoding="utf-8"))["cards"]
    # Season collections keep their images in the repository (data/season_cards).
    cards = [c for c in cards if c.get("images", {}).get("archive") != "season_cards"]
    expected = {asset_name(card["id"], level) for card in cards for level in range(6)}
    destination = root / "data/render_cards"
    with ZipFile(args.archive) as archive:
        if set(archive.namelist()) != expected or len(archive.namelist()) != len(expected):
            raise SystemExit("Card archive does not match the catalog")
        destination.mkdir(parents=True, exist_ok=True)
        for name in sorted(expected):
            (destination / name).write_bytes(archive.read(name))
    print(f"Restored {len(expected)} card assets")


if __name__ == "__main__":
    main()
