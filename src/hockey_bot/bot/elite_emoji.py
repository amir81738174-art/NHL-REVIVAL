"""The premium 🩷 of «Элита FACEOFF»: a one-emoji custom set of the bot, made by the bot itself.

The interface set (scripts/build_ui_emoji.py) is recoloured by Telegram to the text colour, so a
pink heart cannot live there. At start the bot looks for its set «faceoff_elite_by_<bot>»; if it is
not there yet, it draws the heart and creates the set (the owner must be a person who started the
bot: the admins are tried in turn). The emoji id is registered as the icon «heart» (texts.heart);
on any failure the plain 🩷 stays.
"""

from __future__ import annotations

import io
import logging

from aiogram import Bot
from aiogram.types import BufferedInputFile, InputSticker
from PIL import Image, ImageDraw

from hockey_bot.game.realsources import register_ui_emoji, ui_emoji_id

log = logging.getLogger(__name__)
EMOJI = "🩷"


def set_name(username: str) -> str:
    return f"faceoff_elite_by_{username}"


def heart_png() -> bytes:
    """A pink heart, 100×100 PNG (drawn 4× and scaled down)."""
    k, size = 4, 100
    image = Image.new("RGBA", (size * k, size * k), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    cx, cy, r = 50 * k, 46 * k, 23 * k
    pink = (255, 79, 163, 255)
    draw.ellipse((cx - 2 * r + 2 * k, cy - r, cx + 2 * k, cy + r), fill=pink)
    draw.ellipse((cx - 2 * k, cy - r, cx + 2 * r - 2 * k, cy + r), fill=pink)
    draw.polygon(
        [(cx - 2 * r + 3 * k, cy + 6 * k), (cx + 2 * r - 3 * k, cy + 6 * k), (cx, cy + 2.1 * r)],
        fill=pink,
    )
    shine = (255, 209, 232, 255)
    draw.ellipse((cx - 32 * k, cy - 14 * k, cx - 20 * k, cy - 2 * k), fill=shine)
    out = io.BytesIO()
    image.resize((size, size), Image.LANCZOS).save(out, "PNG")
    return out.getvalue()


async def _find(bot: Bot, name: str) -> str | None:
    try:
        found = await bot.get_sticker_set(name=name)
    except Exception:  # no such set yet
        return None
    for sticker in found.stickers:
        if sticker.custom_emoji_id:
            return sticker.custom_emoji_id
    return None


async def ensure_heart(bot: Bot, username: str, admin_ids: frozenset[int]) -> str | None:
    """Register the premium 🩷 (create the set once). Returns its id or None."""
    if ui_emoji_id("heart"):
        return ui_emoji_id("heart")
    name = set_name(username)
    emoji_id = await _find(bot, name)
    if emoji_id is None:
        sticker = InputSticker(
            sticker=BufferedInputFile(heart_png(), "heart.png"),
            format="static",
            emoji_list=[EMOJI],
        )
        for owner in sorted(admin_ids):
            try:
                await bot.create_new_sticker_set(
                    user_id=owner,
                    name=name,
                    title="FACEOFF · Элита",
                    stickers=[sticker],
                    sticker_type="custom_emoji",
                )
                break
            except Exception:
                log.info("elite emoji set not created for an admin", exc_info=True)
        emoji_id = await _find(bot, name)
    if emoji_id is None:
        log.warning("elite emoji unavailable, the plain heart stays")
        return None
    register_ui_emoji("heart", emoji_id)
    log.info("elite emoji ready")
    return emoji_id
