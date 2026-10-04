"""Create the custom emoji set with club logos and write data/club_emoji.json.

    BOT_TOKEN=... OWNER_ID=<telegram id> python scripts/build_club_emoji.py [--dry-run]

Logos: NHL from assets.nhle.com (SVG), KHL from Flashscore team pages (100x100 PNG). The set
belongs to OWNER_ID; bots may show these emoji only if the bot owner has Telegram Premium.
Logos are trademarks of the clubs and leagues; the set is public in Telegram.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import cairosvg
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
SET_TITLE = "NHL REVIVAL · клубы"


def get(url: str) -> bytes:
    """curl is used on purpose: it follows the system proxy/TLS setup of the machine."""
    return subprocess.run(
        ["curl", "-sSLf", "-A", UA["User-Agent"], url], check=True, capture_output=True, timeout=60
    ).stdout


def square(img: Image.Image, size: int = 100, pad: int = 6) -> bytes:
    img = img.convert("RGBA")
    box = img.getchannel("A").getbbox()
    if box:  # SVG exports carry empty margins; crop to the visible logo
        img = img.crop(box)
    img.thumbnail((size - 2 * pad, size - 2 * pad), Image.LANCZOS)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    canvas.paste(img, ((size - img.width) // 2, (size - img.height) // 2), img)
    out = io.BytesIO()
    canvas.save(out, "PNG")
    return out.getvalue()


def logos(clubs: dict) -> dict[str, bytes]:
    result = {}
    for code in clubs["NHL"]:
        svg = get(f"https://assets.nhle.com/logos/nhl/svg/{code}_dark.svg")
        png = cairosvg.svg2png(bytestring=svg, output_width=400)
        result[f"NHL:{code}"] = square(Image.open(io.BytesIO(png)))
    for code, info in clubs["KHL"].items():
        page = get(
            f"https://www.flashscore.com/team/{info['flashscore_slug']}/{info['flashscore_id']}/"
        )
        found = re.search(
            rb"https://static\.flashscore\.com/res/image/data/[A-Za-z0-9_-]+\.png", page
        )
        if not found:
            raise SystemExit(f"logo not found for KHL {code}")
        result[f"KHL:{code}"] = square(Image.open(io.BytesIO(get(found.group(0).decode()))))
        time.sleep(1)
    return result


def api(token: str, method: str, fields: dict, files: dict[str, bytes] | None = None) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        cmd = ["curl", "-sS", f"https://api.telegram.org/bot{token}/{method}"]
        for k, v in fields.items():
            cmd += ["--form-string", f"{k}={v}"]
        for k, v in (files or {}).items():
            path = Path(tmp) / f"{k}.png"
            path.write_bytes(v)
            cmd += ["-F", f"{k}=@{path};type=image/png"]
        out = subprocess.run(cmd, check=True, capture_output=True, timeout=120).stdout
    data = json.loads(out)
    if not data.get("ok"):
        raise SystemExit(f"{method} failed: {data.get('description')}")
    return data["result"]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="only download logos to brand/")
    args = parser.parse_args()
    clubs = json.loads((ROOT / "data/clubs.json").read_text(encoding="utf-8"))
    images = logos(clubs)
    preview = ROOT / "brand" / "club_logos"
    preview.mkdir(parents=True, exist_ok=True)
    for key, data in images.items():
        (preview / f"{key.replace(':', '_')}.png").write_bytes(data)
    print(f"{len(images)} logos ready in {preview}")
    if args.dry_run:
        return
    token, owner = os.environ["BOT_TOKEN"], int(os.environ["OWNER_ID"])
    bot = api(token, "getMe", {})["username"]
    name = f"nhlrevival_clubs_by_{bot}"
    keys = list(images)
    stickers = [
        {"sticker": f"attach://s{i}", "format": "static", "emoji_list": ["🏒"]}
        for i in range(len(keys[:50]))
    ]
    api(
        token,
        "createNewStickerSet",
        {
            "user_id": owner,
            "name": name,
            "title": SET_TITLE,
            "sticker_type": "custom_emoji",
            "stickers": json.dumps(stickers),
        },
        {f"s{i}": images[k] for i, k in enumerate(keys[:50])},
    )
    for key in keys[50:]:
        sticker = {"sticker": "attach://s", "format": "static", "emoji_list": ["🏒"]}
        api(
            token,
            "addStickerToSet",
            {"user_id": owner, "name": name, "sticker": json.dumps(sticker)},
            {"s": images[key]},
        )
    result = api(token, "getStickerSet", {"name": name})
    ids = [s["custom_emoji_id"] for s in result["stickers"]]
    if len(ids) != len(keys):
        sys.exit(f"expected {len(keys)} emoji, got {len(ids)}")
    mapping = dict(zip(keys, ids, strict=True))
    (ROOT / "data/club_emoji.json").write_text(json.dumps(mapping, indent=1), encoding="utf-8")
    print(f"set https://t.me/addemoji/{name} · {len(ids)} emoji · data/club_emoji.json written")


if __name__ == "__main__":
    main()
