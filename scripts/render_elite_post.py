"""Poster of the event «Элита FACEOFF» for the channel, the chat and the players:

    python scripts/render_elite_post.py

data/announce/elite.jpg (1080×1350): the pink of the avatar, the title, the start card Gauthier 74
in front, Pastrňák 80 (the goal «40 в элите») and McDavid 82 (the top-1) behind it. Cards come
from data/season_cards (scripts/build_elite_cards.py).
"""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from build_season_cards import OUT, asset_name  # noqa: E402

ASSETS = ROOT / "src/hockey_bot/bot/assets"
W, H = 1080, 1350
PINK, PALE, DEEP = (255, 79, 163), (255, 209, 232), (42, 6, 24)


def face(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(ASSETS / name), size)


def card(template_id: str, width: int, angle: float) -> Image.Image:
    with Image.open(OUT / asset_name(template_id, 0)) as src:
        im = src.convert("RGBA")
    im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, *im.size), radius=width // 34, fill=255)
    im.putalpha(mask)
    return im.rotate(angle, resample=Image.BICUBIC, expand=True)


def shadowed(base: Image.Image, im: Image.Image, xy: tuple[int, int]) -> None:
    shadow = Image.new("RGBA", base.size, (0, 0, 0, 0))
    alpha = im.getchannel("A").point(lambda v: v * 0.55)
    blob = Image.new("RGBA", im.size, (*DEEP, 255))
    blob.putalpha(alpha)
    shadow.alpha_composite(blob, (xy[0] + 10, xy[1] + 24))
    base.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(22)))
    base.alpha_composite(im, xy)


def main() -> None:
    image = Image.new("RGBA", (W, H))
    draw = ImageDraw.Draw(image)
    for y in range(H):  # pink at the top, deep at the bottom
        f = y / H
        draw.line(
            (0, y, W, y), fill=tuple(round(PINK[i] * (1 - f) + DEEP[i] * f) for i in range(3))
        )
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse((140, 380, 940, 1180), fill=(*PALE, 120))
    image.alpha_composite(glow.filter(ImageFilter.GaussianBlur(90)))
    draw = ImageDraw.Draw(image)
    draw.text(
        (W // 2, 92),
        "ЭЛИТА FACEOFF",
        font=face("InterDisplay-Bold.ttf", 96),
        fill="white",
        anchor="mm",
    )
    draw.text(
        (W // 2, 172),
        "розовая ава · 72 часа · 03.11–06.11",
        font=face("Inter-SemiBold.ttf", 40),
        fill=PALE,
        anchor="mm",
    )
    left = card("elite_gold:NHL_BOSTON_88_PASTRNAK", 440, 9)
    right = card("elite_crown:NHL_EDMONTON_97_MCDAVID", 440, -9)
    middle = card("elite:NHL_ANAHEIM_61_GAUTHIER", 560, 0)
    shadowed(image, left, (-10, 360))
    shadowed(image, right, (W - right.width + 10, 360))
    shadowed(image, middle, ((W - middle.width) // 2, 236))
    draw = ImageDraw.Draw(image)
    for y, text, size in (
        (H - 150, "Готье 74 — сразу, как бот увидит розовую аву", 38),
        (H - 80, "40 розовых ав — Пастрняк 80 каждому в элите", 38),
    ):
        draw.text(
            (W // 2, y), text, font=face("Inter-SemiBold.ttf", size), fill="white", anchor="mm"
        )
    image.convert("RGB").save(ROOT / "data/announce/elite.jpg", quality=90, optimize=True)


if __name__ == "__main__":
    main()
