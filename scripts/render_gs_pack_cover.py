"""The cover of «Пак Global Series»: a foil pack in the Global Series · Finland look.

    python scripts/render_gs_pack_cover.py [out.jpg]

Helsinki under the northern lights (the art of the card template, card-studio/dist/gs_art.js) on a
crimped foil pack, «GLOBAL SERIES» with the «FINLAND 2026» pill, the three exclusive cards fanned,
the ice ribbon «HELSINKI • FINLAND». Writes data/announce/gs_pack.jpg by default.
"""

from __future__ import annotations

import base64
import io
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from hockey_bot.bot.rendering import asset_name  # noqa: E402
from hockey_bot.game import economy  # noqa: E402

FONTS = ROOT / "src/hockey_bot/bot/assets"
W, H = 1080, 1350
PX, PY, PW, PH = 150, 70, 780, 1210  # the pack
CRIMP = 62
CYAN, ICE, DEEP = (47, 216, 255), (191, 244, 255), (4, 20, 43)


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / name), size)


def art() -> Image.Image:
    text = (ROOT / "card-studio/dist/gs_art.js").read_text("utf-8")
    data = re.search(r"base64,([A-Za-z0-9+/=]+)", text).group(1)
    return Image.open(io.BytesIO(base64.b64decode(data))).convert("RGB")


def card(template_id: str, width: int) -> Image.Image:
    im = Image.open(ROOT / "data/season_cards" / asset_name(template_id, 0)).convert("RGBA")
    im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, *im.size), round(width * 0.03), fill=255)
    im.putalpha(mask)
    return im


