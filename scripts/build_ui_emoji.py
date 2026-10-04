"""Monochrome UI icons as a custom emoji set (recoloured by Telegram to the text colour).

python scripts/build_ui_emoji.py --dry-run          # PNGs into brand/ui_emoji
BOT_TOKEN=... OWNER_ID=... python scripts/build_ui_emoji.py   # create set, data/ui_emoji.json
"""

from __future__ import annotations

import io
import json
import math
import os
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).parent))
from build_club_emoji import api  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
S = 400  # drawn at 4x, saved at 100x100
W = 34  # stroke
WHITE = (255, 255, 255, 255)


def canvas():
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    return img, ImageDraw.Draw(img)


def puck():
    img, d = canvas()
    d.ellipse((60, 150, 340, 250), fill=WHITE)
    d.rectangle((60, 200, 340, 260), fill=WHITE)
    d.ellipse((60, 210, 340, 310), fill=WHITE)
    d.ellipse((90, 160, 310, 230), fill=(0, 0, 0, 0))
    return img


def sticks():
    img, d = canvas()
    for flip in (False, True):
        layer, ld = canvas()
        ld.line((110, 50, 250, 300), fill=WHITE, width=W)
        ld.line((250, 300, 330, 300), fill=WHITE, width=W)
        ld.ellipse((235, 283, 268, 316), fill=WHITE)
        if flip:
            layer = layer.transpose(Image.FLIP_LEFT_RIGHT)
        img.alpha_composite(layer)
    return img


def jersey():
    img, d = canvas()
    d.polygon(
        [
            (130, 60),
            (270, 60),
            (360, 120),
            (320, 190),
            (290, 170),
            (290, 340),
            (110, 340),
            (110, 170),
            (80, 190),
            (40, 120),
        ],
        fill=WHITE,
    )
    d.ellipse((165, 30, 235, 95), fill=(0, 0, 0, 0))
    d.rectangle((150, 220, 250, 238), fill=(0, 0, 0, 0))
    return img


def cards():
    img, d = canvas()
    d.rounded_rectangle((70, 90, 250, 340), 26, outline=WHITE, width=W)
    d.rounded_rectangle((150, 60, 330, 310), 26, fill=WHITE)
    return img


def pack():
    img, d = canvas()
    pts = [(70, 110)]
    for i in range(9):
        pts.append((70 + (i + 0.5) * 260 / 9, 80 if i % 2 == 0 else 110))
    pts += [(330, 110), (330, 340), (70, 340)]
    d.polygon(pts, fill=WHITE)
    d.rectangle((70, 175, 330, 200), fill=(0, 0, 0, 0))
    return img


def check_list():
    img, d = canvas()
    d.rounded_rectangle((60, 60, 340, 340), 40, outline=WHITE, width=W)
    d.line((120, 205, 180, 265, 290, 140), fill=WHITE, width=W + 6, joint="curve")
    return img


def ticket():
    img, d = canvas()
    d.rounded_rectangle((40, 110, 360, 290), 30, fill=WHITE)
    for x in (40, 360):
        d.ellipse((x - 40, 160, x + 40, 240), fill=(0, 0, 0, 0))
    for y in range(125, 280, 34):
        d.rectangle((245, y, 260, y + 18), fill=(0, 0, 0, 0))
    return img


def plus_badge():
    img, d = canvas()
    d.rounded_rectangle((50, 50, 350, 350), 80, fill=WHITE)
    d.rectangle((185, 115, 215, 285), fill=(0, 0, 0, 0))
    d.rectangle((115, 185, 285, 215), fill=(0, 0, 0, 0))
    return img


def flag():
    img, d = canvas()
    d.line((100, 50, 100, 360), fill=WHITE, width=W)
    d.polygon([(110, 60), (330, 60), (280, 135), (330, 210), (110, 210)], fill=WHITE)
    return img


def person():
    img, d = canvas()
    d.ellipse((140, 50, 260, 170), fill=WHITE)
    d.pieslice((70, 200, 330, 460), 180, 360, fill=WHITE)
    return img


