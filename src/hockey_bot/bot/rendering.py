"""ICE / SIGNAL renders. No disk writes, Telegram calls or database access."""

from __future__ import annotations

import asyncio
import hashlib
import logging
import re
from functools import lru_cache
from html import unescape
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

from hockey_bot.paths import project_root

log = logging.getLogger(__name__)
WIDTH = 900
BG = "#101719"
PANEL = "#1b2528"
INK = "#f3f5ef"
MUTED = "#b3c1c4"
ACCENT = "#c5f36b"
FONTS = Path(__file__).parent / "assets"
_slots = asyncio.Semaphore(2)


def plain(text: str) -> str:
    return unescape(re.sub(r"<[^>]*>", "", text))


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


@lru_cache(maxsize=24)
def font(size: int, bold: bool = False):
    return ImageFont.truetype(str(FONTS / "DejaVuSans.ttf"), size)


def asset_name(template_id: str, level: int) -> str:
    return hashlib.sha256(f"{template_id}:{level}".encode()).hexdigest() + ".jpg"


def wrap(value: str, size: int, width: int, bold: bool = False) -> list[str]:
    """Measure glyphs, including long unbroken names; never shrink body type."""
    face = font(size, bold)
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


def label(draw, xy, text, size=28, color=INK, bold=False):
    draw.text(xy, text, font=font(size, bold), fill=color, stroke_width=1 if bold else 0)


def header(image, title, subtitle="NHL REVIVAL"):
    draw = ImageDraw.Draw(image)
    label(draw, (40, 28), subtitle, 21, ACCENT, True)
    for i, line in enumerate(wrap(title, 42, WIDTH - 80, True)):
        label(draw, (40, 65 + i * 52), line, 42, bold=True)


def encode(image: Image.Image) -> bytes:
    try:
        with BytesIO() as stream:
            image.save(stream, format="JPEG", quality=88, optimize=True)
            return stream.getvalue()
    finally:
        image.close()


def render_summary(text: str, kind: str = "summary") -> bytes:
    if kind == "match":
        return render_match(text)
    lines = plain(text).splitlines()
    title = lines[0] if lines else "NHL REVIVAL"
    title_lines = wrap(title, 42, WIDTH - 80, True)
    y = 90 + len(title_lines) * 52
    blocks = []
    for line in lines[1:]:
        if not line.strip():
            continue
        size = 36 if kind == "match" and not blocks else 28
        rows = wrap(line, size, WIDTH - 120)
        height = len(rows) * (size + 10) + 28
        blocks.append((y, rows, size, height))
        y += height + 10
    # Inputs are bounded bot screens (not arbitrary documents).
    image = Image.new("RGB", (WIDTH, max(320, y + 28)), BG)
    header(image, title)
    draw = ImageDraw.Draw(image)
    for top, rows, size, height in blocks:
        draw.rounded_rectangle((28, top, WIDTH - 28, top + height), 18, fill=PANEL)
        for i, row in enumerate(rows):
            label(draw, (48, top + 12 + i * (size + 10)), row, size)
    return encode(image)


def render_match(text: str) -> bytes:
    lines = plain(text).splitlines()
    title = lines[0]
    score = re.match(r"^(.*?)  (\d+) : (\d+)  (.*)$", lines[1] if len(lines) > 1 else "")
    if score is None:
        return render_summary(text)
    left, home, away, right = score.groups()
    names = [wrap(left, 28, 365), wrap(right, 28, 365)]
    title_height = 90 + len(wrap(title, 42, 820, True)) * 52
    scoreboard_height = 160 + max(map(len, names)) * 38
    y = title_height + scoreboard_height + 26
    blocks = []
    for line in lines[2:]:
        if not line.strip():
            continue
        rows = wrap(line, 28, 800)
        height = len(rows) * 38 + 24
        blocks.append(
            (
                y,
                rows,
                height,
                line.startswith(("Выберите тактику", "Победа", "Поражение", "Ваш выбор")),
            )
        )
        y += height
    image = Image.new("RGB", (WIDTH, y + 26), BG)
    header(image, title)
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle(
        (28, title_height, 872, title_height + scoreboard_height), 26, fill=PANEL
    )
    value = f"{home} : {away}"
    face = ImageFont.truetype(str(FONTS / "Termina-Black.otf"), 88)
    draw.text(
        ((WIDTH - face.getlength(value)) / 2, title_height + 18), value, font=face, fill=ACCENT
    )
    for index, rows in enumerate(names):
        for offset, row in enumerate(rows):
            center = 245 if index == 0 else 655
            label(
                draw, (center - font(28).getlength(row) / 2, title_height + 130 + offset * 38), row
            )
    for top, rows, height, highlight in blocks:
        if highlight:
            draw.rounded_rectangle((28, top, 872, top + height - 4), 12, fill=PANEL)
        else:
            draw.line((48, top + height - 4, 852, top + height - 4), fill="#2d3a3e", width=1)
        for i, row in enumerate(rows):
            label(draw, (48, top + 8 + i * 38), row, color=ACCENT if highlight else INK)
    return encode(image)


