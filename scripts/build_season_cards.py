"""Build the exclusive season collection «Первый лёд» (NHL Pass season 1).

    python scripts/build_season_cards.py                  # templates + quick Pillow renders
    node scripts/render_season_cards.cjs <studio> <photos...> <png dir>   # Card Studio look
    python scripts/build_season_cards.py --from-png <png dir>             # use those renders

Picks the best default card per slot in each league (12 players), adds OVR 76 templates to
data/catalog.json (collection `first_ice`) and renders 6 level images per card into
data/season_cards/ (committed, used by the bot next to data/render_cards).
Photos are cut from the player's default card and shown in black and white on frosted ice.
"""

from __future__ import annotations

import hashlib
import json
import random
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parents[1]
FONTS = ROOT / "src/hockey_bot/bot/assets"
OUT = ROOT / "data/season_cards"
COLLECTION = "first_ice"
SEASON_OVR = 76  # every season card is equally strong: tracks differ in count, not power
SLOTS = ("LW", "C", "RW", "LD", "RD", "G")
W, H = 520, 728
INK, ICE_TOP, ICE_BOTTOM = (11, 11, 12), (246, 248, 250), (214, 220, 226)


def asset_name(template_id: str, level: int) -> str:
    return hashlib.sha256(f"{template_id}:{level}".encode()).hexdigest() + ".jpg"


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / name), size)


def ice_background(seed: int) -> Image.Image:
    bg = Image.new("RGB", (W, H))
    draw = ImageDraw.Draw(bg)
    for y in range(H):
        t = y / (H - 1)
        draw.line(
            (0, y, W, y),
            fill=tuple(round(a + (b - a) * t) for a, b in zip(ICE_TOP, ICE_BOTTOM, strict=True)),
        )
    rng = random.Random(seed)
    cracks = Image.new("L", (W, H), 0)
    cd = ImageDraw.Draw(cracks)
    for _ in range(7):  # thin ice cracks
        x, y = rng.randint(0, W), rng.randint(0, H)
        for _ in range(rng.randint(4, 8)):
            nx, ny = x + rng.randint(-70, 70), y + rng.randint(-70, 70)
            cd.line((x, y, nx, ny), fill=rng.randint(60, 110), width=1)
            x, y = nx, ny
    cracks = cracks.filter(ImageFilter.GaussianBlur(0.6))
    white = Image.new("RGB", (W, H), (255, 255, 255))
    return Image.composite(white, bg, cracks)


def player_photo(src: Path) -> Image.Image:
    with Image.open(src) as card:
        crop = card.convert("RGB").resize((520, 728)).crop((190, 118, 492, 486))
    gray = ImageOps.autocontrast(ImageOps.grayscale(crop), cutoff=1)
    gray = gray.point(lambda v: min(255, int(v * 1.22)))  # studio background -> white
    gray = gray.resize((int(gray.width * 1.12), int(gray.height * 1.12)), Image.LANCZOS)
    return gray.convert("RGB")


