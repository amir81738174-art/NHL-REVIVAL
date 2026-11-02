"""FACEOFF frames in group chats: a photo in the FACEOFF frame with a caption, and sticker packs.

Anyone in a group mentions the bot with a photo and a text; the bot draws the frame
(bot/rendering_frame.py) and answers with it. A person makes his own sticker pack from a frame
(«/newpack Название» in reply to it) and adds further frames with the button under them. Packs
live in Telegram: their names are fixed by the person and a number (`pack_name`), so nothing but
the current pack (AppSetting `cframe:pack:<tg_id>`) and the frames already added (AppSetting
`cframe:add:<pack>:<chat>:<message>`, so a repeated press never adds twice) is stored here.
Nothing of this exists in the private chat with the bot and nothing touches the game.
"""

from __future__ import annotations

import re

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import AppSetting
from hockey_bot.game.errors import GameError

MAX_PACKS = 5  # sticker packs per person
MAX_STICKERS = 120  # a static custom sticker set holds at most 120
MAX_TEXT = 120  # characters of the caption under the photo
TITLE_LIMIT = 64  # Telegram's limit of a sticker set title


def caption_text(text: str | None, bot_username: str) -> str:
    """The text for the frame: the message without the bot's mention, one line of spaces."""
    text = re.sub(rf"@{re.escape(bot_username)}\b", " ", text or "", flags=re.IGNORECASE)
    text = re.sub(r"[ \t]+", " ", text).strip()
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return "\n".join(lines)[:MAX_TEXT]


def pack_name(tg_id: int, number: int, bot_username: str) -> str:
    """The Telegram name of a person's pack number `number` (letters, digits, «_by_<bot>»)."""
    return f"fo{tg_id}_{number}_by_{bot_username}"


def pack_title(title: str, bot_username: str) -> str:
    """«Название (@bot)», cut so that the whole title fits Telegram's 64 characters."""
    title = re.sub(r"\s+", " ", title or "").strip()
    if not title:
        raise GameError("Напишите название пака: /newpack Название")
    suffix = f" (@{bot_username})"
    room = TITLE_LIMIT - len(suffix)
    if len(title) > room:
        title = title[: room - 1].rstrip() + "…"
    return title + suffix


async def current(session: AsyncSession, tg_id: int) -> dict | None:
    """The person's current pack: {"name", "title", "number"} or None."""
    row = await session.get(AppSetting, f"cframe:pack:{tg_id}")
    return dict(row.value) if row is not None else None


async def packs(session: AsyncSession, tg_id: int) -> list[dict]:
    row = await session.get(AppSetting, f"cframe:packs:{tg_id}")
    return list(row.value.get("packs", [])) if row is not None else []


def next_number(existing: list[dict]) -> int:
    if len(existing) >= MAX_PACKS:
        raise GameError(f"У вас уже {MAX_PACKS} паков — это максимум.")
    return max((p["number"] for p in existing), default=0) + 1


async def remember_pack(session: AsyncSession, tg_id: int, pack: dict) -> None:
    """Store a new pack (after Telegram created it) and make it the current one."""
    have = [p for p in await packs(session, tg_id) if p["name"] != pack["name"]] + [pack]
    for key, value in (
        (f"cframe:packs:{tg_id}", {"packs": have}),
        (f"cframe:pack:{tg_id}", pack),
    ):
        await session.execute(
            insert(AppSetting)
            .values(key=key, value=value)
            .on_conflict_do_update(index_elements=["key"], set_={"value": value})
        )


async def choose(session: AsyncSession, tg_id: int, number: int) -> dict:
    """Make the pack number `number` the current one."""
    pack = next((p for p in await packs(session, tg_id) if p["number"] == number), None)
    if pack is None:
        raise GameError("Такого пака нет. Ваши паки: /mypacks")
    await remember_pack(session, tg_id, pack)
    return pack


def _added_key(pack: str, chat_id: int, message_id: int) -> str:
    # AppSetting keys are at most 64 characters: the pack name without «_by_<bot>»
    return f"cframe:add:{pack.split('_by_')[0]}:{chat_id}:{message_id}"[:64]


async def claim_add(session: AsyncSession, pack: str, chat_id: int, message_id: int) -> bool:
    """Reserve adding this frame to this pack. False if it was added (or is being added)."""
    done = await session.execute(
        insert(AppSetting)
        .values(key=_added_key(pack, chat_id, message_id), value={})
        .on_conflict_do_nothing(index_elements=["key"])
        .returning(AppSetting.key)
    )
    return done.first() is not None


async def release_add(session: AsyncSession, pack: str, chat_id: int, message_id: int) -> None:
    """Telegram refused the sticker: the frame can be added again."""
    await session.execute(
        delete(AppSetting).where(AppSetting.key == _added_key(pack, chat_id, message_id))
    )


async def added(session: AsyncSession, pack: str, chat_id: int, message_id: int) -> bool:
    key = _added_key(pack, chat_id, message_id)
    return await session.scalar(select(AppSetting.key).where(AppSetting.key == key)) is not None
