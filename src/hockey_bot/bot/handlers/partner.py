"""Screen of the partner event FACEOFF & ICE Cards (menu button, /ice, /start ice)."""

from __future__ import annotations

from datetime import UTC, datetime

from aiogram import F
from aiogram.dispatcher.event.bases import SkipHandler
from aiogram.filters import Command, CommandStart
from aiogram.types import CallbackQuery, Message

from hockey_bot.bot import keyboards, partner_client, texts
from hockey_bot.bot.callbacks import MenuCb
from hockey_bot.bot.partner_sync import reward_and_notify
from hockey_bot.bot.presentation import show
from hockey_bot.bot.routes import RouteTable
from hockey_bot.db.models import CardTemplate, User, UserCard
from hockey_bot.game import economy, partner
from hockey_bot.game.cards import _owned

router = RouteTable("partner")


async def _screen(target, sf, settings, user: User) -> None:
    now = datetime.now(UTC)
    async with sf() as session:
        view = await partner.view(session, user.id, now)
    if view.active and not view.rewarded and view.partner < partner.NEED:
        fresh = await partner_client.fetch_matches(settings, user.tg_id)
        if fresh is not None:
            async with sf() as session, session.begin():
                await partner.save_partner_count(session, user.id, fresh, now)
    if view.active and not view.rewarded:
        await reward_and_notify(target.bot, sf, user.id, user.tg_id)
    async with sf() as session:
        view = await partner.view(session, user.id, now)
        tpl = await session.get(CardTemplate, economy.PARTNER_EVENT_CARD)
    cards = [_owned(UserCard(id=0, template_id=tpl.id, level=0, source=""), tpl)] if tpl else None
    if isinstance(target, CallbackQuery):
        await target.answer()
    await show(
        target,
        texts.partner_event_text(view, partner.NEED),
        keyboards.partner_event(settings.ice_bot_username),
        visual="partner",
        cards=cards,
    )


@router.message(CommandStart(deep_link=True, magic=F.args == "ice"))
async def start_ice(message: Message, sf, settings, user: User) -> None:
    if user.side is None:
        raise SkipHandler  # new player: the usual start flow first
    await _screen(message, sf, settings, user)


@router.message(Command("ice"))
async def cmd_ice(message: Message, sf, settings, user: User) -> None:
    await _screen(message, sf, settings, user)


@router.callback_query(MenuCb.filter(F.action == "ice"))
async def on_ice(query: CallbackQuery, sf, settings, user: User) -> None:
    await _screen(query, sf, settings, user)
