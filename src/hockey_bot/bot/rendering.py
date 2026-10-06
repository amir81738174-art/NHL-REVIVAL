"""Monochrome Telegram covers. No disk writes, Telegram calls or database access.

An image is a cover, not a copy of the caption: it shows the few facts that matter on a
screen (score, rating, cards). The caption keeps the full text, so a parse miss only costs
the cover its detail and falls back to a clean list layout.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import re
from datetime import UTC, datetime
from functools import lru_cache
from html import unescape
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageOps

from hockey_bot.paths import project_root

log = logging.getLogger(__name__)

WIDTH = 1080
PAD = 72
# One neutral scale, no accent colour. Contrast on BG: INK 18.6:1, SECONDARY 7.6:1.
BG = "#0b0b0c"
SURFACE = "#161618"
LINE = "#2c2c2e"
STRONG_LINE = "#48484a"
INK = "#f5f5f7"
SECONDARY = "#a1a1a6"
# Compatibility aliases for older imports.
PANEL, MUTED, ACCENT = SURFACE, SECONDARY, INK

FONTS = Path(__file__).parent / "assets"
FACES = {
    "regular": "Inter-Regular.ttf",
    "medium": "Inter-Medium.ttf",
    "semibold": "Inter-SemiBold.ttf",
    "bold": "InterDisplay-Bold.ttf",
    "num": "Termina-Black.otf",  # digits and punctuation only
}
_slots = asyncio.Semaphore(2)
_SYMBOLS = re.compile("[\u2600-\u27bf\U0001f000-\U0001faff\ufe0f\u200d]")


def plain(text: str) -> str:
    return unescape(re.sub(r"<[^>]*>", "", text))


def clean(text: str) -> str:
    """Drop emoji the text face cannot draw (they stay in the caption)."""
    return _SYMBOLS.sub("", text).strip()


def caption(text: str) -> str:
    """Bound in UTF-16 units, without splitting HTML or a Unicode code point."""
    value = plain(text)
    if len(value.encode("utf-16-le")) <= 2048:
        return value
    # Preserve decisions and rewards at the end of a live board.
    head = value.splitlines()[0].encode("utf-16-le")[:240].decode("utf-16-le", errors="ignore")
    tail = value.encode("utf-16-le")[-1700:].decode("utf-16-le", errors="ignore")
    tail = tail.partition("\n")[2] or tail
    return head + "\n…\n" + tail


def rich_caption(text: str) -> tuple[str, str | None]:
    """HTML caption (bold, premium emoji) when it fits Telegram's 1024 visible characters;
    otherwise the bounded plain caption."""
    if len(plain(text).encode("utf-16-le")) <= 2048:
        return text, "HTML"
    return caption(text), None


@lru_cache(maxsize=256)
def font(size: int, bold: bool = False, weight: str | None = None):
    return ImageFont.truetype(str(FONTS / FACES[weight or ("bold" if bold else "regular")]), size)


def asset_name(template_id: str, level: int) -> str:
    return hashlib.sha256(f"{template_id}:{level}".encode()).hexdigest() + ".jpg"


def wrap(
    value: str, size: int, width: int, bold: bool = False, weight: str | None = None
) -> list[str]:
    """Measure glyphs, including long unbroken names; never shrink body type."""
    face = font(size, bold, weight)
    result = []
    for paragraph in value.splitlines() or [""]:
        line = ""
        for char in paragraph:
            if line and face.getlength(line + char) > width:
                split = line.rfind(" ")
                if split > len(line) // 2:
                    result.append(line[:split])
                    line = line[split + 1 :] + char
                else:
                    result.append(line)
                    line = char
            else:
                line += char
        result.append(line.rstrip())
    return result


def label(draw, xy, text, size=28, color=INK, bold=False, weight=None, anchor="la"):
    draw.text(xy, text, font=font(size, bold, weight), fill=color, anchor=anchor)


def number(draw, xy, value, size, color=INK, anchor="la"):
    draw.text(xy, str(value), font=font(size, weight="num"), fill=color, anchor=anchor)


def eyebrow(draw, xy, text, color=SECONDARY, anchor="l"):
    """Small uppercase label with tracking; anchor l / m / r on the x position."""
    face, value, tracking = font(21, weight="semibold"), clean(text).upper(), 2.5
    total = sum(face.getlength(c) for c in value) + tracking * max(0, len(value) - 1)
    x, y = xy
    x -= {"l": 0, "m": total / 2, "r": total}[anchor]
    for char in value:
        draw.text((x, y), char, font=face, fill=color)
        x += face.getlength(char) + tracking


def faceoff(draw, cx, cy, r):
    """Quiet signature: a centre-ice circle drawn in hairline."""
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=LINE, width=3)
    draw.ellipse((cx - 9, cy - 9, cx + 9, cy + 9), fill=LINE)


def hairline(draw, y, x0=PAD, x1=WIDTH - PAD):
    draw.line((x0, y, x1, y), fill=LINE, width=2)


def header(image, title, subtitle="FACEOFF", size=60) -> int:
    """Eyebrow + title; returns the y where content may start."""
    draw = ImageDraw.Draw(image)
    eyebrow(draw, (PAD, 64), subtitle)
    rows = wrap(clean(title), size, WIDTH - 2 * PAD, weight="bold")
    for i, line in enumerate(rows):
        label(draw, (PAD, 104 + i * (size + 12)), line, size, weight="bold")
    return 104 + len(rows) * (size + 12) + 28


def canvas(height: int) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    image = Image.new("RGB", (WIDTH, int(height)), BG)
    return image, ImageDraw.Draw(image)


# --- Seasonal dressing: the same screens, with decorations on top while an event runs ----------
THEME_OVERRIDE: str | None = None  # "" = never, "halloween" = always (previews and tests)


def theme(now: datetime | None = None) -> str | None:
    if THEME_OVERRIDE is not None:
        return THEME_OVERRIDE or None
    from hockey_bot.game import economy

    now = now or datetime.now(UTC)
    start = datetime.fromisoformat(economy.HW_START)
    end = datetime.fromisoformat(economy.HALLOWEEN_EVENT_END)
    return "halloween" if start <= now < end else None


@lru_cache(maxsize=4)
def _deco(name: str) -> Image.Image:
    with Image.open(FONTS / "halloween" / f"hw_{name}.png") as src:
        return src.convert("RGBA")


def dress(image: Image.Image) -> Image.Image:
    """Cobweb and bats in the top-right corner, fog, graves and pumpkins in a strip below."""
    ground, web, bats = _deco("ground"), _deco("web"), _deco("bats")
    strip = 150
    out = Image.new("RGBA", (image.width, image.height + strip), BG)
    out.paste(image.convert("RGBA"), (0, 0))
    out.alpha_composite(ground, (0, out.height - ground.height))
    # Web and bats sit behind the content: they only show on the bare page background.
    free = image.convert("L").point(lambda v: 255 if v <= 16 else 0)
    for layer, (x, y) in (
        (web, (out.width - web.width, 0)),
        (bats, (out.width - web.width - bats.width + 150, 6)),
    ):
        layer = layer.copy()
        alpha = layer.getchannel("A")
        hole = free.crop((x, y, x + layer.width, y + layer.height))
        layer.putalpha(ImageChops.multiply(alpha, hole))
        out.alpha_composite(layer, (x, y))
    draw = ImageDraw.Draw(out)
    eyebrow(draw, (PAD, out.height - 58), "Хэллоуин в FACEOFF", color="#7dff9b")
    image.close()
    return out.convert("RGB")


def encode(image: Image.Image, themed: bool = True) -> bytes:
    if themed and theme() == "halloween":
        image = dress(image)
    try:
        with BytesIO() as stream:
            # 4:2:0 and no optimize pass: ~35 % smaller uploads, 3x faster encode; the
            # monochrome UI has no chroma detail to lose.
            image.save(stream, format="JPEG", quality=86, subsampling=2)
            return stream.getvalue()
    finally:
        image.close()


def _lines(text: str) -> list[str]:
    return [clean(line) for line in plain(text).splitlines()]


def _find(lines: list[str], pattern: str) -> re.Match | None:
    for line in lines:
        found = re.search(pattern, line)
        if found:
            return found
    return None


# --- generic ----------------------------------------------------------------------------------


def render_list(text: str, subtitle: str = "FACEOFF") -> bytes:
    lines = _lines(text)
    title = lines[0] if lines and lines[0] else "FACEOFF"
    rows: list[tuple[str, list[str]]] = []
    for line in lines[1:]:
        if not line:
            rows.append(("gap", []))
            continue
        bullet = line.startswith("•")
        rows.append(
            ("bullet" if bullet else "line", wrap(line.lstrip("• "), 30, WIDTH - 2 * PAD - 36))
        )
    probe = Image.new("RGB", (WIDTH, 10))
    y = header(probe, title, subtitle)
    probe.close()
    height = y + sum(24 if kind == "gap" else len(r) * 42 + 18 for kind, r in rows) + PAD
    image, draw = canvas(max(480, height))
    y = header(image, title, subtitle)
    for kind, rows_ in rows:
        if kind == "gap":
            y += 24
            continue
        x = PAD + (36 if kind == "bullet" else 0)
        if kind == "bullet":
            draw.ellipse((PAD + 6, y + 15, PAD + 16, y + 25), fill=SECONDARY)
        for i, row in enumerate(rows_):
            label(draw, (x, y + i * 42), row, 30)
        y += len(rows_) * 42 + 18
    return encode(image)


def render_summary(text: str, kind: str = "summary") -> bytes:
    screen = SCREENS.get(kind)
    if screen is not None:
        try:
            return screen(text)
        except (AttributeError, IndexError, KeyError, ValueError):
            log.warning("cover layout fell back to list", extra={"screen": kind})
    return render_list(text)


# --- menu, welcome, challenge -----------------------------------------------------------------


def render_menu(text: str) -> bytes:
    lines = _lines(text)
    info = next(line for line in lines if " · очки " in line)
    parts = info.split(" · ")
    name, side = " · ".join(parts[:-3]), parts[-3]
    rating = re.search(r"\d+", parts[-2]).group()
    coins = re.search(r"\d+", parts[-1]).group()
    image, draw = canvas(720)
    faceoff(draw, WIDTH - 90, 150, 230)
    eyebrow(draw, (PAD, 64), "FACEOFF")
    rows = wrap(name, 68, WIDTH - 2 * PAD - 120, weight="bold")[:2]
    for i, row in enumerate(rows):
        label(draw, (PAD, 112 + i * 80), row, 68, weight="bold")
    label(draw, (PAD, 112 + len(rows) * 80 + 6), f"Сторона · {side}", 30, SECONDARY)
    hairline(draw, 440)
    half = (WIDTH - 2 * PAD) // 2
    for i, (title, value) in enumerate((("Очки карт", rating), ("Монеты", coins))):
        x = PAD + i * half + (40 if i else 0)
        eyebrow(draw, (x, 486), title)
        number(draw, (x, 530), value, 92)
    draw.line((PAD + half, 476, PAD + half, 650), fill=LINE, width=2)
    return encode(image)


def render_launch(text: str) -> bytes:
    lines = _lines(text)
    left = _find(lines, r"^До старта: (\d+) ч (\d+) мин")
    image, draw = canvas(900)
    faceoff(draw, WIDTH - 90, 150, 230)
    eyebrow(draw, (PAD, 64), "FACEOFF")
    label(draw, (PAD, 112), "Скоро старт", 68, weight="bold")
    label(draw, (PAD, 200), "5 октября · 00:00 МСК", 32, SECONDARY)
    hairline(draw, 300)
    eyebrow(draw, (PAD, 350), "До старта")
    hours, minutes = (left.group(1), left.group(2)) if left else ("0", "00")
    for i, (value, unit) in enumerate(((hours, "часов"), (minutes, "минут"))):
        x = PAD + i * (WIDTH - 2 * PAD) // 2
        number(draw, (x, 400), value.zfill(2), 200)
        label(draw, (x + 6, 640), unit, 30, SECONDARY)
    hairline(draw, 720)
    label(draw, (PAD, 770), "Бот пришлёт сообщение в момент старта", 30, SECONDARY)
    return encode(image)


def render_welcome(text: str) -> bytes:
    image, draw = canvas(820)
    faceoff(draw, WIDTH - 90, 150, 230)
    eyebrow(draw, (PAD, 64), "FACEOFF")
    for i, row in enumerate(("Соберите звено.", "Играйте за 2 минуты.")):
        label(draw, (PAD, 112 + i * 80), row, 68, weight="bold")
    label(draw, (PAD, 290), "6 карточек и 300 монет на старт", 30, SECONDARY)
    top, bottom = 400, 690
    draw.rounded_rectangle((PAD, top, WIDTH - PAD, bottom), 28, outline=LINE, width=2)
    draw.line((WIDTH // 2, top + 30, WIDTH // 2, bottom - 30), fill=LINE, width=2)
    for i, (league, full) in enumerate(
        (("НХЛ", "Национальная лига"), ("КХЛ", "Континентальная лига"))
    ):
        cx = PAD + (WIDTH - 2 * PAD) * (1 + 2 * i) // 4
        label(draw, (cx, top + 120), league, 104, weight="bold", anchor="mm")
        label(draw, (cx, top + 222), full, 26, SECONDARY, anchor="mm")
    label(draw, (WIDTH // 2, 750), "Сторону выбирают один раз", 26, SECONDARY, anchor="mm")
    return encode(image)


def render_challenge(text: str) -> bytes:
    lines = _lines(text)
    name = lines[0].replace(" вызывает вас на товарищеский матч.", "")
    image, draw = canvas(640)
    faceoff(draw, WIDTH - 90, 150, 230)
    eyebrow(draw, (PAD, 64), "Товарищеский матч")
    rows = wrap(name, 72, WIDTH - 2 * PAD - 120, weight="bold")[:2]
    for i, row in enumerate(rows):
        label(draw, (PAD, 112 + i * 84), row, 72, weight="bold")
    y = 112 + len(rows) * 84 + 8
    label(draw, (PAD, y), "вызывает вас на матч", 40, SECONDARY)
    hairline(draw, 520)
    label(draw, (PAD, 556), "2 минуты · очки карт не меняются", 28, SECONDARY)
    return encode(image)


# --- profile, leaderboard, history ------------------------------------------------------------


def render_profile(text: str) -> bytes:
    lines = _lines(text)
    name = lines[0]
    side = _find(lines, r"^Сторона: (.+)$").group(1)
    rating = _find(lines, r"^Очки карт: (\d+)")
    place = _find(lines, r"место #(\d+)")
    games = _find(lines, r"^Матчи: (\d+) · В: (\d+) · ПОТ: (\d+) · П: (\d+)")
    goals = _find(lines, r"^Шайбы: (\d+) – (\d+)")
    coins = _find(lines, r"^Монеты: (\d+)")
    owned = _find(lines, r"^Карточки: (\d+) · Неоткрытые паки: (\d+)")
    image, draw = canvas(1000)
    faceoff(draw, WIDTH - 90, 150, 230)
    member = any(line.startswith("FACEOFF+: активна") for line in lines)
    eyebrow(draw, (PAD, 64), f"Профиль · {side}" + (" · FACEOFF+" if member else ""))
    rows = wrap(name, 68, WIDTH - 2 * PAD - 120, weight="bold")[:2]
    for i, row in enumerate(rows):
        label(draw, (PAD, 112 + i * 80), row, 68, weight="bold")
    tiles = [
        ("Очки карт", rating.group(1), f"место #{place.group(1)}" if place else "без места"),
        (
            "Матчи",
            games.group(1),
            f"{games.group(2)} В · {games.group(3)} ПОТ · {games.group(4)} П",
        ),
        ("Шайбы", f"{goals.group(1)}–{goals.group(2)}", "забито – пропущено"),
        ("Монеты", coins.group(1), "на паки"),
    ]
    half = (WIDTH - 2 * PAD) // 2
    top = 330
    for i, (title, value, note) in enumerate(tiles):
        col, row = i % 2, i // 2
        x = PAD + col * (half + 40) - (0 if col == 0 else 40) + (40 if col else 0)
        y = top + row * 270
        if col == 0:
            hairline(draw, y)
        eyebrow(draw, (x, y + 40), title)
        number(draw, (x, y + 86), value, 76)
        label(draw, (x, y + 192), note, 26, SECONDARY)
    draw.line((PAD + half, top + 30, PAD + half, top + 510), fill=LINE, width=2)
    hairline(draw, top + 540)
    if owned:
        label(
            draw,
            (PAD, top + 580),
            f"Карточки · {owned.group(1)}    Неоткрытые паки · {owned.group(2)}",
            28,
            SECONDARY,
        )
    return encode(image)


_TOP_ROW = re.compile(r"^(\d+)\. (.*) \(([^()]*)\) — (\d+) · (\d+) побед( ← вы)?$")


def render_top(text: str) -> bytes:
    lines = _lines(text)
    rows = [m for m in (_TOP_ROW.match(line) for line in lines) if m]
    if not rows:
        return render_list(text)
    footer = _find(lines, r"^Ваше место: #(\d+) · очки (\d+)")
    row_h = 104
    image, draw = canvas(250 + len(rows) * row_h + (110 if footer else 0) + 40)
    title = clean(lines[0]) if lines else "Таблица лидеров"
    y = header(image, title, "Рейтинги")
    for m in rows:
        rank, name, side, rating, wins, you = m.groups()
        if you:
            draw.rounded_rectangle(
                (PAD - 24, y + 6, WIDTH - PAD + 24, y + row_h - 6), 20, fill=SURFACE
            )
        number(draw, (PAD, y + row_h // 2), rank, 34, INK if int(rank) <= 3 else SECONDARY, "lm")
        name_row = wrap(name, 34, 560, weight="medium")[0]
        label(draw, (PAD + 92, y + 22), name_row + (" · вы" if you else ""), 34, weight="medium")
        label(draw, (PAD + 92, y + 64), f"{side} · {wins} побед", 24, SECONDARY)
        number(draw, (WIDTH - PAD, y + row_h // 2), rating, 40, anchor="rm")
        if not you:
            hairline(draw, y + row_h)
        y += row_h
    if footer:
        label(
            draw,
            (PAD, y + 50),
            f"Ваше место #{footer.group(1)} · очки {footer.group(2)}",
            28,
            SECONDARY,
        )
    return encode(image)


_HISTORY_ROW = re.compile(
    r"^#(\d+) · (Победа|Поражение) (\d+):(\d+)( ОТ| Б)? · vs (.*?) · (товарищ\.|[+-]\d+)$"
)
_CANCELLED_ROW = re.compile(r"^#(\d+) · vs (.*) · отменён$")


def render_history(text: str) -> bytes:
    lines = _lines(text)
    rows = [line for line in lines if _HISTORY_ROW.match(line) or _CANCELLED_ROW.match(line)]
    if not rows:
        return render_list(text)
    row_h = 112
    image, draw = canvas(250 + len(rows) * row_h + 40)
    y = header(image, "История", "Последние матчи")
    for line in rows:
        cy = y + row_h // 2
        m = _HISTORY_ROW.match(line)
        if m:
            _, result, mine, theirs, extra, opponent, delta = m.groups()
            won = result == "Победа"
            box = (PAD, cy - 28, PAD + 56, cy + 28)
            if won:
                draw.ellipse(box, fill=INK)
            else:
                draw.ellipse(box, outline=STRONG_LINE, width=3)
            label(
                draw,
                (PAD + 28, cy),
                "В" if won else "П",
                26,
                BG if won else SECONDARY,
                weight="semibold",
                anchor="mm",
            )
            number(draw, (PAD + 92, cy), f"{mine}:{theirs}", 40, anchor="lm")
            if extra:
                after = PAD + 92 + font(40, weight="num").getlength(f"{mine}:{theirs}") + 14
                label(
                    draw, (after, cy), extra.strip(), 24, SECONDARY, weight="semibold", anchor="lm"
                )
            label(draw, (PAD + 320, cy), "vs " + wrap(opponent, 32, 380)[0], 32, anchor="lm")
            friendly = delta.startswith("товарищ")
            label(
                draw,
                (WIDTH - PAD, cy),
                "товарищ." if friendly else delta,
                26 if friendly else 32,
                SECONDARY if friendly or delta.startswith("-") else INK,
                weight="semibold",
                anchor="rm",
            )
        else:
            m = _CANCELLED_ROW.match(line)
            draw.ellipse((PAD, cy - 28, PAD + 56, cy + 28), outline=LINE, width=3)
            label(draw, (PAD + 28, cy), "—", 26, SECONDARY, anchor="mm")
            label(
                draw,
                (PAD + 92, cy),
                f"vs {wrap(m.group(2), 32, 560)[0]} · отменён",
                32,
                SECONDARY,
                anchor="lm",
            )
        hairline(draw, y + row_h)
        y += row_h
    return encode(image)


# --- event, rules, packs ----------------------------------------------------------------------


def _check(draw, x, y, done):
    box = (x, y, x + 40, y + 40)
    if done:
        draw.rounded_rectangle(box, 10, fill=INK)
        draw.line((x + 10, y + 21, x + 17, y + 28, x + 30, y + 13), fill=BG, width=4, joint="curve")
    else:
        draw.rounded_rectangle(box, 10, outline=STRONG_LINE, width=3)


def render_event(text: str) -> bytes:
    lines = _lines(text)
    title = lines[0]
    left = _find(lines, r"^До конца: (.+)$")
    score = _find(lines, r"^НХЛ (\d+) .* (\d+) КХЛ")
    mine = _find(lines, r"^Ваш вклад \((.*?)\): (\d+)")
    tasks = []
    for line in lines:
        m = re.match(r"^(Выполнено ·|—) (.*) — (\d+)/(\d+) · (.*)$", line)
        if m:
            tasks.append((m.group(1) != "—", m.group(2), f"{m.group(3)}/{m.group(4)}", m.group(5)))
    nhl, khl = int(score.group(1)), int(score.group(2))
    probe = Image.new("RGB", (WIDTH, 10))
    top = header(probe, title, "Событие" + (f" · до конца {left.group(1)}" if left else ""))
    probe.close()
    image, draw = canvas(top + 330 + len(tasks) * 112 + PAD)
    y = header(image, title, "Событие" + (f" · до конца {left.group(1)}" if left else ""))
    eyebrow(draw, (PAD, y + 10), "НХЛ")
    eyebrow(draw, (WIDTH - PAD, y + 10), "КХЛ", anchor="r")
    number(draw, (PAD, y + 48), nhl, 84)
    number(draw, (WIDTH - PAD, y + 48), khl, 84, anchor="ra")
    bar_y, span = y + 170, WIDTH - 2 * PAD
    split = PAD + round(span * nhl / max(1, nhl + khl))
    draw.rounded_rectangle((PAD, bar_y, WIDTH - PAD, bar_y + 12), 6, fill=STRONG_LINE)
    if nhl:
        draw.rounded_rectangle((PAD, bar_y, max(PAD + 12, split), bar_y + 12), 6, fill=INK)
    if mine:
        label(
            draw,
            (PAD, bar_y + 40),
            f"Ваш вклад за {mine.group(1)} · {mine.group(2)} очк.",
            28,
            SECONDARY,
        )
    y = bar_y + 120
    if tasks:
        eyebrow(draw, (PAD, y), "Личные задания")
        y += 44
    for done, task, progress, reward in tasks:
        hairline(draw, y)
        _check(draw, PAD, y + 28, done)
        label(
            draw,
            (PAD + 64, y + 22),
            wrap(task, 30, 640, weight="medium")[0],
            30,
            INK if not done else SECONDARY,
            weight="medium",
        )
        label(draw, (PAD + 64, y + 64), reward, 24, SECONDARY)
        number(draw, (WIDTH - PAD, y + 48), progress, 30, SECONDARY if done else INK, anchor="rm")
        y += 112
    return encode(image)


def _arrow(draw, start, end, inset=0):
    (x0, y0), (x1, y1) = start, end
    length = max(1.0, ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5)
    ux, uy = (x1 - x0) / length, (y1 - y0) / length
    a = (x0 + ux * inset, y0 + uy * inset)
    b = (x1 - ux * inset, y1 - uy * inset)
    draw.line((*a, *b), fill=SECONDARY, width=3)
    px, py = -uy, ux
    draw.polygon(
        [
            b,
            (b[0] - ux * 20 + px * 10, b[1] - uy * 20 + py * 10),
            (b[0] - ux * 20 - px * 10, b[1] - uy * 20 - py * 10),
        ],
        fill=SECONDARY,
    )


def render_help(text: str) -> bytes:
    image, draw = canvas(1120)
    y = header(image, "Как играть", "Правила")
    eyebrow(draw, (PAD, y), "Тактики: кто кого бьёт")
    nodes = {
        "Давление": (WIDTH // 2, y + 120),
        "Баланс": (WIDTH - PAD - 170, y + 400),
        "Оборона": (PAD + 170, y + 400),
    }
    for a, b in (("Давление", "Баланс"), ("Баланс", "Оборона"), ("Оборона", "Давление")):
        _arrow(draw, nodes[a], nodes[b], inset=110)
    for name, (cx, cy) in nodes.items():
        w = font(34, weight="semibold").getlength(name) / 2 + 40
        draw.rounded_rectangle(
            (cx - w, cy - 42, cx + w, cy + 42), 42, fill=SURFACE, outline=LINE, width=2
        )
        label(draw, (cx, cy), name, 34, weight="semibold", anchor="mm")
    y += 520
    facts = (
        ("Звено", "6 карточек: 3 нападающих, 2 защитника, вратарь"),
        ("Матч", "4 отрезка по 30 секунд, тактика выбирается тайно"),
        ("Ничья", "овертайм 3 на 3, затем буллиты"),
    )
    for title, value in facts:
        hairline(draw, y)
        eyebrow(draw, (PAD, y + 34), title)
        label(draw, (PAD + 190, y + 28), value, 28)
        y += 100
    return encode(image)


def render_packs(text: str) -> bytes:
    lines = _lines(text)
    count = _find(lines, r"Неоткрытых паков: (\d+)")
    coins = _find(lines, r"Баланс: (\d+)")
    single = _find(lines, r"Одна карточка — (\d+)")
    pack = _find(lines, r"пак из 3 карточек — (\d+)")
    pity = _find(lines, r"Каждая (\d+)-я карточка")
    unopened = int(count.group(1)) if count else 0
    image, draw = canvas(700)
    eyebrow(draw, (PAD, 64), "Паки")
    # A stack of three card backs.
    for i in range(3):
        x, y = PAD + 40 + i * 34, 150 + (2 - i) * 26
        draw.rounded_rectangle(
            (x, y, x + 250, y + 350),
            22,
            fill=SURFACE,
            outline=STRONG_LINE if i == 2 else LINE,
            width=2,
        )
    faceoff(draw, PAD + 40 + 68 + 125, 150 + 175, 70)
    x = PAD + 420
    number(draw, (x, 150), unopened, 120)
    label(draw, (x, 300), "неоткрытых паков" if unopened else "неоткрытых паков нет", 32, SECONDARY)
    hairline(draw, 380, x)
    offers = []
    if single:
        offers.append(("1 карточка", single.group(1)))
    if pack:
        offers.append(("3 карточки", pack.group(1)))
    for i, (name, price) in enumerate(offers or [("Стандартный пак", "")]):
        label(draw, (x, 410 + i * 52), name, 32, weight="semibold")
        if price:
            label(draw, (WIDTH - PAD, 410 + i * 52), f"{price} монет", 28, SECONDARY, anchor="ra")
    if pity:
        label(draw, (x, 520), f"каждая {pity.group(1)}-я — гарантия 70+", 24, SECONDARY)
    if coins:
        hairline(draw, 560)
        label(draw, (PAD, 600), f"Баланс · {coins.group(1)} монет", 28, SECONDARY)
    return encode(image)


def render_community(total: int, headline: str, until: str) -> bytes:
    """Community event card in the same kit as every other screen (no accent colour)."""
    from hockey_bot.game import community, economy

    goal = community.GOAL
    reached = community.reached(total)
    steps = economy.COMMUNITY_STEPS
    image, draw = canvas(620 + len(steps) * 96 + 40)
    faceoff(draw, WIDTH - 90, 150, 230)
    eyebrow(draw, (PAD, 64), f"Ивент чата · по {until}")
    label(draw, (PAD, 104), headline, 60, weight="bold")
    number(draw, (PAD, 210), f"{min(total, goal):,}".replace(",", " "), 120)
    label(draw, (PAD, 350), f"из {goal:,} сообщений в @nhl_card".replace(",", " "), 30, SECONDARY)
    hairline(draw, 420)
    eyebrow(draw, (PAD, 456), "Шкала")
    x0, x1 = PAD, WIDTH - PAD
    draw.rounded_rectangle((x0, 506, x1, 516), 5, fill=LINE)
    frac = min(1.0, total / goal) if goal else 1.0
    if frac > 0:
        draw.rounded_rectangle((x0, 506, x0 + max(10, (x1 - x0) * frac), 516), 5, fill=INK)
    for need, _ in steps[:-1]:
        tx = x0 + (x1 - x0) * need / goal
        draw.rectangle((tx - 2, 500, tx + 2, 522), fill=BG)
    y = 560
    for i, (need, rewards) in enumerate(steps):
        hairline(draw, y)
        done = i in reached
        _check(draw, PAD, y + 26, done)
        color = INK if done else SECONDARY
        label(draw, (PAD + 64, y + 14), f"{need:,}".replace(",", " "), 32, color, weight="bold")
        label(draw, (PAD + 64, y + 56), community.reward_text(rewards), 24, color)
        y += 96
    return encode(image)


def render_predict(text: str) -> bytes:
    lines = _lines(text)
    until = _find(lines, r"до (\d\d\.\d\d)")
    head = _find(lines, r"Очки: (-?\d+) · уровень (\d+)/(\d+)")
    acc = _find(lines, r"^Верно (\d+) из (\d+) · ждут результата:? (\d+)")
    nxt = _find(lines, r"^Следующий уровень: (\d+) очков — (.+)$")
    end = until.group(1) if until else ""
    points, level, total = int(head.group(1)), int(head.group(2)), int(head.group(3))
    image, draw = canvas(760)
    faceoff(draw, WIDTH - 90, 150, 230)
    eyebrow(draw, (PAD, 64), f"Prediction Pass · до {end}")
    label(draw, (PAD, 104), "Прогнозы", 60, weight="bold")
    number(draw, (PAD, 210), points, 120)
    note = "очков"
    if acc:
        note += f" · верно {acc.group(1)} из {acc.group(2)} · ждут результата {acc.group(3)}"
    label(draw, (PAD, 350), note, 30, SECONDARY)
    hairline(draw, 420)
    eyebrow(draw, (PAD, 456), "Уровни")
    gap = 14
    w = (WIDTH - 2 * PAD - (total - 1) * gap) / total
    from hockey_bot.game.economy import PASS_LEVELS

    for i in range(total):
        x0 = PAD + i * (w + gap)
        draw.rounded_rectangle((x0, 506, x0 + w, 516), 5, fill=INK if i < level else LINE)
        need = PASS_LEVELS[i][0] if i < len(PASS_LEVELS) else ""
        label(draw, (x0, 538), f"{need}", 26, INK if i < level else SECONDARY, weight="medium")
    if nxt:
        hairline(draw, 610)
        label(draw, (PAD, 646), f"Дальше: {nxt.group(1)} очков — {nxt.group(2)}", 30)
    else:
        hairline(draw, 610)
        label(draw, (PAD, 646), "Все уровни сезона открыты", 30)
    return encode(image)


_QUEST_ROW = re.compile(r"^(Выполнено ·|—) (.*) — (\d+)/(\d+) · (.*)$")


def render_quests(text: str) -> bytes:
    lines = _lines(text)
    sections: list[tuple[str, str, list]] = []
    for line in lines[1:]:
        row = _QUEST_ROW.match(line)
        if row:
            if sections:
                sections[-1][2].append(row.groups())
        elif line and not line.startswith("Квесты дают"):
            name, _, timer = line.partition(" · обновятся через ")
            sections.append((name, timer, []))
    sections = [s for s in sections if s[2]]
    if not sections:
        return render_list(text)
    height = 200 + sum(80 + len(rows) * 108 for _, _, rows in sections) + 40
    image, draw = canvas(height)
    y = header(image, "Квесты", "Опыт FACEOFF Pass и монеты")
    for name, timer, rows in sections:
        eyebrow(draw, (PAD, y + 20), name)
        if timer:
            label(draw, (WIDTH - PAD, y + 14), timer, 24, SECONDARY, anchor="ra")
        y += 64
        for done, title, have, need, reward in rows:
            hairline(draw, y)
            _check(draw, PAD, y + 24, done != "—")
            label(
                draw,
                (PAD + 64, y + 16),
                wrap(title, 30, 620, weight="medium")[0],
                30,
                SECONDARY if done != "—" else INK,
                weight="medium",
            )
            label(draw, (PAD + 64, y + 58), reward, 24, SECONDARY)
            label(
                draw,
                (WIDTH - PAD, y + 20),
                f"{have}/{need}",
                28,
                INK if done == "—" else SECONDARY,
                weight="semibold",
                anchor="ra",
            )
            x0, x1 = WIDTH - PAD - 160, WIDTH - PAD
            draw.rounded_rectangle((x0, y + 68, x1, y + 74), 3, fill=LINE)
            share = min(1, int(have) / max(1, int(need)))
            draw.rounded_rectangle(
                (x0, y + 68, x0 + max(6, (x1 - x0) * share), y + 74), 3, fill=INK
            )
            y += 108
        y += 16
    return encode(image)


def _lock(draw, x, y, color=SECONDARY):
    draw.rounded_rectangle((x, y + 10, x + 22, y + 28), 4, fill=color)
    draw.arc((x + 3, y, x + 19, y + 18), 180, 360, fill=color, width=3)


CLAIM_GREEN = "#30d158"


def _claim_pill(draw, lines, y: int = 200) -> None:
    """«Награды ждут: N»: a green pill in the top-right corner of the screen."""
    waiting = _find(lines, r"^Награды ждут: (\d+)")
    if not waiting:
        return
    text = f"Забрать · {waiting.group(1)}"
    face = font(30, weight="semibold")
    w = face.getlength(text) + 56
    box = (WIDTH - PAD - w, y, WIDTH - PAD, y + 60)
    draw.rounded_rectangle(box, 30, fill=CLAIM_GREEN)
    draw.text((box[0] + w / 2, y + 30), text, font=face, fill=BG, anchor="mm")


def render_pass(text: str) -> bytes:
    lines = _lines(text)
    head = _find(lines, r"«(.+)»")
    info = _find(lines, r"^До (\d\d\.\d\d) · уровень (\d+)/(\d+) · (\d+)/(\d+) опыта")
    if head is None or info is None:
        return render_list(text, "FACEOFF Pass")
    member = any(line.startswith("FACEOFF Pass+ активен") for line in lines)
    rows = [m.groups() for m in (re.match(r"^(\d+) · (.+) \| (.+)$", line) for line in lines) if m]
    end, level, top, have, need = info.groups()
    image, draw = canvas(1080)
    eyebrow(draw, (PAD, 64), f"FACEOFF Pass · Сезон 1 · до {end}")
    label(draw, (PAD, 104), head.group(1), 60, weight="bold")
    number(draw, (PAD, 200), level, 120)
    label(
        draw,
        (PAD + font(120, weight="num").getlength(level) + 20, 290),
        f"/ {top}",
        34,
        SECONDARY,
    )
    label(draw, (WIDTH - PAD, 290), f"{have} / {need} опыта", 28, SECONDARY, anchor="ra")
    _claim_pill(draw, lines)
    bar_y = 350
    draw.rounded_rectangle((PAD, bar_y, WIDTH - PAD, bar_y + 10), 5, fill=LINE)
    share = int(have) / max(1, int(need))
    draw.rounded_rectangle(
        (PAD, bar_y, PAD + max(10, (WIDTH - 2 * PAD) * share), bar_y + 10), 5, fill=INK
    )
    y = 420
    col2 = WIDTH // 2 + 20
    eyebrow(draw, (PAD + 90, y), "Бесплатно")
    eyebrow(draw, (col2, y), "FACEOFF Pass+")
    if not member:
        _lock(draw, col2 + 150, y - 6)
    y += 44
    for lvl, free, plus in rows[:5]:
        hairline(draw, y)
        number(draw, (PAD, y + 50), lvl, 34, SECONDARY, "lm")
        label(draw, (PAD + 90, y + 50), free, 28, anchor="lm")
        label(draw, (col2, y + 50), plus, 28, INK if member else SECONDARY, anchor="lm")
        y += 100
    hairline(draw, y)
    label(
        draw,
        (PAD, y + 40),
        "Карты «Первый лёд»: 1 бесплатно · 3 в FACEOFF Pass+",
        28,
        SECONDARY,
    )
    return encode(image)


def render_plus(text: str) -> bytes:
    lines = _lines(text)
    active = _find(lines, r"^Активна до (\d\d\.\d\d)")
    price = _find(lines, r"^(\d+) ₽ в месяц")
    perks = [line[2:] for line in lines if line.startswith("• ")]
    image, draw = canvas(260 + len(perks) * 64 + 220)
    faceoff(draw, WIDTH - 90, 150, 230)
    eyebrow(draw, (PAD, 64), "Подписка")
    number(draw, (PAD, 104), "FACEOFF+", 110)
    sub = (
        f"активна до {active.group(1)}"
        if active
        else f"{price.group(1)} ₽ в месяц"
        if price
        else ""
    )
    label(draw, (PAD, 236), sub, 32, SECONDARY)
    y = 310
    for perk in perks:
        draw.line(
            (PAD, y + 22, PAD + 9, y + 31, PAD + 26, y + 12), fill=INK, width=4, joint="curve"
        )
        label(draw, (PAD + 52, y + 22), wrap(perk, 28, WIDTH - 2 * PAD - 52)[0], 28, anchor="lm")
        y += 64
    if not active:
        y += 30
        draw.rounded_rectangle((PAD, y, WIDTH - PAD, y + 76), 38, outline=STRONG_LINE, width=2)
        label(
            draw,
            (WIDTH // 2, y + 38),
            "Доступно позже",
            30,
            SECONDARY,
            weight="semibold",
            anchor="mm",
        )
    return encode(image)


# --- match ------------------------------------------------------------------------------------


def _team(value: str) -> tuple[str, str]:
    m = re.match(r"^(.*) \(([^()]*)\)$", value.strip())
    return (m.group(1), m.group(2)) if m else (value.strip(), "")


def _bars(draw, x, y, filled, total=5, anchor="l"):
    w, gap = 26, 6
    span = total * w + (total - 1) * gap
    x0 = x - span if anchor == "r" else x
    for i in range(total):
        fill = INK if i < filled else LINE
        draw.rounded_rectangle(
            (x0 + i * (w + gap), y - 5, x0 + i * (w + gap) + w, y + 5), 3, fill=fill
        )


def render_match(text: str) -> bytes:
    lines = _lines(text)
    title = lines[0]
    score = re.match(r"^(.*?)  (\d+) : (\d+)  (.*)$", lines[1] if len(lines) > 1 else "")
    if score is None:
        return render_list(text)
    left, home, away, right = score.groups()
    teams = [_team(left), _team(right)]
    names = [wrap(t[0], 34, 330, weight="semibold") for t in teams]
    stats = []
    shots = _find(lines, r"^Броски: (\d+) – (\d+) · Большинство: (\S+) – (\S+)")
    if shots:
        stats += [
            ("Броски", shots.group(1), shots.group(2)),
            ("Большинство", shots.group(3), shots.group(4)),
        ]
    power = _find(lines, r"^Сила звена: (\S+) – (\S+)")
    if power:
        stats.append(("Сила звена", power.group(1), power.group(2)))
    tired = _find(lines, r"^Усталость: вы (\S+) · соперник (\S+)")
    events, status, mode = [], [], None
    for line in lines[2:]:
        if line == "События":
            mode = "events"
        elif not line:
            mode = "status" if mode == "events" or mode is None else mode
        elif mode == "events":
            events.append(line)
        elif mode == "status" and not line.startswith(("Броски", "Усталость", "Сила звена")):
            status.append(line)
    segment = _find(status, r"Отрезок (\d)/(\d)")
    overtime = _find(status, r"^Овертайм")
    finished = bool(_find(status, r"^(Победа|Поражение)"))

    names_h = max(map(len, names)) * 44
    height = 120 + max(170, names_h + 50) + 90 + (len(stats) + bool(tired)) * 76
    height += (70 + len(events) * 52) if events else 0
    status_rows = [
        wrap(line, 30 if i else 34, WIDTH - 2 * PAD - 64) for i, line in enumerate(status)
    ]
    height += (sum(len(r) for r in status_rows) * 46 + 80) if status else 0
    image, draw = canvas(height + 40)
    eyebrow(draw, (PAD, 64), title)

    top = 120
    for i, (rows, (_, side)) in enumerate(zip(names, teams, strict=True)):
        x, anchor = (PAD, "la") if i == 0 else (WIDTH - PAD, "ra")
        for j, row in enumerate(rows):
            label(draw, (x, top + j * 44), row, 34, weight="semibold", anchor=anchor)
        if side:
            label(draw, (x, top + len(rows) * 44 + 6), side, 24, SECONDARY, anchor=anchor)
    number(draw, (WIDTH // 2, top + 64), f"{home}:{away}", 128, anchor="mm")
    y = top + max(170, names_h + 50)

    # Four regulation segments; current one in grey, finished ones in white.
    total = int(segment.group(2)) if segment else 4
    current = int(segment.group(1)) if segment else (total + 1 if (overtime or finished) else 0)
    gap = 12
    w = (WIDTH - 2 * PAD - (total - 1) * gap) / total
    for i in range(total):
        fill = INK if i + 1 < current or finished else (SECONDARY if i + 1 == current else LINE)
        x0 = PAD + i * (w + gap)
        draw.rounded_rectangle((x0, y, x0 + w, y + 8), 4, fill=fill)
    if overtime:
        label(draw, (WIDTH // 2, y + 40), "Овертайм 3 на 3", 24, SECONDARY, anchor="mm")
    y += 70

    for name, a, b in stats:
        number(draw, (PAD, y + 30), a, 30, anchor="lm")
        label(draw, (WIDTH // 2, y + 30), name, 26, SECONDARY, anchor="mm")
        number(draw, (WIDTH - PAD, y + 30), b, 30, anchor="rm")
        hairline(draw, y + 66)
        y += 76
    if tired:
        _bars(draw, PAD, y + 30, tired.group(1).count("▰"))
        label(draw, (WIDTH // 2, y + 30), "Усталость", 26, SECONDARY, anchor="mm")
        _bars(draw, WIDTH - PAD, y + 30, tired.group(2).count("▰"), anchor="r")
        hairline(draw, y + 66)
        y += 76

    if events:
        eyebrow(draw, (PAD, y + 28), "События")
        y += 70
        for line in events:
            clock = re.match(r"^(\d\d:\d\d) (.*)$", line)
            when, what = (clock.group(1), clock.group(2)) if clock else ("", line)
            label(draw, (PAD, y), when, 26, SECONDARY, weight="medium")
            goal = what.startswith("Гол")
            label(
                draw,
                (PAD + 110, y),
                wrap(what, 28, WIDTH - 2 * PAD - 110)[0],
                28,
                weight="medium" if goal else "regular",
            )
            y += 52

    if status:
        y += 20
        box_h = sum(len(r) for r in status_rows) * 46 + 48
        draw.rounded_rectangle((PAD - 24, y, WIDTH - PAD + 24, y + box_h), 24, fill=SURFACE)
        ty = y + 26
        for i, rows in enumerate(status_rows):
            for row in rows:
                label(
                    draw,
                    (PAD + 8, ty),
                    row,
                    34 if i == 0 else 28,
                    INK if i == 0 else SECONDARY,
                    weight="semibold" if i == 0 else "regular",
                )
                ty += 46
    return encode(image)


# --- cards ------------------------------------------------------------------------------------


def card_tile(card, width: int, height: int) -> Image.Image:
    name = asset_name(card.template_id, card.level)
    path = project_root() / "data" / "render_cards" / name
    if not path.is_file():  # season collections ship their images in the repository
        path = project_root() / "data" / "season_cards" / name
    try:
        with Image.open(path) as source:
            tile = ImageOps.pad(source.convert("RGB"), (width, height), color=BG)
        if getattr(card, "gear", ""):
            _wear(tile, card.gear)
        return tile
    except (OSError, ValueError):
        image = Image.new("RGB", (width, height), SURFACE)
        draw = ImageDraw.Draw(image)
        number(draw, (20, 22), card.ovr, 48)
        label(draw, (20, 90), card.position, 22, SECONDARY, weight="semibold")
        for i, line in enumerate(wrap(card.name, 24, width - 40)[:3]):
            label(draw, (20, 130 + i * 32), line, 24, weight="medium")
        label(draw, (20, height - 44), f"{card.league} · +{card.level}", 22, SECONDARY)
        return image


STAT_NAMES = {"SKT": "СКР", "SHT": "БРС", "PAS": "ПАС", "HND": "ДРБ", "DEF": "ЗАЩ", "PHY": "СИЛ"}


def _render_card(text: str, card) -> bytes:
    lines = _lines(text)
    image, draw = canvas(880)
    eyebrow(draw, (PAD, 64), getattr(card, "collection_name", "") or "Карточка")
    tile_w, tile_h = 400, 560
    with card_tile(card, tile_w, tile_h) as tile:
        image.paste(tile, (PAD, 120))
    x, width = PAD + tile_w + 56, WIDTH - PAD - (PAD + tile_w + 56)
    rows = wrap(card.name, 44, width, weight="bold")[:2]
    for i, row in enumerate(rows):
        label(draw, (x, 116 + i * 54), row, 44, weight="bold")
    y = 116 + len(rows) * 54 + 6
    club = getattr(card, "club_ru", "")
    label(draw, (x, y), f"{card.position} · {club}" if club else card.position, 26, SECONDARY)
    y += 70
    number(draw, (x, y), card.ovr, 72)
    label(
        draw,
        (x + font(72, weight="num").getlength(str(card.ovr)) + 18, y + 6),
        "OVR",
        24,
        SECONDARY,
        weight="semibold",
    )
    label(
        draw,
        (x + font(72, weight="num").getlength(str(card.ovr)) + 18, y + 38),
        f"уровень +{card.level} · очки {getattr(card, 'trophies', 0)}",
        24,
        SECONDARY,
    )
    y += 120
    for key, value in list(getattr(card, "stats", {}).items())[:6]:
        label(draw, (x, y), STAT_NAMES.get(key, key), 22, SECONDARY, weight="semibold", anchor="lm")
        bar_x0, bar_x1 = x + 76, x + width - 56
        draw.rounded_rectangle((bar_x0, y - 3, bar_x1, y + 3), 3, fill=LINE)
        draw.rounded_rectangle(
            (bar_x0, y - 3, bar_x0 + (bar_x1 - bar_x0) * min(99, value) / 99, y + 3), 3, fill=INK
        )
        label(draw, (x + width, y), str(value), 24, weight="medium", anchor="rm")
        y += 46
    xp = next(
        (
            re.match(r"^Опыт: (\d+) из (\d+) до \+(\d)", line)
            for line in lines
            if line.startswith("Опыт:")
        ),
        None,
    )
    if xp:
        have, need, nxt = int(xp.group(1)), int(xp.group(2)), xp.group(3)
        y += 14
        label(draw, (x, y), f"Опыт до +{nxt}", 22, SECONDARY, weight="semibold", anchor="lm")
        label(draw, (x + width, y), f"{min(have, need)} / {need}", 24, weight="medium", anchor="rm")
        y += 30
        draw.rounded_rectangle((x, y - 3, x + width, y + 3), 3, fill=LINE)
        draw.rounded_rectangle((x, y - 3, x + width * min(1, have / need), y + 3), 3, fill=INK)
    footer = next((line for line in lines if line.startswith("Продать")), None) or (
        "В составе" if "В составе" in lines else None
    )
    if footer:
        hairline(draw, 770)
        label(draw, (PAD, 800), footer, 28, SECONDARY)
    return encode(image)


def _render_lineup(text: str, cards: list) -> bytes:
    probe = Image.new("RGB", (WIDTH, 10))
    y = header(probe, "Состав", "Звено")
    probe.close()
    image, draw = canvas(y + 10 + 1450 + 150)
    y = header(image, "Состав", "Звено")
    tile_w, tile_h = 280, 392
    rink_top = y + 10
    draw.rounded_rectangle((28, rink_top, WIDTH - 28, rink_top + 1450), 170, outline=LINE, width=3)
    row_y = [rink_top + 90, rink_top + 90 + tile_h + 80, rink_top + 90 + 2 * (tile_h + 80)]
    for line_y in (row_y[1] - 40, row_y[2] - 40):
        draw.line((30, line_y, WIDTH - 30, line_y), fill=LINE, width=3)
    positions = [
        (60, row_y[0]),
        (400, row_y[0]),
        (740, row_y[0]),
        (230, row_y[1]),
        (570, row_y[1]),
        (400, row_y[2]),
    ]
    for (slot, card), (x, ty) in zip(cards, positions, strict=True):
        eyebrow(draw, (x + tile_w // 2, ty - 34), slot, anchor="m")
        if card is not None:
            with card_tile(card, tile_w, tile_h) as tile:
                image.paste(tile, (x, ty))
        else:
            draw.rounded_rectangle(
                (x, ty, x + tile_w, ty + tile_h), 22, fill=SURFACE, outline=LINE, width=2
            )
            cx, cy = x + tile_w // 2, ty + tile_h // 2
            draw.line((cx - 18, cy - 20, cx + 18, cy - 20), fill=SECONDARY, width=3)
            draw.line((cx, cy - 38, cx, cy - 2), fill=SECONDARY, width=3)
            label(draw, (cx, cy + 34), "Свободно", 26, SECONDARY, anchor="mm")
    strength = re.search(r"Сила звена: ([\d.,]+)", plain(text))
    base = rink_top + 1450 + 60
    if strength:
        label(draw, (PAD, base + 20), "Сила звена", 30, SECONDARY, anchor="lm")
        number(draw, (WIDTH - PAD, base + 20), strength.group(1), 52, anchor="rm")
    else:
        label(draw, (PAD, base + 20), "Состав неполный", 30, SECONDARY, anchor="lm")
    return encode(image)


def _friends_word(n: int) -> str:
    if n % 10 == 1 and n % 100 != 11:
        return f"{n} друг"
    if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14):
        return f"{n} друга"
    return f"{n} друзей"


def _render_referral(text: str, cards: list) -> bytes:
    lines = _lines(text)
    friends = _find(lines, r"^Друзей в игре: (\d+)")
    have = int(friends.group(1)) if friends else 0
    rows = [m.groups() for m in (re.match(r"^([✓·]) (\d+) — (.+)$", ln) for ln in lines) if m]
    top = max((int(n) for _, n, _ in rows), default=30)
    image, draw = canvas(1470)
    eyebrow(draw, (PAD, 64), "Реферальный пасс")
    label(draw, (PAD, 104), "Позови друзей", 60, weight="bold")
    number(draw, (PAD, 200), str(have), 120)
    label(
        draw,
        (PAD + font(120, weight="num").getlength(str(have)) + 20, 290),
        f"/ {top} друзей",
        34,
        SECONDARY,
    )
    bar_y = 350
    draw.rounded_rectangle((PAD, bar_y, WIDTH - PAD, bar_y + 10), 5, fill=LINE)
    draw.rounded_rectangle(
        (PAD, bar_y, PAD + max(10, (WIDTH - 2 * PAD) * min(1, have / top)), bar_y + 10),
        5,
        fill=INK,
    )
    tile_w, gap = 400, 60
    tile_h = round(tile_w * 1.4)
    x0 = (WIDTH - 2 * tile_w - gap) // 2
    for i, (card, need) in enumerate(zip(cards[:2], (10, top), strict=False)):
        x = x0 + i * (tile_w + gap)
        with card_tile(card, tile_w, tile_h) as tile:
            image.paste(tile, (x, 410))
        label(
            draw,
            (x + tile_w // 2, 410 + tile_h + 22),
            _friends_word(need),
            30,
            weight="bold",
            anchor="ma",
        )
        if i == 1:  # the final level also gives a month of FACEOFF+
            pill = "+ FACEOFF+ на 30 дней"
            w = font(28, weight="bold").getlength(pill) + 48
            cx, py = x + tile_w // 2, 410 + tile_h + 72
            draw.rounded_rectangle((cx - w / 2, py, cx + w / 2, py + 52), 26, fill=INK)
            label(draw, (cx, py + 26), pill, 28, BG, weight="bold", anchor="mm")
    y = 410 + tile_h + 160
    upcoming = [r for r in rows if r[0] == "·"][:3] or rows[-3:]
    for _mark, need, title in upcoming:
        hairline(draw, y)
        number(draw, (PAD, y + 45), need, 34, SECONDARY, "lm")
        label(draw, (PAD + 110, y + 45), clean(title)[:44], 28, anchor="lm")
        y += 90
    return encode(image)


def render_cards(text: str, cards: list, kind: str) -> bytes:
    if kind == "referral":
        return _render_referral(text, cards)
    if kind == "lineup":
        return _render_lineup(text, cards)
    if kind == "partner":
        return _render_partner(text, cards)
    if kind == "career":
        return _render_career(text, cards)
    if not cards:
        return render_list(text + "\nКарточек пока нет.")
    if kind == "card":
        return _render_card(text, cards[0])
    lines = _lines(text)
    first = lines[0] if lines else "Коллекция"
    if kind == "sp_craft":
        return _render_sp_craft(text, cards)
    extras = [
        ln for ln in lines if re.match(r"^(Чертёж|Снаряжение: |Повтор: |Чертежи и снаряжение)", ln)
    ]
    if kind == "pack":
        n = len(cards)
        word = "карточка" if n == 1 else ("карточки" if 2 <= n <= 4 else "карточек")
        title, subtitle = "Пак открыт", f"{n} {word} в коллекции"
    elif kind == "trade":
        title, subtitle = "Обмен", "Карточки"
    elif kind == "collection":
        title = "Коллекция"
        subtitle = (
            first.replace("Коллекция · ", "") if first.startswith("Коллекция") else "Карточки"
        )
    else:
        title, subtitle = first, "Выбор игрока"
    columns = min(3, len(cards))
    gap = 24
    tile_w = 520 if columns == 1 else (WIDTH - 2 * 60 - (columns - 1) * gap) // columns
    tile_h = round(tile_w * 1.4)
    rows = (len(cards) + columns - 1) // columns
    probe = Image.new("RGB", (WIDTH, 10))
    top = header(probe, title, subtitle)
    probe.close()
    image, draw = canvas(top + rows * (tile_h + gap) + 40 + (130 * len(extras)))
    header(image, title, subtitle)
    for i, card in enumerate(cards):
        x = (WIDTH - tile_w) // 2 if columns == 1 else 60 + (i % columns) * (tile_w + gap)
        y = top + (i // columns) * (tile_h + gap)
        with card_tile(card, tile_w, tile_h) as tile:
            image.paste(tile, (x, y))
    y = top + rows * (tile_h + gap) + 10
    for extra in extras:  # Steampunk pack, slot 1
        hairline(draw, y)
        _sp_extra(image, draw, y + 20, extra)
        y += 130
    return encode(image)


def _sp_extra(image, draw, y, extra: str) -> None:
    from hockey_bot.game import economy

    names = {v[0]: k for k, v in economy.SP_GEAR.items()}
    m = re.search(r"(?:Снаряжение|Повтор): (.+?)(?: · (Сталь|Латунь|Золото))?(?: \(|$| →)", extra)
    code = names.get(m.group(1)) if m else None
    if code:
        badge = gear_badge(code, SP_TIERS.get(m.group(2) or "", 1), 96)
        if badge is not None:
            image.paste(badge, (PAD, y), badge)
    else:
        _cog(draw, PAD + 48, y + 48, 44, BRASS)
    eyebrow(draw, (PAD + 130, y + 18), "Стимпанк", BRASS)
    label(draw, (PAD + 130, y + 50), extra, 32, INK, weight="semibold")


def _render_sp_craft(text: str, cards: list) -> bytes:
    from hockey_bot.game import economy

    lines = _lines(text)
    done = {ln.split(":")[0] for ln in lines if ln.endswith("собрана")}
    have = _find(lines, r"^У вас: чертежи (\d+) · шестерёнки (\d+)")
    image, draw = canvas(1000)
    _cog(draw, WIDTH - 110, 150, 210, BRASS_DIM)
    eyebrow(draw, (PAD, 64), "Steampunk · крафт", BRASS)
    label(draw, (PAD, 104), "Крафт", 68, weight="bold")
    if have:
        label(
            draw, (PAD, 190), f"Чертежи {have.group(1)} · шестерёнки {have.group(2)}", 30, SECONDARY
        )
    gap, tile_w = 24, (WIDTH - 2 * 60 - 2 * 24) // 3
    tile_h = round(tile_w * 1.4)
    top = 270
    for i, card in enumerate(cards[:3]):
        x = 60 + i * (tile_w + gap)
        with card_tile(card, tile_w, tile_h) as tile:
            image.paste(tile, (x, top))
        tid, bp, gears, name = economy.SP_CRAFT[i]
        ready = name in done
        cx = x + tile_w // 2
        label(
            draw, (cx, top + tile_h + 40), f"{bp} чертежей", 28, INK, weight="semibold", anchor="mm"
        )
        label(draw, (cx, top + tile_h + 78), f"{gears} шестерёнок", 26, SECONDARY, anchor="mm")
        if ready:
            label(
                draw, (cx, top + tile_h + 120), "Собрана", 26, BRASS, weight="semibold", anchor="mm"
            )
    return encode(image.crop((0, 0, WIDTH, top + tile_h + 160)))


# --- partner event FACEOFF & ICE Cards --------------------------------------------------------

ICE = "#8fd3ff"
ICE_DIM = "#1d3a52"


def _ice_background(image: Image.Image) -> None:
    """Dark FACEOFF side on the left, frosty ICE Cards side on the right, diagonal split."""
    w, h = image.size
    ice = Image.new("RGB", (w, h), "#0d1c2a")
    shade = ImageDraw.Draw(ice)
    for i in range(0, h, 4):  # vertical frost gradient
        k = i / h
        shade.line(
            (0, i, w, i),
            fill=(int(13 + 14 * (1 - k)), int(28 + 30 * (1 - k)), int(42 + 44 * (1 - k))),
        )
    for x0, y0, x1, y1 in ((700, 0, 1080, 380), (820, 260, 1080, 560), (640, 520, 1000, 900)):
        shade.line((x0, y0, x1, y1), fill="#24445f", width=3)  # crystal facets
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).polygon([(int(w * 0.62), 0), (w, 0), (w, h), (int(w * 0.38), h)], fill=255)
    image.paste(ice, (0, 0), mask)
    draw = ImageDraw.Draw(image)
    draw.line((int(w * 0.62), 0, int(w * 0.38), h), fill=ICE, width=3)
    faceoff(draw, 150, h - 150, 230)


def _snowflake(draw, cx, cy, r, color=ICE, width=4):
    import math

    for k in range(6):
        a = math.pi / 3 * k
        x, y = cx + r * math.cos(a), cy + r * math.sin(a)
        draw.line((cx, cy, x, y), fill=color, width=width)
        for t in (0.55,):
            bx, by = cx + r * t * math.cos(a), cy + r * t * math.sin(a)
            for d in (-0.6, 0.6):
                draw.line(
                    (bx, by, bx + r * 0.3 * math.cos(a + d), by + r * 0.3 * math.sin(a + d)),
                    fill=color,
                    width=width,
                )


def _progress(draw, x, y, w, done, need, color, title):
    eyebrow(draw, (x, y), title, color=color if done >= need else SECONDARY)
    number(draw, (x + w, y - 14), f"{min(done, need)}/{need}", 40, INK, anchor="ra")
    gap = 8
    seg = (w - gap * (need - 1)) / need
    for i in range(need):
        sx = x + i * (seg + gap)
        filled = i < done
        draw.rounded_rectangle(
            (sx, y + 44, sx + seg, y + 62), 6, fill=color if filled else STRONG_LINE
        )


def _render_partner(text: str, cards: list) -> bytes:
    lines = _lines(text)
    own = _find(lines, r"^FACEOFF: (\d+)/(\d+)")
    par = _find(lines, r"^ICE Cards: (\d+)/(\d+)")
    dates = _find(lines, r"· (\d\d\.\d\d–\d\d\.\d\d)")
    done = any("Ивент выполнен" in line for line in lines)
    soon = any("Ивент ещё не начался" in line for line in lines)
    a, need = (int(own.group(1)), int(own.group(2))) if own else (0, 10)
    b = int(par.group(1)) if par else 0
    image, draw = canvas(1500)
    _ice_background(image)
    draw = ImageDraw.Draw(image)
    eyebrow(draw, (PAD, 64), "Партнёрский ивент" + (f" · {dates.group(1)}" if dates else ""))
    label(draw, (PAD, 100), "FACEOFF", 72, weight="bold")
    label(draw, (PAD, 184), "× ICE Cards", 72, ICE, weight="bold")
    _snowflake(draw, WIDTH - PAD - 70, 160, 62)
    # rewards: our card on the dark side, the partner card on the ice side (as it is)
    top, tile_h = 330, 600
    if cards:
        with card_tile(cards[0], round(tile_h / 1.4), tile_h) as tile:
            turned = tile.convert("RGBA").rotate(4, expand=True, resample=Image.BICUBIC)
            image.paste(turned, (PAD - 20, top), turned)
    try:
        path = project_root() / "data" / "partner" / "partner_ice_zadorov.png"
        with Image.open(path) as src:
            theirs = ImageOps.contain(src.convert("RGB"), (round(tile_h / 1.5), tile_h))
            rotated = theirs.convert("RGBA").rotate(-4, expand=True, resample=Image.BICUBIC)
            image.paste(rotated, (WIDTH - PAD - rotated.width + 20, top), rotated)
    except OSError:
        pass
    eyebrow(draw, (PAD + 190, top + tile_h + 46), "в FACEOFF", anchor="m")
    eyebrow(draw, (WIDTH - PAD - 200, top + tile_h + 46), "в ICE Cards", color=ICE, anchor="m")
    y = top + tile_h + 120
    _progress(draw, PAD, y, WIDTH - 2 * PAD, a, need, INK, "Матчи в FACEOFF")
    _progress(draw, PAD, y + 130, WIDTH - 2 * PAD, b, need, ICE, "Игры в ICE Cards")
    y += 280
    if done:
        status = "Выполнено — карта Задорова в коллекции"
    elif soon:
        status = "Ивент скоро начнётся"
    else:
        left = max(0, need - a) + max(0, need - b)
        status = f"Осталось {left}: {max(0, need - a)} здесь и {max(0, need - b)} в ICE Cards"
    draw.rounded_rectangle((PAD - 12, y, WIDTH - PAD + 12, y + 92), 24, fill=SURFACE)
    label(
        draw, (WIDTH // 2, y + 46), status, 32, ICE if done else INK, weight="semibold", anchor="mm"
    )
    return encode(image)


# --- Halloween «Haunted Ice» ----------------------------------------------------------------------

HW_GREEN = "#7dff9b"
HW_DARK = "#06120b"
HW_ART = {
    "Призрачный вратарь": "ghost",
    "Ведьмина тройка": "witches",
    "Всадник без шлема": "horseman",
    "Король Тумана": "king",
}


def _hw_art(boss: str) -> Image.Image:
    name = HW_ART.get(boss, "ghost")
    try:
        with Image.open(project_root() / "data" / "halloween" / f"{name}.jpg") as src:
            return src.convert("RGB").resize((WIDTH, 760))
    except OSError:
        return Image.new("RGB", (WIDTH, 760), "#0b2a1b")


def _hw_top(image: Image.Image, boss: str, eyebrow_text: str, ovr: str | None) -> int:
    """Title band on top, the boss art below it fading into the page. Returns the art bottom."""
    top = 200
    art = _hw_art(boss)
    shade = Image.new("L", (WIDTH, 760), 0)
    sd = ImageDraw.Draw(shade)
    for y in range(760):  # soft edge into the title band and a fade into the page below
        upper = max(0.0, 1 - y / 120) * 255
        lower = max(0.0, (y - 540) / 220) * 255
        sd.line((0, y, WIDTH, y), fill=int(min(255, upper + lower)))
    image.paste(Image.new("RGB", (WIDTH, top + 40), HW_DARK), (0, 0))
    image.paste(art, (0, top))
    image.paste(Image.new("RGB", (WIDTH, 760), HW_DARK), (0, top), shade)
    art.close()
    draw = ImageDraw.Draw(image)
    eyebrow(draw, (PAD, 64), eyebrow_text, color=HW_GREEN)
    rows = wrap(clean(boss), 60, WIDTH - 2 * PAD - 200, weight="bold")
    for i, line in enumerate(rows[:2]):
        label(draw, (PAD, 98 + i * 70), line, 60, weight="bold")
    if ovr:
        box = (WIDTH - PAD - 160, 52, WIDTH - PAD, 192)
        draw.rounded_rectangle(box, 24, outline=HW_GREEN, width=3)
        number(draw, (WIDTH - PAD - 80, 72), ovr, 52, HW_GREEN, anchor="ma")
        eyebrow(draw, (WIDTH - PAD - 80, 160), "OVR", color=HW_GREEN, anchor="m")
    return top + 640


def _hw_bar(draw, y, done, total, color, title, right):
    eyebrow(draw, (PAD, y), title, color=SECONDARY)
    label(draw, (WIDTH - PAD, y - 8), right, 30, INK, weight="semibold", anchor="ra")
    draw.rounded_rectangle((PAD, y + 34, WIDTH - PAD, y + 62), 14, fill="#1b2a21")
    if total > 0 and done > 0:
        x1 = PAD + max(28, round((WIDTH - 2 * PAD) * min(1, done / total)))
        draw.rounded_rectangle((PAD, y + 34, x1, y + 62), 14, fill=color)


def _num(text: str) -> int:
    return int(re.sub(r"\D", "", text) or 0)


def render_halloween(text: str) -> bytes:
    lines = _lines(text)
    act = _find(lines, r"^Акт (\S+) «(.+)» · до (.+)$")
    boss = _find(lines, r"^Босс: (.+) · команда OVR (\d+)$")
    hp = _find(lines, r"^Здоровье босса: ([\d ]+) из ([\d ]+)")
    killed = any(line.startswith("Босс повержен") for line in lines)
    mine = _find(lines, r"^Ваш урон в акте: ([\d ]+)")
    candles = _find(lines, r"^Свечи: ([\d ]+)")
    nxt = _find(lines, r"^Следующая награда: ([\d ]+) свечей — (.+)$")
    fights = _find(lines, r"^Боёв с боссом сегодня: осталось (\d+) из (\d+)")
    chest = _find(lines, r"^Сундук: (.+)$")
    final = _find(lines, r"^Ночь Мёртвых: (.+)$")
    name = boss.group(1) if boss else "Призрачный вратарь"
    image, draw = canvas(1700)
    eyebrow_text = (
        f"Хэллоуин · Акт {act.group(1)} · {act.group(2)} · до {act.group(3)}"
        if act
        else "Хэллоуин · Haunted Ice"
    )
    y = _hw_top(image, name, eyebrow_text, boss.group(2) if boss else None)
    draw = ImageDraw.Draw(image)
    if hp:
        left, total = _num(hp.group(1)), _num(hp.group(2))
        right = "ПОВЕРЖЕН" if killed else f"{left:,} / {total:,}".replace(",", " ")
        _hw_bar(
            draw, y, 0 if killed else left, total, "#ff4a64", "Здоровье босса · весь сервер", right
        )
        y += 110
    if final:
        draw.rounded_rectangle((PAD - 12, y, WIDTH - PAD + 12, y + 80), 22, fill="#2a0b14")
        label(
            draw,
            (WIDTH // 2, y + 40),
            "Ночь Мёртвых: " + final.group(1),
            30,
            "#ff9bb0",
            weight="semibold",
            anchor="mm",
        )
        y += 110
    tiles = [
        ("Свечи", candles.group(1) if candles else "0"),
        ("Ваш урон", mine.group(1) if mine else "0"),
        ("Боёв сегодня", f"{fights.group(1)}/{fights.group(2)}" if fights else "—"),
    ]
    tw = (WIDTH - 2 * PAD - 2 * 24) // 3
    for i, (title, value) in enumerate(tiles):
        x = PAD + i * (tw + 24)
        draw.rounded_rectangle((x, y, x + tw, y + 170), 26, fill=SURFACE)
        eyebrow(draw, (x + 28, y + 40), title)
        number(draw, (x + 28, y + 76), value.replace(" ", ""), 56, HW_GREEN if i == 0 else INK)
    y += 210
    if nxt and candles:
        need, have = _num(nxt.group(1)), _num(candles.group(1))
        _hw_bar(draw, y, have, need, HW_GREEN, f"Трек · {need} свечей", nxt.group(2))
        y += 110
    if chest:
        ready = chest.group(1).startswith("готов")
        draw.rounded_rectangle(
            (PAD - 12, y, WIDTH - PAD + 12, y + 92), 24, fill="#11261a" if ready else SURFACE
        )
        label(
            draw,
            (WIDTH // 2, y + 46),
            "Сундук «Кошелёк или жизнь»: " + chest.group(1),
            30,
            HW_GREEN if ready else SECONDARY,
            weight="semibold",
            anchor="mm",
        )
        y += 120
    return encode(image.crop((0, 0, WIDTH, y + 20)), themed=False)


def render_hw_boss(text: str) -> bytes:
    lines = _lines(text)
    boss = _find(lines, r"^Босс: (.+) · команда OVR (\d+)$")
    name = boss.group(1) if boss else "Призрачный вратарь"
    image, draw = canvas(1000)
    y = _hw_top(image, name, "Хэллоуин · бой с боссом", boss.group(2) if boss else None)
    draw = ImageDraw.Draw(image)
    label(
        draw,
        (WIDTH // 2, y + 40),
        "Свечи ×2 · каждый гол — урон боссу",
        34,
        HW_GREEN,
        weight="semibold",
        anchor="mm",
    )
    return encode(image, themed=False)


# --- «Путь в Зал славы» -----------------------------------------------------------------------------

PLAT = "#cfe3f1"
PLAT_DIM = "#3a5568"


def _render_career(text: str, cards: list) -> bytes:
    lines = _lines(text)
    pts = _find(lines, r"^Карьерные очки: ([\d ]+)")
    rank = _find(lines, r"^Ранг: (.+?)(?: · место #(\d+))?$")
    steps = _find(lines, r"^Шаги: (\d+) из (\d+)")
    nxt = _find(lines, r"^Следующий шаг: ([\d ]+) — (.+)$")
    prev = _find(lines, r"^Прошлый шаг: ([\d ]+)")
    got = [ln for ln in lines if ln.startswith("Путь в Зал славы · ")]
    reached = [
        ln.startswith("Получено · ") for ln in lines if re.match(r"^(Получено · |— )[\d ]+:", ln)
    ]
    points = int(re.sub(r"\D", "", pts.group(1))) if pts else 0
    tile_w, gap = 288, 24
    tile_h = round(tile_w * 1.4)
    rows = (len(cards) + 2) // 3 if cards else 0
    image, draw = canvas(760 + rows * (tile_h + 60) + len(got) * 44 + 80)
    for y in range(0, 420, 3):  # platinum glow on top
        k = 1 - y / 420
        draw.line((0, y, WIDTH, y), fill=(int(11 + 30 * k), int(11 + 44 * k), int(12 + 56 * k)))
    eyebrow(draw, (PAD, 64), "Путь в Зал славы", color=PLAT)
    _claim_pill(draw, lines, 30)
    number(draw, (PAD, 100), f"{points:,}".replace(",", " "), 96, INK)
    label(draw, (PAD, 220), "карьерных очков", 30, SECONDARY)
    if rank:
        r = rank.group(1)
        w = int(font(30, weight="semibold").getlength(r)) + 56
        draw.rounded_rectangle((WIDTH - PAD - w, 110, WIDTH - PAD, 168), 29, outline=PLAT, width=3)
        label(draw, (WIDTH - PAD - w // 2, 139), r, 30, PLAT, weight="semibold", anchor="mm")
        if rank.group(2):
            label(draw, (WIDTH - PAD, 196), f"место #{rank.group(2)}", 26, SECONDARY, anchor="ra")
    y = 290
    if nxt:
        need = int(re.sub(r"\D", "", nxt.group(1)))
        low = int(re.sub(r"\D", "", prev.group(1))) if prev else 0
        eyebrow(draw, (PAD, y), f"Следующий шаг · {nxt.group(1)}", color=SECONDARY)
        label(draw, (WIDTH - PAD, y - 8), nxt.group(2), 28, INK, weight="semibold", anchor="ra")
        draw.rounded_rectangle((PAD, y + 34, WIDTH - PAD, y + 64), 15, fill=PLAT_DIM)
        frac = (points - low) / max(1, need - low)
        x1 = PAD + max(30, round((WIDTH - 2 * PAD) * min(1, max(0, frac))))
        draw.rounded_rectangle((PAD, y + 34, x1, y + 64), 15, fill=PLAT)
    else:
        label(draw, (PAD, y + 20), "Путь пройден — вы в Зале славы", 36, PLAT, weight="bold")
    if steps:
        label(
            draw,
            (PAD, y + 90),
            f"Шагов пройдено: {steps.group(1)} из {steps.group(2)}",
            26,
            SECONDARY,
        )
    y += 150
    for line in got:
        label(draw, (PAD, y), clean(line.replace("Путь в Зал славы · ", "")), 26, PLAT)
        y += 44
    if cards:
        eyebrow(draw, (PAD, y + 10), "Эксклюзивы Зала славы · не обмениваются")
        y += 50
        for i, card in enumerate(cards):
            x = PAD - 12 + (i % 3) * (tile_w + gap)
            ty = y + (i // 3) * (tile_h + 60)
            with card_tile(card, tile_w, tile_h) as tile:
                if i < len(reached) and not reached[i]:
                    tile = Image.blend(tile.convert("RGB"), Image.new("RGB", tile.size, BG), 0.55)
                image.paste(tile, (x, ty))
            step = [ln for ln in lines if re.match(r"^(Получено · |— )[\d ]+:", ln)]
            if i < len(step):
                need_txt = re.match(r"^(?:Получено · |— )([\d ]+):", step[i]).group(1)
                done = i < len(reached) and reached[i]
                label(
                    draw,
                    (x + tile_w // 2, ty + tile_h + 26),
                    ("получено · " if done else "") + need_txt,
                    24,
                    PLAT if done else SECONDARY,
                    weight="semibold",
                    anchor="mm",
                )
        y += rows * (tile_h + 60)
    return encode(image.crop((0, 0, WIDTH, y + 30)))


# --- Steampunk ------------------------------------------------------------------------------
BRASS = "#c9a85a"
BRASS_DIM = "#4a3f26"
TIER_FILES = {1: "steel", 2: "brass", 3: "gold"}
SP_TIERS = {"Сталь": 1, "Латунь": 2, "Золото": 3}


@lru_cache(maxsize=64)
def gear_badge(code: str, tier: int, size: int) -> Image.Image | None:
    """Round equipment badge (RGBA); tier 0 = not owned (dimmed steel)."""
    path = FONTS / "steampunk" / f"{code}-{TIER_FILES.get(tier, 'steel')}.png"
    try:
        with Image.open(path) as src:
            badge = src.convert("RGBA").resize((size, size), Image.LANCZOS)
    except OSError:
        return None
    if tier == 0:
        alpha = badge.getchannel("A").point(lambda v: v * 30 // 100)
        badge = ImageOps.grayscale(badge).convert("RGBA")
        badge.putalpha(alpha)
    return badge


def _wear(image: Image.Image, gear: str) -> None:
    """Worn equipment on a card picture: one badge on the right edge of the photo."""
    code, _, tier = gear.partition(":")
    size = round(image.width * 0.2)
    badge = gear_badge(code, int(tier or 1), size)
    if badge is not None:
        base = image.convert("RGBA")
        base.alpha_composite(
            badge, (image.width - size - round(image.width * 0.03), round(image.height * 0.44))
        )
        image.paste(base.convert("RGB"))


def _cog(draw, cx, cy, r, color, teeth=10, width=3):
    """Hairline cog: the event's quiet signature (like the faceoff circle)."""
    import math

    pts = []
    for i in range(teeth * 4):
        a = 2 * math.pi * i / (teeth * 4)
        rad = r if i % 4 in (1, 2) else r * 0.82
        pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
    draw.line(pts + [pts[0]], fill=color, width=width, joint="curve")
    draw.ellipse(
        (cx - r * 0.3, cy - r * 0.3, cx + r * 0.3, cy + r * 0.3), outline=color, width=width
    )


