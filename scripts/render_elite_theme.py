"""Art of the «Элита FACEOFF» interface theme (the shared goal «30 в элите»): the pink of the
avatar, hearts and sparkles of the Card Studio template «Pink Elite». Writes three PNGs used by
bot/rendering.dress():

    python scripts/render_elite_theme.py

el_web.png — a pink glow and avatar rings from the top-right corner, el_bats.png — hearts and
sparkles beside them, el_ground.png — the pink strip under every screen with a row of hearts.
Drawn 4x and scaled down (antialiasing).
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

OUT = Path(__file__).resolve().parents[1] / "src/hockey_bot/bot/assets/elite_theme"
PINK = (255, 79, 163)
PALE = (255, 209, 232)
FIELD = (194, 24, 107)
DEEP = (42, 6, 24)
K = 4  # supersampling


def heart(draw: ImageDraw.ImageDraw, cx: float, cy: float, s: float, fill) -> None:
    """A heart of two circles and a triangle, s wide."""
    r = s * 0.27
    draw.ellipse((cx - 2 * r, cy - r * 1.6, cx, cy + r * 0.4), fill=fill)
    draw.ellipse((cx, cy - r * 1.6, cx + 2 * r, cy + r * 0.4), fill=fill)
    draw.polygon(
        [(cx - 1.93 * r, cy - r * 0.25), (cx + 1.93 * r, cy - r * 0.25), (cx, cy + 2 * r)],
        fill=fill,
    )


def spark(draw: ImageDraw.ImageDraw, cx: float, cy: float, r: float, fill) -> None:
    t = r * 0.22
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
    ImageDraw.Draw(glow).ellipse((150 * K, -150 * K, 450 * K, 150 * K), fill=(*PINK, 110))
    image.alpha_composite(glow.filter(ImageFilter.GaussianBlur(40 * K)))
    draw = ImageDraw.Draw(image)
    cx, cy = 300 * K, 0
    for i, (r, alpha) in enumerate(((110, 170), (180, 110), (250, 60))):
        rr = r * K
        draw.ellipse(
            (cx - rr, cy - rr, cx + rr, cy + rr), outline=(*PINK, alpha), width=(5 - i) * K
        )
    save(image, "el_web.png")


def bats() -> None:
    image = Image.new("RGBA", (420 * K, 200 * K), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    heart(draw, 330 * K, 72 * K, 64 * K, (*PINK, 230))
    heart(draw, 250 * K, 128 * K, 34 * K, (*PINK, 150))
    for x, y, r, a in (
        (270 * K, 40 * K, 12 * K, 220),
        (205 * K, 80 * K, 8 * K, 160),
        (380 * K, 150 * K, 9 * K, 150),
    ):
        spark(draw, x, y, r, (*PALE, a))
    save(image, "el_bats.png")


def ground() -> None:
    w, h = 1080 * K, 190 * K
    image = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    top = 40 * K
    for y in range(top, h):  # the pink fades in under the screen
        a = min(255, round(255 * (y - top) / (60 * K)))
        f = (y - top) / (h - top)
        color = tuple(round(FIELD[i] * (1 - f) + DEEP[i] * f) for i in range(3))
        draw.line((0, y, w, y), fill=(*color, a))
    draw.rectangle((0, top + 58 * K, w, top + 61 * K), fill=(*PALE, 255))
    for i in range(6):  # a quiet row of hearts on the right
        heart(draw, (720 + i * 56) * K, (top + 106) * K, 30 * K, (*PALE, 70 + i * 30))
    save(image, "el_ground.png")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    web()
    bats()
    ground()
