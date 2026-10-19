"""Render an exclusive TOTS Rebirth card in the look of the existing TOTS cards.

    python scripts/render_tots_exclusive.py            # needs rembg (dev only)

The TOTS Rebirth template is not in the repository, only its six cards (6 levels each). Every
level of the new card starts from the same level of a TOTS card, so the frame, «BASE CARD» /
«UPGRADE +N» and the level dots stay original. The player is replaced: the background behind him
is rebuilt from the six TOTS cards (each pixel from the cards whose player does not cover it),
the old texts are smoothed out from their surroundings and the new ones drawn on top.
Writes data/season_cards/<asset_name(id, level)> for levels 0–5 and the card's entry in
data/catalog.json (collection tots_exclusive: never in packs, untradable).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build_season_cards import OUT, H, W, asset_name  # noqa: E402

FONTS = ROOT / "src/hockey_bot/bot/assets"
BASE = "tots:NHL_EDMONTON_97_MCDAVID"  # its levels are the canvas
PHOTO_WINDOW = (100, 120, 500, 495)  # where the player stands
CARD = {
    "id": "tots_exclusive:NHL_MINNESOTA_97_KAPRIZOV",
    "first": "KIRILL",
    "last": "KAPRIZOV",
    "club": "MINNESOTA WILD",
    "position": "LW",
    "ovr": 79,
    "stats": {"SKT": 81, "SHT": 84, "PAS": 80, "HND": 82, "DEF": 71, "PHY": 77},
    "photo": ROOT / "card-studio/dist/player-photos/kirill-kaprizov.png",
    "league": "NHL",
    "club_key": "MINNESOTA",
    "club_ru": "Миннесота Уайлд",
    "number": 97,
}
STAT_X = (29, 108, 187, 266, 345, 424)  # left edge of each stat number
WHITE, LAVENDER, PINK = (255, 236, 255), (213, 186, 255), (255, 92, 200)


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / name), size)


def tots_ids() -> list[str]:
    cards = json.loads((ROOT / "data/catalog.json").read_text(encoding="utf-8"))["cards"]
    return [c["id"] for c in cards if c["collection"] == "tots"]


def clean_background() -> np.ndarray:
    """The photo window without a player: a weighted mix of the six TOTS cards, each pixel
    mostly from cards whose player (rembg mask) does not cover it; the new photo covers the
    middle, where all of them stand."""
    from rembg import new_session, remove

    session = new_session("isnet-general-use")
    acc = weight = cover = None
    for template_id in tots_ids():
        card = Image.open(OUT / asset_name(template_id, 0)).convert("RGB")
        mask = Image.new("L", card.size, 0)
        mask.paste(
            remove(card.crop(PHOTO_WINDOW), session=session, only_mask=True), PHOTO_WINDOW[:2]
        )
        m = np.asarray(mask.filter(ImageFilter.MaxFilter(9)), dtype=float) / 255
        w = np.clip(1 - m, 0, 1) ** 4 + 1e-6
        rgb = np.asarray(card, dtype=float)
        acc = rgb * w[..., None] if acc is None else acc + rgb * w[..., None]
        weight = w if weight is None else weight + w
        cover = m if cover is None else np.minimum(cover, m)
    # where every player stands there is nothing to take: smooth it out from around
    return harmonic_fill(acc / weight[..., None], cover > 0.3, 3000)


def harmonic_fill(rgb: np.ndarray, mask: np.ndarray, iterations: int = 1500) -> np.ndarray:
    """Fill masked pixels smoothly from their surroundings (Laplace: each one the mean of its
    neighbours), so a gradient panel stays a gradient and the old text disappears."""
    out = rgb.copy()
    ys, xs = np.nonzero(mask)
    y0, y1, x0, x1 = ys.min() - 1, ys.max() + 2, xs.min() - 1, xs.max() + 2
    sub, m = out[y0:y1, x0:x1], mask[y0:y1, x0:x1]
    sub[m] = sub[~m].mean(0)
    for _ in range(iterations):
        avg = (
            np.roll(sub, 1, 0) + np.roll(sub, -1, 0) + np.roll(sub, 1, 1) + np.roll(sub, -1, 1)
        ) / 4
        sub[m] = avg[m]
    out[y0:y1, x0:x1] = sub
    return out


def text_mask(rgb: np.ndarray, box: tuple[int, int, int, int], thr: float, grow: int) -> np.ndarray:
    lum = rgb.mean(2)
    mask = np.zeros(lum.shape, bool)
    x0, y0, x1, y1 = box
    mask[y0:y1, x0:x1] = lum[y0:y1, x0:x1] > thr
    img = Image.fromarray((mask * 255).astype("uint8")).filter(ImageFilter.MaxFilter(grow))
    return np.asarray(img) > 0


# Fire of the exclusives, ported from card-studio/dist/fire.js (same seeds and colours), drawn
# in Card Studio units (900×1260) and scaled down to the card.
FIRE_LAYERS = ("#7a1608", "#d8341a", "#ff7a1a", "#ffc23a")
FIRE_SPARKS = ("#ffb03a", "#ff7a1a")
FIRE_FRAME = ("#ffb03a", "#ff7a1a", "#ff5a1a")
FIRE_PILL = "#ff8c1a"
STUDIO = (900, 1260)


def s_rand(seed: int):
    state = seed & 0xFFFFFFFF

    def r() -> float:
        nonlocal state
        state = (state * 1664525 + 1013904223) & 0xFFFFFFFF
        return state / 4294967296

    return r


def fire_peaks(seed: int, scale: float) -> list[tuple[float, float]]:
    r, peaks, px = s_rand(seed), [], -20.0
    while px <= 920:
        peaks.append((px, (28 + (max(0.0, px) / 900) ** 1.5 * 150) * scale * (0.55 + r() * 0.6)))
        px += 26 + r() * 34
    return peaks


def hex_rgb(value: str) -> tuple[int, int, int]:
    return tuple(int(value[i : i + 2], 16) for i in (1, 3, 5))


def fire_overlay() -> Image.Image:
    """Flames behind the name band, the orange frame and the EXCLUSIVE pill."""
    w, h = STUDIO
    top, base = 850, 1065
    layer = Image.new("RGBA", STUDIO, (0, 0, 0, 0))
    band = Image.new("RGBA", STUDIO, (0, 0, 0, 0))
    wash = np.zeros((base - top, w, 4), dtype=np.uint8)
    wash[..., :3] = hex_rgb("#ff7a1a")
    x = np.arange(w) / (w - 1)
    wash[..., 3] = np.interp(x, (0, 0.45, 1), (0, 0x33, 0xAA)).astype(np.uint8)
    band.alpha_composite(Image.fromarray(wash, "RGBA"), (0, top))
    draw = ImageDraw.Draw(band)
    for (seed, scale), color in zip(
        ((11, 1.05), (23, 0.85), (37, 0.62), (51, 0.36)), FIRE_LAYERS, strict=True
    ):
        peaks = fire_peaks(seed, scale)
        points = [(-20, base)]
        for i, (px, ph) in enumerate(peaks):
            points.append((px, base - ph))
            if i + 1 < len(peaks):
                nx, nh = peaks[i + 1]
                points.append(((px + nx) / 2, base - min(ph, nh) * 0.45))
        points.append((920, base))
        draw.polygon(points, fill=color)
    r = s_rand(77)
    for _ in range(46):
        sx, sy = 430 + r() * 450, top + 12 + r() * 150
        alpha = round((0.45 + r() * 0.5) * 255)
        color = FIRE_SPARKS[0] if r() < 0.5 else FIRE_SPARKS[1]
        radius = 1.5 + r() * 2.5
        dot = Image.new("RGBA", STUDIO, (0, 0, 0, 0))
        ImageDraw.Draw(dot).ellipse(
            (sx - radius, sy - radius, sx + radius, sy + radius), fill=hex_rgb(color) + (alpha,)
        )
        band.alpha_composite(dot)
    clip = Image.new("L", STUDIO, 0)
    ImageDraw.Draw(clip).rectangle((0, top, w, base), fill=255)
    layer.paste(
        band, (0, 0), Image.composite(band, Image.new("RGBA", STUDIO), clip).getchannel("A")
    )
    # the orange frame: a diagonal gradient stroke
    t = (np.add.outer(np.arange(h) / h, np.arange(w) / w) / 2)[..., None]
    a, b, c = (np.array(hex_rgb(v), dtype=float) for v in FIRE_FRAME)
    grad = np.where(t < 0.5, a + (b - a) * (t / 0.5), b + (c - b) * ((t - 0.5) / 0.5))
    ring = Image.new("L", STUDIO, 0)
    ImageDraw.Draw(ring).rounded_rectangle((5, 5, 895, 1255), 24, outline=255, width=10)
    frame = Image.fromarray(grad.astype("uint8"), "RGB").convert("RGBA")
    frame.putalpha(ring)
    layer.alpha_composite(frame)
    return layer.resize((W, H), Image.LANCZOS)


def glow_text(card: Image.Image, xy, text, fnt, fill, glow, radius=6, anchor="la") -> None:
    layer = Image.new("RGBA", card.size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).text(xy, text, font=fnt, fill=glow + (200,), anchor=anchor)
    card.alpha_composite(layer.filter(ImageFilter.GaussianBlur(radius)))
    ImageDraw.Draw(card).text(xy, text, font=fnt, fill=fill, anchor=anchor)


def render(level: int, background: np.ndarray, photo: Image.Image) -> Image.Image:
    base = np.asarray(Image.open(OUT / asset_name(BASE, level)).convert("RGB"), dtype=float)
    rgb = base.copy()
    # the player: the rebuilt window (frame and badge are the same on every TOTS card)
    x0, y0, x1, y1 = PHOTO_WINDOW
    rgb[y0:y1, x0:x1] = background[y0:y1, x0:x1]
    # old texts: OVR digits, first name, last name with its glow, club, stat numbers
    for box, thr, grow in (
        ((36, 84, 168, 160), 120, 9),
        ((26, 508, 140, 528), 60, 7),
        ((24, 532, 330, 578), 30, 9),
        ((26, 586, 200, 602), 60, 5),
        *(((x - 3, 650, x + 50, 672), 80, 5) for x in STAT_X),
    ):
        rgb = harmonic_fill(rgb, text_mask(rgb, box, thr, grow))
    card = Image.fromarray(rgb.clip(0, 255).astype("uint8")).convert("RGBA")
    # fire of the exclusives: flames behind the name band, the orange frame
    card.alpha_composite(fire_overlay())
    # the photo, bottom aligned on the panel like the other TOTS cards
    pw = 440
    p = photo.resize((pw, round(photo.height * pw / photo.width)), Image.LANCZOS)
    card.alpha_composite(p, (300 - pw // 2, 494 - p.height))
    # the TEAM OF THE SEASON badge sits over the photo: put it back from the base card
    badge = Image.fromarray(base.astype("uint8")).crop((316, 404, 494, 452)).convert("RGBA")
    card.alpha_composite(badge, (316, 404))
    draw = ImageDraw.Draw(card)
    ovr = CARD["ovr"] + level
    glow_text(card, (101, 122), str(ovr), font("Termina-Black.otf", 84), WHITE, PINK, 10, "mm")
    # position pill: repaint and write the new position
    draw.rounded_rectangle((110, 175, 158, 191), 4, fill=(126, 217, 255))
    draw.text(
        (134, 183),
        CARD["position"],
        font=font("Termina-Black.otf", 13),
        fill=(16, 8, 40),
        anchor="mm",
    )
    glow_text(card, (28, 512), CARD["first"], font("Termina-Black.otf", 15), LAVENDER, PINK, 4)
    glow_text(card, (26, 536), CARD["last"], font("Termina-Black.otf", 38), WHITE, PINK, 8)
    draw.text((28, 589), CARD["club"], font=font("Inter-SemiBold.ttf", 12), fill=(200, 196, 220))
    # «EXCLUSIVE» pill of the fire exclusives: this card exists only in the starter set
    k = W / STUDIO[0]
    draw.rounded_rectangle((636 * k, 872 * k, 852 * k, 920 * k), 24 * k, fill=FIRE_PILL)
    draw.text(
        (744 * k, 896 * k),
        "EXCLUSIVE",
        font=font("Termina-Black.otf", 13),
        fill=(16, 16, 16),
        anchor="mm",
    )
    for x, value in zip(STAT_X, CARD["stats"].values(), strict=True):
        draw.text(
            (x, 654), str(min(99, value + level)), font=font("Termina-Black.otf", 17), fill=WHITE
        )
    return card.convert("RGB")


def add_to_catalog() -> None:
    path = ROOT / "data/catalog.json"
    catalog = json.loads(path.read_text(encoding="utf-8"))
    collection = CARD["id"].split(":", 1)[0]
    cards = [c for c in catalog["cards"] if c["id"] != CARD["id"]]
    cards.append(
        {
            "id": CARD["id"],
            "collection": collection,
            "league": CARD["league"],
            "club": CARD["club_key"],
            "club_ru": CARD["club_ru"],
            "first_name": CARD["first"],
            "last_name": CARD["last"],
            "number": CARD["number"],
            "position": CARD["position"],
            "base_ovr": CARD["ovr"],
            "stats": CARD["stats"],
            "has_photo": True,
            "photo_key": CARD["last"],
            "accent": "#b44dff",
            "images": {"archive": "season_cards", "files": []},
        }
    )
    catalog["cards"] = cards
    path.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    add_to_catalog()
    background = clean_background()
    with Image.open(CARD["photo"]) as source:
        photo = source.convert("RGBA").crop(source.getbbox())
    for level in range(6):
        render(level, background, photo).save(
            OUT / asset_name(CARD["id"], level), "JPEG", quality=90, optimize=True
        )
    print(f"{CARD['id']}: 6 levels")


if __name__ == "__main__":
    main()