def render_steampunk(text: str) -> bytes:
    lines = _lines(text)
    until = _find(lines, r"до (\d\d\.\d\d)")
    image, draw = canvas(1000)
    _cog(draw, WIDTH - 110, 150, 210, BRASS_DIM)
    bundle = _find(lines, r"^Цена: (\d+) ₽")
    soon = _find(lines, r"^Ивент начнётся (\d\d\.\d\d)")
    title = "Ранний доступ" if bundle else "Стимпанк"
    eyebrow(draw, (PAD, 64), "Steampunk" + (f" · до {until.group(1)}" if until else ""), BRASS)
    label(draw, (PAD, 112), title, 68, weight="bold")
    top = 300
    hairline(draw, top)
    if bundle or soon:
        from hockey_bot.game import economy

        tiles = [
            ("Карты", str(economy.SP_BUNDLE_CARDS), "разные, сразу"),
            ("Паки", str(economy.SP_BUNDLE_PACKS), "стимпанк, без гарантии"),
        ]
        half = (WIDTH - 2 * PAD) // 2
        for i, (name, value, note) in enumerate(tiles):
            x = PAD + i * (half + 40)
            eyebrow(draw, (x, top + 40), name)
            number(draw, (x, top + 86), value, 96)
            label(draw, (x, top + 210), note, 26, SECONDARY)
        draw.line((PAD + half, top + 30, PAD + half, top + 250), fill=LINE, width=2)
        hairline(draw, top + 280)
        price = bundle.group(1) if bundle else str(economy.SP_BUNDLE_PRICE_RUB)
        number(draw, (PAD, top + 330), price, 76, BRASS)
        width = font(76, weight="num").getlength(price)
        label(draw, (PAD + width + 18, top + 344), "₽", 64, BRASS, weight="bold")
        note = f"Ивент с {soon.group(1)}" if soon else "Паки открываются с начала ивента"
        label(draw, (PAD, top + 440), note, 28, SECONDARY)
        return encode(image.crop((0, 0, WIDTH, top + 520)))
    wallet = _find(lines, r"^Шестерёнки: (\d+) · Чертежи: (\d+)")
    today = _find(lines, r"^Матчи с шестерёнками сегодня: (\d+)/(\d+)")
    gear = _find(lines, r"^Снаряжение: (\d+) из (\d+) · надето (\d+) из (\d+)")
    craft = _find(lines, r"^Крафт: (\d+) из (\d+)")
    half = (WIDTH - 2 * PAD) // 2
    tiles = [
        ("Шестерёнки", wallet.group(1) if wallet else "0", "пак, улучшения, крафт"),
        ("Чертежи", wallet.group(2) if wallet else "0", "из пака и мифического трофея"),
    ]
    for i, (name, value, note) in enumerate(tiles):
        x = PAD + i * (half + 40)
        eyebrow(draw, (x, top + 40), name, BRASS if i == 0 else SECONDARY)
        number(draw, (x, top + 86), value, 96)
        label(draw, (x, top + 210), note, 26, SECONDARY)
    draw.line((PAD + half, top + 30, PAD + half, top + 250), fill=LINE, width=2)
    y = top + 290
    hairline(draw, y)
    done, total = (int(today.group(1)), int(today.group(2))) if today else (0, 25)
    eyebrow(draw, (PAD, y + 40), "Матчи с шестерёнками сегодня")
    label(draw, (WIDTH - PAD, y + 32), f"{done}/{total}", 30, INK, weight="semibold", anchor="ra")
    draw.rounded_rectangle((PAD, y + 80, WIDTH - PAD, y + 104), 12, fill=SURFACE)
    if done:
        x1 = PAD + max(24, round((WIDTH - 2 * PAD) * min(1, done / total)))
        draw.rounded_rectangle((PAD, y + 80, x1, y + 104), 12, fill=BRASS)
    y += 150
    hairline(draw, y)
    rows = [
        (
            "Снаряжение",
            f"{gear.group(1)}/{gear.group(2)}" if gear else "0/6",
            f"надето {gear.group(3)} из {gear.group(4)}" if gear else "",
        ),
        ("Крафт", f"{craft.group(1)}/{craft.group(2)}" if craft else "0/3", "карты 77, 78 и 80"),
    ]
    for i, (name, value, note) in enumerate(rows):
        x = PAD + i * (half + 40)
        eyebrow(draw, (x, y + 40), name)
        number(draw, (x, y + 84), value, 64)
        label(draw, (x, y + 170), note, 26, SECONDARY)
    draw.line((PAD + half, y + 30, PAD + half, y + 210), fill=LINE, width=2)
    return encode(image.crop((0, 0, WIDTH, y + 240)))


