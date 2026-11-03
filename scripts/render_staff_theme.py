"""Art of the «Команда FACEOFF» interface theme (only for the FACEOFF team): the night indigo and
gold of the Card Studio template «Staff · Seraph» — sacred geometry, a halo and stars. Writes three
PNGs used by bot/rendering.dress():

    python scripts/render_staff_theme.py

st_web.png — circles, a six-pointed star and the flower of life from the top-right corner,
st_bats.png — a gold halo and four-point stars beside them, st_ground.png — the indigo strip under
every screen with a gold line and a row of stars. Drawn 4x and scaled down (antialiasing).
"""

from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

OUT = Path(__file__).resolve().parents[1] / "src/hockey_bot/bot/assets/staff_theme"
GOLD = (245, 197, 66)
PALE = (255, 243, 196)
INDIGO = (42, 31, 102)
DEEP = (11, 8, 38)
K = 4  # supersampling


def star4(draw: ImageDraw.ImageDraw, cx: float, cy: float, r: float, fill) -> None:
    t = r * 0.25
    draw.polygon(
        [
            (cx, cy - r),
            (cx + t, cy - t),
            (cx + r, cy),
            (cx + t, cy + t),
            (cx, cy + r),
            (cx - t, cy + t),
            (cx - r, cy),
            (cx - t, cy - t),
        ],
        fill=fill,
    )


def save(image: Image.Image, name: str) -> None:
    size = (image.width // K, image.height // K)
    image.resize(size, Image.LANCZOS).save(OUT / name)


def web() -> None:
    image = Image.new("RGBA", (300 * K, 300 * K), (0, 0, 0, 0))
    glow = Image.new("RGBA", image.size, (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse((140 * K, -160 * K, 460 * K, 160 * K), fill=(*GOLD, 70))
    image.alpha_composite(glow.filter(ImageFilter.GaussianBlur(36 * K)))
    draw = ImageDraw.Draw(image)
    cx, cy = 300 * K, 0
    for r, a, w in ((250, 90, 3), (200, 150, 4), (120, 120, 3)):
        rr = r * K
        draw.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), outline=(*GOLD, a), width=w * K)
    for off in (0, math.pi / 3):  # the six-pointed star
        pts = [
            (
                cx + math.cos(off - math.pi / 2 + k * 2 * math.pi / 3) * 200 * K,
                cy + math.sin(off - math.pi / 2 + k * 2 * math.pi / 3) * 200 * K,
            )
            for k in range(3)
        ]
        draw.polygon(pts, outline=(*GOLD, 140), width=3 * K)
    for k in range(6):  # the flower of life
        a = k * math.pi / 3
        x, y, rr = cx + math.cos(a) * 120 * K, cy + math.sin(a) * 120 * K, 120 * K
        draw.ellipse((x - rr, y - rr, x + rr, y + rr), outline=(*GOLD, 55), width=2 * K)
    save(image, "st_web.png")


def bats() -> None:
    image = Image.new("RGBA", (420 * K, 200 * K), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    cx, cy = 320 * K, 70 * K  # the halo
    draw.ellipse(
        (cx - 46 * K, cy - 16 * K, cx + 46 * K, cy + 16 * K), outline=(*GOLD, 230), width=6 * K
    )
    draw.ellipse(
        (cx - 36 * K, cy - 10 * K, cx + 36 * K, cy + 10 * K), outline=(*PALE, 140), width=2 * K
    )
    for x, y, r, a in (
        (250, 44, 14, 230),
        (210, 110, 9, 170),
        (380, 140, 10, 170),
        (290, 150, 6, 140),
    ):
        star4(draw, x * K, y * K, r * K, (*PALE, a))
    save(image, "st_bats.png")


def ground() -> None:
    w, h = 1080 * K, 190 * K
    image = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    top = 40 * K
    for y in range(top, h):  # the night fades in under the screen
        a = min(255, round(255 * (y - top) / (60 * K)))
        f = (y - top) / (h - top)
        color = tuple(round(INDIGO[i] * (1 - f) + DEEP[i] * f) for i in range(3))
        draw.line((0, y, w, y), fill=(*color, a))
    draw.rectangle((0, top + 58 * K, w, top + 61 * K), fill=(*GOLD, 255))
    for i in range(7):  # a quiet row of stars on the right
        star4(draw, (700 + i * 52) * K, (top + 106) * K, 12 * K, (*PALE, 70 + i * 25))
    save(image, "st_ground.png")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    web()
    bats()
    ground()