def render(card: dict, level: int, photo: Image.Image, seed: int) -> Image.Image:
    img = ice_background(seed)
    # photo: multiply so the light studio background melts into the ice
    x0, y0 = W - photo.width + 20, 96
    region = img.crop((x0, y0, x0 + photo.width, y0 + photo.height))
    blended = ImageChops.multiply(region, photo)
    fade = Image.new("L", photo.size, 255)
    fd = ImageDraw.Draw(fade)
    edge = 60
    for i in range(edge):  # soft left, top and bottom edges
        v = int(255 * i / edge)
        fd.line((i, 0, i, photo.height), fill=v)
        fd.line((0, i, photo.width, i), fill=v)
    for i in range(120):
        y = photo.height - 1 - i
        fd.line((0, y, photo.width, y), fill=int(255 * i / 120))
    fade = ImageChops.darker(fade, fade.transpose(Image.FLIP_LEFT_RIGHT).point(lambda v: 255))
    img.paste(Image.composite(blended, region, fade), (x0, y0))
    d = ImageDraw.Draw(img)
    eyebrow = font("Inter-SemiBold.ttf", 17)
    d.text((28, 26), "ПЕРВЫЙ ЛЁД", font=eyebrow, fill=INK)
    d.text((W - 28, 26), "СЕЗОН 1", font=eyebrow, fill=INK, anchor="ra")
    d.line((28, 56, W - 28, 56), fill=INK, width=2)
    ovr = min(99, card["base_ovr"] + level)
    d.text((26, 74), str(ovr), font=font("Termina-Black.otf", 92), fill=INK)
    d.text((30, 180), "OVR", font=font("Inter-SemiBold.ttf", 18), fill=INK)
    chip = font("Inter-SemiBold.ttf", 20)
    tw = d.textlength(card["position"], font=chip)
    d.rounded_rectangle((28, 212, 28 + tw + 24, 244), 6, fill=INK)
    d.text((40, 228), card["position"], font=chip, fill=ICE_TOP, anchor="lm")
    # name band
    d.rectangle((0, 486, W, 612), fill=INK)
    d.text(
        (28, 506),
        card["first_name"].upper(),
        font=font("Inter-SemiBold.ttf", 18),
        fill=(200, 205, 210),
    )
    last = card["last_name"].upper()
    size = 46
    while font("Termina-Black.otf", size).getlength(last) > W - 56 and size > 24:
        size -= 2
    d.text((28, 532), last, font=font("Termina-Black.otf", size), fill=ICE_TOP)
    d.text(
        (28, 586),
        card["club"].replace("_", " "),
        font=font("Inter-SemiBold.ttf", 15),
        fill=(160, 166, 172),
    )
    # stats
    labels = ("SKT", "SHT", "PAS", "HND", "DEF", "PHY")
    col = (W - 56) / 6
    for i, key in enumerate(labels):
        x = 28 + i * col
        d.text((x, 630), key, font=font("Inter-SemiBold.ttf", 14), fill=(90, 96, 102))
        value = min(99, card["stats"][key] + level)
        d.text((x, 650), str(value), font=font("Termina-Black.otf", 22), fill=INK)
    d.text(
        (28, 700),
        f"УРОВЕНЬ +{level}" if level else "СЕЗОННАЯ КАРТА",
        font=font("Inter-SemiBold.ttf", 14),
        fill=INK,
    )
    for i in range(5):
        x = W - 28 - (5 - i) * 26
        d.rounded_rectangle((x, 704, x + 20, 710), 3, fill=INK if i < level else (180, 186, 192))
    return img


def import_png(folder: Path) -> None:
    """Convert Card Studio renders (scripts/render_season_cards.cjs) into bot assets."""
    count = 0
    for png in sorted(folder.glob("*__L*.png")):
        template, level = png.stem.rsplit("__L", 1)
        template_id = template.replace("__", ":", 1)
        with Image.open(png) as source:
            card = Image.new("RGB", source.size, (11, 11, 12))
            card.paste(source, mask=source.convert("RGBA").getchannel("A"))
            card.thumbnail((W, H), Image.LANCZOS)
            card.save(OUT / asset_name(template_id, int(level)), "JPEG", quality=90, optimize=True)
        count += 1
    print(f"{count} season card images imported")


def main() -> None:
    if len(sys.argv) == 3 and sys.argv[1] == "--from-png":
        OUT.mkdir(parents=True, exist_ok=True)
        import_png(Path(sys.argv[2]))
        return
    catalog_path = ROOT / "data/catalog.json"
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    cards = [c for c in catalog["cards"] if c["collection"] != COLLECTION]
    picked = []
    for league in ("NHL", "KHL"):
        for slot in SLOTS:
            pool = [
                c
                for c in cards
                if c["collection"] == "default"
                and c["league"] == league
                and c["position"] == slot
                and c.get("has_photo")
            ]
            picked.append(max(pool, key=lambda c: (c["base_ovr"], c["id"])))
    OUT.mkdir(parents=True, exist_ok=True)
    new = []
    for i, src in enumerate(picked):
        card = dict(src)
        card.pop("images", None)
        card["id"] = f"{COLLECTION}:{src['id'].split(':', 1)[1]}"
        card["collection"] = COLLECTION
        boost = SEASON_OVR - src["base_ovr"]
        card["base_ovr"] = SEASON_OVR
        card["stats"] = {k: max(40, min(99, v + boost)) for k, v in src["stats"].items()}
        card["images"] = {"archive": "season_cards", "files": []}
        photo = player_photo(ROOT / "data/render_cards" / asset_name(src["id"], 0))
        for level in range(6):
            render(card, level, photo, seed=i).save(
                OUT / asset_name(card["id"], level), "JPEG", quality=90, optimize=True
            )
        new.append(card)
    catalog["cards"] = cards + new
    catalog_path.write_text(json.dumps(catalog, ensure_ascii=False, indent=1), encoding="utf-8")
    for c in new:
        print(c["id"], c["position"], c["base_ovr"])


if __name__ == "__main__":
    main()