def render_sp_gear(text: str) -> bytes:
    """Six pieces as badges: owned ones in their tier colour, missing ones dimmed."""
    from hockey_bot.game import economy

    lines = _lines(text)
    owned: dict[str, tuple[int, str]] = {}
    names = {v[0]: k for k, v in economy.SP_GEAR.items()}
    for line in lines:
        m = re.match(r"^(.+?) · (Сталь|Латунь|Золото): (.+?)(?: · надето: (.+))?$", line)
        if m and m.group(1) in names:
            owned[names[m.group(1)]] = (SP_TIERS[m.group(2)], m.group(4) or "")
    single = _find(lines, r"^Эффект: (.+)$")
    image, draw = canvas(1200)
    _cog(draw, WIDTH - 110, 150, 210, BRASS_DIM)
    eyebrow(draw, (PAD, 64), "Steampunk · снаряжение", BRASS)
    if single and len(owned) <= 1:
        head = lines[0]
        m = re.match(r"^(.+?) · (Сталь|Латунь|Золото)$", head)
        code = names.get(m.group(1)) if m else None
        tier = SP_TIERS.get(m.group(2), 1) if m else 1
        label(draw, (PAD, 112), m.group(1) if m else head, 60, weight="bold")
        label(draw, (PAD, 190), m.group(2) if m else "", 30, BRASS, weight="semibold")
        badge = gear_badge(code, tier, 360) if code else None
        y = 280
        if badge is not None:
            image.paste(badge, ((WIDTH - 360) // 2, y), badge)
        y += 400
        hairline(draw, y)
        for i, line in enumerate(wrap(single.group(1), 34, WIDTH - 2 * PAD)[:2]):
            label(draw, (PAD, y + 40 + i * 46), line, 34, INK, weight="semibold")
        worn = _find(lines, r"^Надето: (.+)$")
        label(
            draw, (PAD, y + 140), f"Надето: {worn.group(1)}" if worn else "Не надето", 28, SECONDARY
        )
        return encode(image.crop((0, 0, WIDTH, y + 210)))
    label(draw, (PAD, 112), "Снаряжение", 68, weight="bold")
    size, gap = 250, 40
    x0 = (WIDTH - 3 * size - 2 * gap) // 2
    y0 = 280
    for i, code in enumerate(economy.SP_GEAR):
        col, row = i % 3, i // 3
        x, y = x0 + col * (size + gap), y0 + row * (size + 150)
        tier, card = owned.get(code, (0, ""))
        badge = gear_badge(code, tier, size)
        if badge is not None:
            image.paste(badge, (x, y), badge)
        name = economy.SP_GEAR[code][0]
        label(
            draw,
            (x + size // 2, y + size + 30),
            name,
            24,
            INK if tier else SECONDARY,
            weight="semibold",
            anchor="mm",
        )
        sub = (economy.SP_TIER_NAMES[tier] + (f" · {card}" if card else "")) if tier else "нет"
        label(
            draw, (x + size // 2, y + size + 64), sub, 22, BRASS if card else SECONDARY, anchor="mm"
        )
    return encode(image.crop((0, 0, WIDTH, y0 + 2 * (size + 150) + 10)))


SCREENS = {
    "match": render_match,
    "menu": render_menu,
    "welcome": render_welcome,
    "launch": render_launch,
    "challenge": render_challenge,
    "profile": render_profile,
    "top": render_top,
    "history": render_history,
    "event": render_event,
    "help": render_help,
    "packs": render_packs,
    "predict": render_predict,
    "pass": render_pass,
    "plus": render_plus,
    "quests": render_quests,
    "halloween": render_halloween,
    "hw_boss": render_hw_boss,
    "steampunk": render_steampunk,
    "sp_gear": render_sp_gear,
}


async def render(text: str, kind: str, cards: list | None = None) -> bytes | None:
    """Bound CPU/memory work; a failed render must never block playing."""
    try:
        async with _slots:
            if cards is not None:
                return await asyncio.to_thread(render_cards, text, cards, kind)
            return await asyncio.to_thread(render_summary, text, kind)
    except Exception:
        log.exception("render failed", extra={"screen": kind})
        return None
