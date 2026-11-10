"""All works of a FACEOFF MAKE contest in one file for the admins (/make_zip).

The originals are downloaded from Telegram (the file each player sent: a photo or a file in full
quality), named «<id>_<author>.<ext>» and packed into a ZIP together with «_all.jpg», a contact
sheet of every work with its number and author. Telegram takes a bot's document up to 50 MB, so a
bigger set is split into parts of at most PART_LIMIT.
"""

from __future__ import annotations

import io
import logging
import math
import re
import zipfile

from PIL import Image, ImageDraw, ImageOps

from hockey_bot.bot.rendering import font

log = logging.getLogger(__name__)
PART_LIMIT = 45 * 1024 * 1024
TILE, CAPTION, COLUMNS = 360, 54, 5


def safe_name(text: str) -> str:
    """A file-name friendly author name (letters, digits, dashes)."""
    text = re.sub(r"[^\w\-]+", "_", text or "author", flags=re.UNICODE).strip("_")
    return text[:40] or "author"


def contact_sheet(items: list[tuple[int, str, bytes]]) -> bytes:
    """Every work as a tile with «#id · author» under it, one JPEG."""
    rows = max(1, math.ceil(len(items) / COLUMNS))
    sheet = Image.new("RGB", (COLUMNS * TILE, rows * (TILE + CAPTION)), (11, 11, 12))
    draw = ImageDraw.Draw(sheet)
    face = font(24, weight="medium")
    for i, (entry_id, author, data) in enumerate(items):
        x, y = (i % COLUMNS) * TILE, (i // COLUMNS) * (TILE + CAPTION)
        try:
            with Image.open(io.BytesIO(data)) as src:
                tile = ImageOps.pad(src.convert("RGB"), (TILE - 8, TILE - 8), color=(30, 30, 33))
            sheet.paste(tile, (x + 4, y + 4))
        except Exception:  # not a picture we can open: an empty tile, the file is in the zip
            draw.rectangle((x + 4, y + 4, x + TILE - 4, y + TILE - 4), outline=(80, 80, 80))
        label = f"#{entry_id} · {author}"[:34]
        draw.text((x + 12, y + TILE + CAPTION // 2), label, font=face, fill="white", anchor="lm")
    out = io.BytesIO()
    sheet.save(out, "JPEG", quality=85)
    return out.getvalue()


def pack(files: list[tuple[str, bytes]], sheet: bytes | None) -> list[bytes]:
    """ZIP parts of at most PART_LIMIT each; the contact sheet goes into the first part."""
    parts: list[bytes] = []
    buf, size, zf = None, 0, None

    def start():
        nonlocal buf, size, zf
        buf, size = io.BytesIO(), 0
        zf = zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED)  # pictures are compressed already

    def finish():
        zf.close()
        parts.append(buf.getvalue())

    start()
    if sheet:
        zf.writestr("_all.jpg", sheet)
        size += len(sheet)
    for name, data in files:
        if size and size + len(data) > PART_LIMIT:
            finish()
            start()
        zf.writestr(name, data)
        size += len(data)
    finish()
    return parts


async def build(bot, works: list[tuple[int, str, str]]) -> tuple[list[bytes], int, int]:
    """Download the originals of works [(id, author, file_id)] and pack them.
    Returns (zip parts, files packed, files that could not be downloaded)."""
    files, items, failed = [], [], 0
    for entry_id, author, file_id in works:
        try:
            info = await bot.get_file(file_id)
            data = (await bot.download_file(info.file_path)).read()
        except Exception:
            log.info("make zip: a work could not be downloaded", exc_info=True)
            failed += 1
            continue
        ext = (
            (info.file_path or "").rsplit(".", 1)[-1].lower()
            if "." in (info.file_path or "")
            else "jpg"
        )
        files.append((f"{entry_id:04d}_{safe_name(author)}.{ext}", data))
        items.append((entry_id, author, data))
    sheet = contact_sheet(items) if items else None
    return pack(files, sheet), len(files), failed
