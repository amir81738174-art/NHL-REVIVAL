"""Picture for the community event posts (chat, channel, DMs): goal, progress bar, 5 steps."""

from __future__ import annotations

import io
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from hockey_bot.game import community, economy

FONTS = Path(__file__).parent / "assets"
W, H = 1080, 1350
BG = (11, 11, 12)
INK = (245, 245, 247)
SEC = (161, 161, 166)
LINE = (44, 44, 48)
ACCENT = (255, 122, 26)  # fire orange: the only colour of the event


def _f(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / name), size)


def _num(n: int) -> str:
    return f"{n:,}".replace(",", " ")


def _short(rewards) -> str:
    """Compact reward label for the picture."""
    parts = []
    for kind, value in rewards:
        if kind == "coins":
            parts.append(f"{value} монет")
        elif kind == "pack":
            parts.append("пак из 3" if value == "standard" else "карточка")
        elif kind == "card":
            parts.append({"first_line": "First Line", "totw": "TOTW"}.get(str(value), "карта"))
        elif kind == "plus":
            parts.append(f"FACEOFF+ {value} дн")
        elif kind == "community_card":
            parts.append("эксклюзив")
    text = " + ".join(parts)
    return text.replace(" монет", "") if len(text) > 30 else text


def render(total: int, headline: str, sub: str) -> bytes:
    reached = community.reached(total)
    goal = community.GOAL
    img = Image.new("RGB", (W, H), BG)
    glow = Image.new("RGB", (W, H), BG)
    gd = ImageDraw.Draw(glow)
    gd.ellipse((-200, 820, 1280, 1700), fill=(70, 30, 6))
    img = Image.blend(img, glow.filter(ImageFilter.GaussianBlur(170)), 0.9)
    d = ImageDraw.Draw(img)

    def ctext(y, t, font, fill):
        w = d.textlength(t, font=font)
        d.text(((W - w) / 2, y), t, font=font, fill=fill)

    ctext(70, "FACEOFF  ·  ИВЕНТ ЧАТА", _f("Inter-SemiBold.ttf", 30), SEC)
    size = 120
    while d.textlength(headline, font=_f("InterDisplay-Bold.ttf", size)) > 960 and size > 60:
        size -= 6
    ctext(118, headline, _f("InterDisplay-Bold.ttf", size), INK)
    ctext(118 + size + 22, sub, _f("Inter-SemiBold.ttf", 36), SEC)

    # big counter
    big = _f("Termina-Black.otf", 120)
    count = _num(min(total, goal))
    ctext(400, count, big, INK)
    ctext(540, f"из {_num(goal)} сообщений", _f("Inter-SemiBold.ttf", 38), SEC)

    # progress bar with step ticks
    x0, x1, y = 90, 990, 640
    d.rounded_rectangle((x0, y, x1, y + 34), 17, fill=LINE)
    frac = min(1.0, total / goal) if goal else 1.0
    if frac > 0:
        d.rounded_rectangle((x0, y, x0 + max(34, (x1 - x0) * frac), y + 34), 17, fill=ACCENT)
    for need, _ in economy.COMMUNITY_STEPS[:-1]:
        tx = x0 + (x1 - x0) * need / goal
        d.rectangle((tx - 2, y - 8, tx + 2, y + 42), fill=BG)

    # steps
    row_font = _f("InterDisplay-Bold.ttf", 40)
    rew_font = _f("Inter-SemiBold.ttf", 31)
    top = 724
    for i, (need, rewards) in enumerate(economy.COMMUNITY_STEPS):
        yy = top + i * 102
        done = i in reached
        cx, cy, r = 118, yy + 30, 26
        if done:
            d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=ACCENT)
            d.line((cx - 12, cy + 1, cx - 3, cy + 10, cx + 13, cy - 9), fill=BG, width=7)
        else:
            d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=SEC, width=5)
        d.text((170, yy + 4), _num(need), font=row_font, fill=INK if done else SEC)
        text = _short(rewards)
        w = d.textlength(text, font=rew_font)
        d.text((990 - w, yy + 12), text, font=rew_font, fill=INK if done else SEC)
        if i < len(economy.COMMUNITY_STEPS) - 1:
            d.line((90, yy + 82, 990, yy + 82), fill=LINE, width=2)

    pill = economy.SOCIAL_CARDS["chat"][1]
    pf = _f("InterDisplay-Bold.ttf", 46)
    pw = d.textlength(pill, font=pf)
    d.rounded_rectangle(((W - pw) / 2 - 40, 1262, (W + pw) / 2 + 40, 1330), 34, fill=INK)
    d.text(((W - pw) / 2, 1268), pill, font=pf, fill=BG)

    out = io.BytesIO()
    img.save(out, "JPEG", quality=90)
    return out.getvalue()
