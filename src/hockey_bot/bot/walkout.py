"""Walkout of a big card (like Ultimate Team): league, club, position, then the card itself.

The player already chose the card himself (nothing random); the walkout only stages the moment.
"""

from __future__ import annotations

import asyncio
import logging
from html import escape

from aiogram import Bot

log = logging.getLogger(__name__)
STEP_SECONDS = 1.1
LEAGUE = {"NHL": "🇺🇸🇨🇦 НХЛ", "KHL": "🇷🇺 КХЛ"}


def steps(tpl) -> list[str]:
    head = "✨ <b>ОСОБАЯ КАРТА</b> ✨"
    league = LEAGUE.get(tpl.league, tpl.league)
    return [
        head,
        f"{head}\n\n{league}",
        f"{head}\n\n{league}\n🏒 {escape(tpl.club_ru)}",
        f"{head}\n\n{league}\n🏒 {escape(tpl.club_ru)}\n📍 {tpl.position} · OVR <b>{tpl.base_ovr}</b>",
        f"🔥 <b>{escape(tpl.first_name.title())} {escape(tpl.last_name.title())}</b> 🔥\n\n"
        f"{league} · {escape(tpl.club_ru)} · {tpl.position} · OVR <b>{tpl.base_ovr}</b>",
    ]


async def play(bot: Bot, chat_id: int, tpl) -> None:
    """Edit one message step by step. Never raises: a failed walkout must not block the game."""
    try:
        frames = steps(tpl)
        msg = await bot.send_message(chat_id, frames[0], parse_mode="HTML")
        for frame in frames[1:]:
            await asyncio.sleep(STEP_SECONDS)
            await bot.edit_message_text(
                frame, chat_id=chat_id, message_id=msg.message_id, parse_mode="HTML"
            )
    except Exception:
        log.warning("walkout failed")
