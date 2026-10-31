"""Art of the «Вальхалла» interface theme (FACEOFF Pass+ of season 2): runes, northern lights,
Odin's ravens. Writes three PNGs used by bot/rendering.dress():

    python scripts/render_valhalla_theme.py

va_web.png — a rune ring and the aurora from the top-right corner, va_bats.png — two ravens,
va_ground.png — the strip under every screen: mountains, aurora and a row of runes. Runes are
plain letters of the old alphabet drawn as strokes (the same set as card-studio/dist/valhalla.js).
Drawn 4x and scaled down (antialiasing).
"""

from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

OUT = Path(__file__).resolve().parents[1] / "src/hockey_bot/bot/assets/valhalla_theme"
ICE = (127, 212, 255)
AURORA = (92, 242, 176)
VIOLET = (180, 140, 255)
DEEP = (4, 18, 31)
K = 4  # supersampling
RUNES = (  # strokes in a 0..1 box: fehu, uruz, thurisaz, ansuz, raidho, kaunan, wunjo, naudiz,
    # isaz, berkanan, ehwaz, laguz, dagaz
    ((0.3, 0, 0.3, 1), (0.3, 0.15, 0.75, 0), (0.3, 0.42, 0.75, 0.27)),
    ((0.25, 1, 0.25, 0), (0.25, 0, 0.75, 0.3), (0.75, 0.3, 0.75, 1)),
    ((0.3, 0, 0.3, 1), (0.3, 0.25, 0.72, 0.5), (0.72, 0.5, 0.3, 0.75)),
    ((0.3, 0, 0.3, 1), (0.3, 0.12, 0.72, 0.32), (0.3, 0.4, 0.72, 0.6)),
    ((0.3, 0, 0.3, 1), (0.3, 0, 0.72, 0.25), (0.72, 0.25, 0.3, 0.5), (0.3, 0.5, 0.75, 1)),
    ((0.7, 0, 0.3, 0.5), (0.3, 0.5, 0.7, 1)),
    ((0.3, 0, 0.3, 1), (0.3, 0, 0.72, 0.22), (0.72, 0.22, 0.3, 0.44)),
    ((0.5, 0, 0.5, 1), (0.3, 0.35, 0.7, 0.6)),
    ((0.5, 0, 0.5, 1),),
    ((0.3, 0, 0.3, 1), (0.3, 0, 0.72, 0.25), (0.72, 0.25, 0.3, 0.5), (0.3, 0.5, 0.72, 0.75)),
    ((0.25, 1, 0.25, 0), (0.25, 0, 0.5, 0.3), (0.5, 0.3, 0.75, 0), (0.75, 0, 0.75, 1)),
    ((0.3, 0, 0.3, 1), (0.3, 0, 0.75, 0.3)),
    ((0.2, 0, 0.2, 1), (0.8, 0, 0.8, 1), (0.2, 0, 0.8, 1), (0.8, 0, 0.2, 1)),
)


def rune(draw, i, x, y, h, color, width, angle=0.0):
    """Rune i with its top-left near (x, y), h tall, turned by angle around its centre."""
    cx, cy = x + h * 0.3, y + h / 2
    ca, sa = math.cos(angle), math.sin(angle)

    def turn(px, py):
        dx, dy = x + px * h * 0.6 - cx, y + py * h - cy
        return cx + dx * ca - dy * sa, cy + dx * sa + dy * ca

    for x1, y1, x2, y2 in RUNES[i % len(RUNES)]:
        draw.line((*turn(x1, y1), *turn(x2, y2)), fill=color, width=width, joint="curve")