def shadowed(base: Image.Image, im: Image.Image, cx: int, cy: int, angle: float) -> None:
    rot = im.rotate(angle, resample=Image.BICUBIC, expand=True)
    shadow = Image.new("RGBA", rot.size, (0, 0, 0, 0))
    shadow.putalpha(rot.getchannel("A").point(lambda a: a * 0.7))
    shadow = Image.composite(Image.new("RGBA", rot.size, (0, 8, 20, 255)), shadow, shadow)
    pad = 40
    glow = Image.new("RGBA", (rot.width + 2 * pad, rot.height + 2 * pad), (0, 0, 0, 0))
    glow.paste(shadow, (pad, pad + 18), shadow)
    glow = glow.filter(ImageFilter.GaussianBlur(22))
    base.alpha_composite(glow, (cx - glow.width // 2, cy - glow.height // 2))
    base.alpha_composite(rot, (cx - rot.width // 2, cy - rot.height // 2))


def glow_text(base, xy, text, fnt, fill, glow, blur=14, anchor="mm"):
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).text(xy, text, font=fnt, fill=(*glow, 255), anchor=anchor)
    base.alpha_composite(layer.filter(ImageFilter.GaussianBlur(blur)))
    ImageDraw.Draw(base).text(xy, text, font=fnt, fill=fill, anchor=anchor)


def pack_shape() -> Image.Image:
    """The pack's mask: a rectangle with zigzag crimped top and bottom edges."""
    mask = Image.new("L", (PW, PH), 0)
    d = ImageDraw.Draw(mask)
    d.rectangle((0, 14, PW, PH - 14), fill=255)
    tooth = 26
    for x in range(0, PW, tooth):
        d.polygon([(x, 14), (x + tooth / 2, 0), (x + tooth, 14)], fill=255)
        d.polygon([(x, PH - 14), (x + tooth / 2, PH), (x + tooth, PH - 14)], fill=255)
    return mask


def pack() -> Image.Image:
    body = Image.new("RGBA", (PW, PH), (*DEEP, 255))
    a = art()
    scale = (PH - 2 * CRIMP) / a.height * 1.02
    a = a.resize((round(a.width * scale), round(a.height * scale)), Image.LANCZOS)
    body.paste(a, ((PW - a.width) // 2, CRIMP))
    # darker at the top for the logo and at the bottom for the ribbon
    shade = Image.new("RGBA", (PW, PH), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade)
    for y in range(PH):
        t = y / PH
        k = max(0.0, 1 - t / 0.30) * 0.85 + max(0.0, (t - 0.62) / 0.38) * 0.9
        sd.line((0, y, PW, y), fill=(*DEEP, round(255 * min(1.0, k))))
    body.alpha_composite(shade)
    # foil: soft diagonal light streaks
    foil = Image.new("RGBA", (PW, PH), (0, 0, 0, 0))
    fd = ImageDraw.Draw(foil)
    for x0, w_, al in ((-200, 120, 34), (90, 50, 26), (520, 160, 22), (760, 60, 20)):
        fd.polygon(
            [(x0, PH), (x0 + w_, PH), (x0 + w_ + 700, 0), (x0 + 700, 0)], fill=(255, 255, 255, al)
        )
    body.alpha_composite(foil.filter(ImageFilter.GaussianBlur(18)))
    # crimped strips: brushed ice metal with vertical ridges
    for y0 in (0, PH - CRIMP):
        strip = Image.new("RGBA", (PW, CRIMP), (0, 0, 0, 0))
        st = ImageDraw.Draw(strip)
        for y in range(CRIMP):
            t = abs(y - CRIMP / 2) / (CRIMP / 2)
            c = tuple(round(ICE[i] * (1 - t * 0.45) + DEEP[i] * t * 0.45) for i in range(3))
            st.line((0, y, PW, y), fill=(*c, 255))
        for x in range(0, PW, 9):
            st.line((x, 0, x, CRIMP), fill=(255, 255, 255, 70 if x % 18 else 25), width=2)
        body.alpha_composite(strip, (0, y0))
    d = ImageDraw.Draw(body)
    d.line((0, CRIMP, PW, CRIMP), fill=(*CYAN, 255), width=4)
    d.line((0, PH - CRIMP, PW, PH - CRIMP), fill=(*CYAN, 255), width=4)
    for cy_, text, f in (
        (CRIMP // 2 + 4, "FACEOFF", font("Termina-Black.otf", 24)),
        (PH - CRIMP // 2 - 4, "1 ЭКСКЛЮЗИВ · БЕЗ ПОВТОРОВ", font("InterDisplay-Bold.ttf", 24)),
    ):
        tw = f.getlength(text) + 44
        d.rounded_rectangle((PW / 2 - tw / 2, cy_ - 20, PW / 2 + tw / 2, cy_ + 20), 20, fill=DEEP)
        d.text((PW // 2, cy_), text, font=f, fill=(238, 249, 255), anchor="mm")
    # the logo
    big = font("Termina-Black.otf", 92)
    ImageDraw.Draw(body).text(
        (PW // 2, CRIMP + 105), "GLOBAL", font=big, fill=(238, 249, 255), anchor="mm"
    )
    glow_text(body, (PW // 2, CRIMP + 205), "SERIES", big, CYAN, CYAN, 18)
    # the pill
    pf = font("Termina-Black.otf", 26)
    pw_ = round(pf.getlength("FINLAND 2026")) + 64
    px0, py0 = (PW - pw_) // 2, CRIMP + 268
    pill = Image.new("RGBA", body.size, (0, 0, 0, 0))
    ImageDraw.Draw(pill).rounded_rectangle(
        (px0, py0, px0 + pw_, py0 + 54), 27, outline=(*CYAN, 255), width=4
    )
    body.alpha_composite(pill.filter(ImageFilter.GaussianBlur(8)))
    body.alpha_composite(pill)
    ImageDraw.Draw(body).text(
        (PW // 2, py0 + 28), "FINLAND 2026", font=pf, fill=(238, 249, 255), anchor="mm"
    )
    # the three cards fanned
    cy = CRIMP + 700
    shadowed(body, card(economy.GS_CARDS[1], 250), PW // 2 - 205, cy + 40, 11)
    shadowed(body, card(economy.GS_CARDS[2], 250), PW // 2 + 205, cy + 40, -11)
    shadowed(body, card(economy.GS_CARDS[0], 320), PW // 2, cy, 0)
    # the ice ribbon
    ry, rh = PH - CRIMP - 118, 64
    rib = Image.new("RGBA", body.size, (0, 0, 0, 0))
    rd = ImageDraw.Draw(rib)
    rd.polygon([(110, ry), (PW - 110, ry), (PW - 145, ry + rh), (145, ry + rh)], fill=(*CYAN, 255))
    body.alpha_composite(rib.filter(ImageFilter.GaussianBlur(16)))
    rd = ImageDraw.Draw(body)
    for y in range(rh):
        t = y / rh
        c = tuple(
            round(233 * (1 - t) + ICE[i] * t)
            if i == 0
            else round([251, 255][i - 1] * (1 - t) + ICE[i] * t)
            for i in range(3)
        )
        inset = 35 * t
        rd.line((110 + inset, ry + y, PW - 110 - inset, ry + y), fill=c)
    rd.text(
        (PW // 2, ry + rh // 2 + 2),
        "HELSINKI • FINLAND",
        font=font("Termina-Black.otf", 30),
        fill=(6, 31, 63),
        anchor="mm",
    )
    for s in (-1, 1):
        x1 = PW // 2 + s * (PW // 2 - 110)
        rd.line((x1 + s * 8, ry + rh // 2, x1 + s * 60, ry + rh // 2), fill=CYAN, width=4)
    body.putalpha(pack_shape())
    return body


def main() -> None:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data/announce/gs_pack.jpg"
    bg = Image.new("RGBA", (W, H), (*DEEP, 255))
    bd = ImageDraw.Draw(bg)
    for r in range(620, 0, -6):  # the cyan halo behind the pack
        a = round(70 * (1 - r / 620) ** 1.6)
        bd.ellipse(
            (W / 2 - r, H / 2 - r * 1.1, W / 2 + r, H / 2 + r * 1.1),
            fill=(*[round(DEEP[i] + (CYAN[i] - DEEP[i]) * a / 255) for i in range(3)], 255),
        )
    body = pack()
    halo = Image.new("RGBA", bg.size, (0, 0, 0, 0))
    halo.paste(Image.new("RGBA", body.size, (*CYAN, 200)), (PX, PY), body.getchannel("A"))
    bg.alpha_composite(halo.filter(ImageFilter.GaussianBlur(30)))
    tilt = body.rotate(-3, resample=Image.BICUBIC, expand=True)
    bg.alpha_composite(tilt, (PX - (tilt.width - PW) // 2, PY - (tilt.height - PH) // 2))
    bg.convert("RGB").save(out, "JPEG", quality=90, optimize=True)
    print(out)


if __name__ == "__main__":
    main()
