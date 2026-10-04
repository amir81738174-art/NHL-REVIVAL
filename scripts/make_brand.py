"""Generate the NHL REVIVAL logo set (needs fonttools, cairosvg).

python scripts/make_brand.py brand src/hockey_bot/bot/assets/Termina-Black.otf
"""

import sys
from pathlib import Path

import cairosvg
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
FONT = Path(sys.argv[2])
DARK, LIGHT = "#0b0b0c", "#f5f5f7"


def mark(cx, cy, s, color):
    """Faceoff circle: ring, centre spot, two hash marks per side. s = scale of a 1024 box."""
    r, w = 250 * s, 56 * s
    parts = [
        f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{color}" stroke-width="{w}"/>',
        f'<circle cx="{cx}" cy="{cy}" r="{72 * s}" fill="{color}"/>',
    ]
    hl, ht, gap = 92 * s, 40 * s, 62 * s
    outer = r + w / 2 - 2 * s
    for side in (-1, 1):
        for dy in (-gap, gap):
            x = cx + side * outer - (hl if side < 0 else 0)
            parts.append(
                f'<rect x="{x}" y="{cy + dy - ht / 2}" width="{hl}" height="{ht}" '
                f'rx="{ht / 2 * 0.35}" fill="{color}"/>'
            )
    return "".join(parts)


MARK_W, MARK_H = (250 + 28 + 92) * 2, (250 + 28) * 2  # box of the mark at s=1


def text_path(text, x, baseline, cap_h, color, tracking=0.06):
    f = TTFont(FONT)
    gs = f.getGlyphSet()
    cmap = f.getBestCmap()
    upm = f["head"].unitsPerEm
    cap = f["OS/2"].sCapHeight or 700
    k = cap_h / cap
    paths, pen_x = [], x
    for ch in text:
        if ch == " ":
            pen_x += gs[cmap[32]].width * k + tracking * upm * k
            continue
        g = gs[cmap[ord(ch)]]
        p = SVGPathPen(gs)
        g.draw(TransformPen(p, (k, 0, 0, -k, pen_x, baseline)))
        paths.append(p.getCommands())
        pen_x += g.width * k + tracking * upm * k
    width = pen_x - x - tracking * upm * k
    return f'<path d="{" ".join(paths)}" fill="{color}"/>', width


def svg(w, h, body, bg=None):
    rect = f'<rect width="{w}" height="{h}" fill="{bg}"/>' if bg else ""
    head = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
    )
    return f"{head}{rect}{body}</svg>"


def save(name, content, png_w):
    (OUT / f"{name}.svg").write_text(content, encoding="utf-8")
    cairosvg.svg2png(
        bytestring=content.encode(), write_to=str(OUT / f"{name}.png"), output_width=png_w
    )


# 1. Avatar / icon: square, mark centred and small enough for Telegram's circular crop.
for theme, bg, fg in (("dark", DARK, LIGHT), ("light", LIGHT, DARK)):
    save(f"icon_{theme}", svg(1024, 1024, mark(512, 512, 0.78, fg), bg), 1024)
    # Transparent mark only
    s = 1.0
    save(
        "mark_white" if theme == "dark" else "mark_black",
        svg(
            MARK_W,
            MARK_H,
            mark(MARK_W / 2, MARK_H / 2, s, fg),
        ),
        MARK_W,
    )

# 2. Horizontal lockup: mark + NHL REVIVAL.
for theme, bg, fg in (("dark", DARK, LIGHT), ("light", LIGHT, DARK)):
    s = 0.42
    mw, mh = MARK_W * s, MARK_H * s
    pad = 120
    cap = 92
    h = int(mh + 2 * pad)
    tx = pad + mw + 64
    probe, tw = text_path("NHL REVIVAL", tx, 0, cap, fg)
    w = int(tx + tw + pad)
    body = (
        mark(pad + mw / 2, h / 2, s, fg) + text_path("NHL REVIVAL", tx, h / 2 + cap / 2, cap, fg)[0]
    )
    save(f"logo_horizontal_{theme}", svg(w, h, body, bg), w * 2)

# 3. Stacked lockup for posters and splash.
for theme, bg, fg in (("dark", DARK, LIGHT), ("light", LIGHT, DARK)):
    W, H = 1200, 1200
    s = 0.56
    body = mark(W / 2, 500, s, fg)
    cap = 66
    _, tw = text_path("NHL REVIVAL", 0, 0, cap, fg)
    body += text_path("NHL REVIVAL", (W - tw) / 2, 500 + MARK_H * s / 2 + 96 + cap, cap, fg)[0]
    save(f"logo_stacked_{theme}", svg(W, H, body, bg), W)
print(sorted(p.name for p in OUT.iterdir()))
