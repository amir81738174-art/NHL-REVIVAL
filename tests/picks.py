"""Test helper: use every card choice a player has (the best allowed card each time)."""

from __future__ import annotations

from hockey_bot.game import packs


async def take_all(session, user_id: int) -> list:
    got = []
    for pack in await packs.list_unopened(session, user_id):
        while pack.status == "unopened":
            pool = await packs.eligible(session, user_id, pack)
            card, _ = await packs.pick(session, user_id, pack.id, pool[0].id)
            got.append(card)
            await session.refresh(pack)
    return got
