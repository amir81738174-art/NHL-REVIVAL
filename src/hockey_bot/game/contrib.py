"""Cards for taking part in the bot's development, handed out by one trusted player."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import User, UserCard
from hockey_bot.game import economy
from hockey_bot.game.cards import OwnedCard, add_card
from hockey_bot.game.errors import AlreadyDone, Forbidden, GameError, NotFound


def card_of(giver_tg_id: int) -> str | None:
    return economy.CONTRIBUTOR_CARD_GIVERS.get(giver_tg_id)


async def give(session: AsyncSession, giver_tg_id: int, target: str) -> tuple[User, OwnedCard]:
    """Give the giver's card (level 0) to a player by Telegram id, once per player."""
    template_id = card_of(giver_tg_id)
    if template_id is None:
        raise Forbidden("Эта команда вам недоступна.")
    target = target.strip()
    if not target.isdigit():
        raise GameError("Укажите Telegram ID игрока числом: /give_aho 123456789")
    user = await session.scalar(select(User).where(User.tg_id == int(target)).with_for_update())
    if user is None:
        raise NotFound("Этот игрок ещё не запускал бота — пусть нажмёт /start.")
    owned = await session.scalar(
        select(UserCard.id).where(
            UserCard.user_id == user.id,
            UserCard.template_id == template_id,
            UserCard.source.like("contrib:%"),
        )
    )
    if owned is not None:
        raise AlreadyDone("У этого игрока уже есть эта карточка.")
    card = await add_card(session, user.id, template_id, source=f"contrib:{giver_tg_id}")
    return user, card