def card_tile(card, width: int, height: int) -> Image.Image:
    path = project_root() / "data" / "render_cards" / asset_name(card.template_id, card.level)
    try:
        with Image.open(path) as source:
            return ImageOps.pad(source.convert("RGB"), (width, height), color=BG)
    except (OSError, ValueError):
        image = Image.new("RGB", (width, height), PANEL)
        draw = ImageDraw.Draw(image)
        label(draw, (16, 14), str(card.ovr), 48, ACCENT, True)
        label(draw, (16, 78), card.position, 22, MUTED)
        rows = wrap(card.name, 24, width - 32)
        for i, line in enumerate(rows):
            label(draw, (16, 120 + i * 32), line, 24)
        label(draw, (16, height - 40), f"{card.league} · +{card.level}", 22, MUTED)
        return image


def render_cards(text: str, cards: list, kind: str) -> bytes:
    if kind == "lineup":
        image = Image.new("RGB", (WIDTH, 1480), BG)
        header(image, "Состав", "NHL REVIVAL / ЗВЕНО")
        draw = ImageDraw.Draw(image)
        draw.rounded_rectangle((20, 155, 880, 1395), 145, outline="#43575b", width=3)
        for y, color in ((560, "#345965"), (775, "#724248"), (990, "#345965")):
            draw.line((22, y, 878, y), fill=color, width=3)
        draw.ellipse((325, 650, 575, 900), outline="#724248", width=3)
        positions = [(44, 205), (332, 205), (620, 205), (188, 620), (476, 620), (332, 1035)]
        for (slot, card), (x, y) in zip(cards, positions, strict=True):
            label(draw, (x, y - 36), slot, 24, MUTED, True)
            if card is not None:
                with card_tile(card, 236, 330) as tile:
                    image.paste(tile, (x, y))
            else:
                draw.rounded_rectangle((x, y, x + 236, y + 330), 12, fill=PANEL)
                label(draw, (x + 36, y + 140), "Свободно", 26, MUTED)
        strength = next(
            (line for line in plain(text).splitlines() if "Сила звена" in line), "Состав неполный"
        )
        label(draw, (40, 1420), strength, 28, bold=True)
        return encode(image)
    if not cards:
        return render_summary(text + "\nКарточек пока нет.")
    columns = 1 if len(cards) == 1 else min(3, len(cards))
    tile_w = (WIDTH - 80 - (columns - 1) * 20) // columns
    tile_w = min(tile_w, 520)
    tile_h = round(tile_w * 1.4)
    rows = (len(cards) + columns - 1) // columns
    title = {"card": "Карточка", "pack": "Пак открыт"}.get(
        kind, (plain(text).splitlines() or ["Коллекция"])[0]
    )
    top = 105 + len(wrap(title, 42, WIDTH - 80, True)) * 52
    image = Image.new("RGB", (WIDTH, top + rows * (tile_h + 24)), BG)
    header(image, title)
    for i, card in enumerate(cards):
        x = (WIDTH - tile_w) // 2 if columns == 1 else 40 + (i % columns) * (tile_w + 20)
        y = top + (i // columns) * (tile_h + 24)
        with card_tile(card, tile_w, tile_h) as tile:
            image.paste(tile, (x, y))
    return encode(image)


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