def cup():
    img, d = canvas()
    d.pieslice((100, -40, 300, 240), 0, 180, fill=WHITE)
    d.rectangle((100, 50, 300, 100), fill=WHITE)
    d.arc((40, 60, 140, 170), 90, 270, fill=WHITE, width=24)
    d.arc((260, 60, 360, 170), 270, 90, fill=WHITE, width=24)
    d.rectangle((185, 230, 215, 300), fill=WHITE)
    d.rounded_rectangle((120, 300, 280, 345), 12, fill=WHITE)
    return img


def clock():
    img, d = canvas()
    d.ellipse((50, 50, 350, 350), outline=WHITE, width=W)
    d.line((200, 200, 200, 110), fill=WHITE, width=W)
    d.line((200, 200, 265, 240), fill=WHITE, width=W)
    return img


def question():
    img, d = canvas()
    d.ellipse((50, 50, 350, 350), outline=WHITE, width=W)
    d.arc((140, 100, 260, 220), 180, 80, fill=WHITE, width=W)
    d.line((215, 210, 200, 240, 200, 255), fill=WHITE, width=W)
    d.ellipse((182, 275, 218, 311), fill=WHITE)
    return img


def coin():
    img, d = canvas()
    d.ellipse((50, 50, 350, 350), fill=WHITE)
    d.ellipse((105, 105, 295, 295), outline=(0, 0, 0, 0), width=22)
    return img


def bolt():
    img, d = canvas()
    d.polygon([(230, 30), (90, 220), (190, 220), (160, 370), (310, 160), (210, 160)], fill=WHITE)
    return img


def star():
    img, d = canvas()
    pts = []
    for i in range(10):
        r = 165 if i % 2 == 0 else 70
        a = -math.pi / 2 + i * math.pi / 5
        pts.append((200 + r * math.cos(a), 210 + r * math.sin(a)))
    d.polygon(pts, fill=WHITE)
    return img


ICONS = {
    "play": (puck, "🏒"),
    "challenge": (sticks, "⚔"),
    "lineup": (jersey, "👕"),
    "cards": (cards, "🃏"),
    "packs": (pack, "🎁"),
    "predict": (check_list, "✅"),
    "pass": (ticket, "🎫"),
    "plus": (plus_badge, "➕"),
    "event": (flag, "🚩"),
    "profile": (person, "👤"),
    "top": (cup, "🏆"),
    "history": (clock, "🕒"),
    "help": (question, "❓"),
    "coin": (coin, "🪙"),
    "xp": (bolt, "⚡"),
    "trophy": (star, "⭐"),
}


def png(img: Image.Image) -> bytes:
    out = io.BytesIO()
    img.resize((100, 100), Image.LANCZOS).save(out, "PNG")
    return out.getvalue()


def main() -> None:
    images = {name: png(draw()) for name, (draw, _) in ICONS.items()}
    preview = ROOT / "brand" / "ui_emoji"
    preview.mkdir(parents=True, exist_ok=True)
    for name, data in images.items():
        (preview / f"{name}.png").write_bytes(data)
    print(f"{len(images)} icons in {preview}")
    if "--dry-run" in sys.argv:
        return
    token, owner = os.environ["BOT_TOKEN"], int(os.environ["OWNER_ID"])
    bot = api(token, "getMe", {})["username"]
    name = f"nhlrevival_ui_by_{bot}"
    keys = list(images)
    stickers = [
        {"sticker": f"attach://s{i}", "format": "static", "emoji_list": [ICONS[k][1]]}
        for i, k in enumerate(keys)
    ]
    api(
        token,
        "createNewStickerSet",
        {
            "user_id": owner,
            "name": name,
            "title": "NHL REVIVAL · интерфейс",
            "sticker_type": "custom_emoji",
            "needs_repainting": "true",
            "stickers": json.dumps(stickers),
        },
        {f"s{i}": images[k] for i, k in enumerate(keys)},
    )
    result = api(token, "getStickerSet", {"name": name})
    ids = [s["custom_emoji_id"] for s in result["stickers"]]
    mapping = dict(zip(keys, ids, strict=True))
    (ROOT / "data/ui_emoji.json").write_text(json.dumps(mapping, indent=1), encoding="utf-8")
    print(f"set https://t.me/addemoji/{name} · {len(ids)} emoji")


if __name__ == "__main__":
    main()
