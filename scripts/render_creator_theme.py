"""Art of the «Креатор» interface theme (only for official creators): minimal green, the creator
mark of the Creators collection. Writes three PNGs used by bot/rendering.dress():

    python scripts/render_creator_theme.py

cr_web.png — rings from the top-right corner, cr_bats.png — the mark beside them,
cr_ground.png — the green strip under every screen. Drawn 4x and scaled down (antialiasing).
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parents[1] / "src/hockey_bot/bot/assets/creator_theme"
GREEN = (74, 222, 128)
FIELD = (15, 61, 40)
DEEP = (6, 25, 15)
K = 4  # supersampling


def mark(draw: ImageDraw.ImageDraw, cx: float, cy: float, r: float, alpha: int) -> None:
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(*GREEN, alpha), width=round(r * 0.16))
    t = r * 0.52
    draw.polygon(
        [(cx - t * 0.62, cy - t), (cx + t * 1.02, cy), (cx - t * 0.62, cy + t)],
        fill=(*GREEN, alpha),
    )


def save(image: Image.Image, name: str) -> None:
    size = (image.width // K, image.height // K)
    image.resize(size, Image.LANCZOS).save(OUT / name)


def web() -> None:
    image = Image.new("RGBA", (300 * K, 300 * K), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    cx, cy = 300 * K, 0
    for i, (r, alpha) in enumerate(((120, 120), (190, 80), (260, 50))):
        rr = r * K
        draw.ellipse(
            (cx - rr, cy - rr, cx + rr, cy + rr), outline=(*GREEN, alpha), width=(4 - i) * K
        )
    save(image, "cr_web.png")


def bats() -> None:
    image = Image.new("RGBA", (420 * K, 200 * K), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    mark(draw, 330 * K, 70 * K, 34 * K, 200)
    for x, y, r, a in (
        (250 * K, 40 * K, 6 * K, 140),
        (215 * K, 92 * K, 4 * K, 100),
        (280 * K, 130 * K, 3 * K, 80),
    ):
        draw.ellipse((x - r, y - r, x + r, y + r), fill=(*GREEN, a))
    save(image, "cr_bats.png")


def ground() -> None:
    w, h = 1080 * K, 190 * K
    image = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    top = 40 * K
    for y in range(top, h):  # the field fades in under the screen
        a = min(255, round(255 * (y - top) / (60 * K)))
        f = (y - top) / (h - top)
        color = tuple(round(FIELD[i] * (1 - f) + DEEP[i] * f) for i in range(3))
        draw.line((0, y, w, y), fill=(*color, a))
    draw.rectangle((0, top + 58 * K, w, top + 61 * K), fill=(*GREEN, 255))
    for i in range(6):  # a quiet row of marks on the right
        mark(draw, (720 + i * 56) * K, (top + 108) * K, 14 * K, 70 + i * 25)
    save(image, "cr_ground.png")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    web()
    bats()
    ground()