def save(image: Image.Image, name: str) -> None:
    image.resize((image.width // K, image.height // K), Image.LANCZOS).save(OUT / name)


def aurora(size, bands) -> Image.Image:
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    w = size[0]
    for y, amp, color, width, phase in bands:
        points = [
            (x, y + math.sin(x / (130 * K) + phase) * amp) for x in range(0, w + 20 * K, 12 * K)
        ]
        draw.line(points, fill=(*color, 120), width=width, joint="curve")
    return layer.filter(ImageFilter.GaussianBlur(14 * K))


def web() -> None:
    size = 300 * K
    image = aurora(
        (size, size), [(60 * K, 25 * K, AURORA, 60 * K, 0.5), (110 * K, 25 * K, ICE, 40 * K, 2)]
    )
    draw = ImageDraw.Draw(image)
    cx, cy, r = size, 0, 215 * K
    for rr, alpha in ((r + 34 * K, 110), (r - 30 * K, 70)):
        draw.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), outline=(*ICE, alpha), width=3 * K)
    n = 14
    for i in range(n):  # runes along the quarter ring, upright to the ring
        a = math.pi / 2 + (i + 0.5) / n * (math.pi / 2)
        x, y = cx + math.cos(a) * r, cy + math.sin(a) * r
        rune(draw, i * 5, x - 9 * K, y - 15 * K, 30 * K, (*ICE, 170), 3 * K, a - math.pi / 2)
    # fade out away from the corner: no hard edge where the layer ends
    fade = Image.new("L", (size, size), 0)
    fd = ImageDraw.Draw(fade)
    for step in range(60, 0, -1):
        rr = size * step / 60
        fd.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), fill=round(255 * min(1, (60 - step) / 22)))
    image.putalpha(ImageChops.multiply(image.getchannel("A"), fade))
    save(image, "va_web.png")


def raven(draw, x, y, s, flip, color):
    pts = [
        (0, 0), (40, -30), (95, -20), (120, -28), (104, -12), (130, 10), (90, 22), (70, 70),
        (20, 90), (38, 50), (-20, 60), (-70, 40), (-30, 30), (-40, 10), (-90, -10), (-140, -60),
        (-60, -40),
    ]  # fmt: skip
    draw.polygon([(x + (-px if flip else px) * s, y + py * s) for px, py in pts], fill=color)


def bats() -> None:
    image = Image.new("RGBA", (420 * K, 200 * K), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    raven(draw, 300 * K, 80 * K, 0.42 * K, False, (*ICE, 190))
    raven(draw, 175 * K, 120 * K, 0.3 * K, True, (*ICE, 130))
    for x, y, r, a in ((95 * K, 40 * K, 4 * K, 140), (60 * K, 95 * K, 3 * K, 100)):
        draw.ellipse((x - r, y - r, x + r, y + r), fill=(*AURORA, a))
    save(image, "va_bats.png")


def ground() -> None:
    w, h = 1080 * K, 190 * K
    image = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    top = 40 * K
    for y in range(top, h):  # the night fades in under the screen
        a = min(255, round(255 * (y - top) / (60 * K)))
        f = (y - top) / (h - top)
        field = (11, 43, 69)
        color = tuple(round(field[i] * (1 - f) + DEEP[i] * f) for i in range(3))
        draw.line((0, y, w, y), fill=(*color, a))
    image.alpha_composite(
        aurora(
            (w, h), [(95 * K, 18 * K, AURORA, 34 * K, 1.0), (120 * K, 14 * K, VIOLET, 22 * K, 2.5)]
        )
    )
    draw = ImageDraw.Draw(image)
    peaks = [(0, h)]  # dark mountains along the bottom
    for i, x in enumerate(range(0, w + 90 * K, 90 * K)):
        peaks.append((x, h - (36 + (i * 23) % 40) * K))
    peaks.append((w, h))
    draw.polygon(peaks, fill=(2, 10, 18, 255))
    draw.rectangle((0, top + 58 * K, w, top + 61 * K), fill=(*ICE, 255))
    for i in range(7):  # a quiet row of runes on the right
        rune(draw, i * 3, (690 + i * 50) * K, (top + 88) * K, 34 * K, (*ICE, 70 + i * 22), 3 * K)
    save(image, "va_ground.png")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    web()
    bats()
    ground()
