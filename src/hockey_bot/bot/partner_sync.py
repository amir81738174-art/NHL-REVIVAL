"""Background loop of the partner event: asks the partner about players who finished here,
gives the card and tells the player. Also switches the menu button on and off."""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime

from hockey_bot.bot import keyboards, partner_client, texts
from hockey_bot.game import partner

log = logging.getLogger(__name__)
PERIOD_SECONDS = 120


async def reward_and_notify(bot, sf, user_id: int, tg_id: int) -> bool:
    """Give the card if both sides are done and send it to the player. True if given."""
    now = datetime.now(UTC)
    async with sf() as session, session.begin():
        card = await partner.try_reward(session, user_id, now)
    if card is None:
        return False
    log.info("partner reward given", extra={"user_id": user_id})
    try:
        from aiogram.types import BufferedInputFile

        from hockey_bot.bot.rendering import render, rich_caption

        text = texts.partner_reward_text(card)
        image = await render(text, "card", [card])
        cap, mode = rich_caption(text)
        if image:
            await bot.send_photo(
                tg_id, BufferedInputFile(image, "card.jpg"), caption=cap, parse_mode=mode
            )
        else:
            await bot.send_message(tg_id, text)
    except Exception:
        log.warning("partner reward notify failed")
    return True


async def check_player(bot, sf, settings, user_id: int, tg_id: int) -> None:
    async with sf() as session, session.begin():
        first_done = await partner.mark_done_sent(session, user_id)
    if first_done:
        await partner_client.send_done(settings, tg_id)
    async with sf() as session:
        have = await partner.partner_count(session, user_id)
    if have < partner.NEED:
        fresh = await partner_client.fetch_matches(settings, tg_id)
        if fresh is not None:
            async with sf() as session, session.begin():
                await partner.save_partner_count(session, user_id, fresh, datetime.now(UTC))
    await reward_and_notify(bot, sf, user_id, tg_id)


class PartnerSync:
    def __init__(self, sf, settings, bot) -> None:
        self.sf, self.settings, self.bot = sf, settings, bot
        self._task: asyncio.Task | None = None

    def start(self) -> None:
        self._task = asyncio.create_task(self.run(), name="partner-sync")

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()

    async def step(self) -> None:
        now = datetime.now(UTC)
        async with self.sf() as session:
            active = await partner.is_active(session, now)
            keyboards.PARTNER_EVENT_ON = active
            if not active:
                return
            players = await partner.candidates(session)
        for user_id, tg_id in players:
            await check_player(self.bot, self.sf, self.settings, user_id, tg_id)

    async def run(self) -> None:
        try:  # one connectivity line in the logs after every start (no secrets)
            admin = next(iter(self.settings.admin_ids), 1)
            log.info("partner api: " + await partner_client.probe(self.settings, admin))
            async with self.sf() as session:
                total, first = await partner.reward_stats(session)
            log.info(
                f"partner rewards: {total}; first: "
                + ", ".join(f"{n} (tg {t}) {at:%d.%m %H:%M:%S} UTC" for n, t, at in first)
            )
        except Exception:
            log.exception("partner probe failed")
        while True:
            try:
                await self.step()
            except asyncio.CancelledError:
                raise
            except Exception:
                log.exception("partner sync failed")
            await asyncio.sleep(PERIOD_SECONDS)
