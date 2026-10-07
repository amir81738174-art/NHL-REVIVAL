"""Credits like in Brawl Stars: earned by playing, saved up for a card the player picks himself.

No chance and no money: credits come from the road to the Hall of Fame and card upgrades; the road
cards and their fixed prices are on the screen before the player chooses. Credits stay when the
target changes.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import CardTemplate, RewardGrant, User, UserCard
from hockey_bot.game import economy
from hockey_bot.game.cards import OwnedCard, add_card
from hockey_bot.game.errors import AlreadyDone, GameError, NotFound
from hockey_bot.game.ledger import grant_once


def name(text: str) -> str:
    """MCDAVID -> McDavid, KUCHEROV -> Kucherov."""
    t = text.title()
    return "Mc" + t[2:].capitalize() if t.startswith("Mc") and len(t) > 2 else t


def price(base_ovr: int) -> int:
    prices = economy.CREDIT_PRICES
    return prices.get(
        base_ovr, prices[max(prices)] if base_ovr > max(prices) else prices[min(prices)]
    )


async def earn(session: AsyncSession, user_id: int, amount: int, key: str, user=None) -> int:
    """Add credits once per key. Returns how many were added."""
    if amount <= 0 or not await grant_once(session, user_id, f"cr:{key}", {"n": amount}):
        return 0
    await session.execute(
        update(User)
        .where(User.id == user_id)
        .values(credits=User.credits + amount)
        .execution_options(synchronize_session=False)
    )
    if user is not None:
        user.credits = (user.credits or 0) + amount
    return amount


async def on_upgrade(session: AsyncSession, user_id: int, card_id: int, level: int) -> int:
    """Credits for reaching level +1..+5 of a card (once per card and level)."""
    if not 1 <= level <= len(economy.CREDITS_UPGRADE):
        return 0
    amount = economy.CREDITS_UPGRADE[level - 1]
    return await earn(session, user_id, amount, f"u:{card_id}:{level}")


async def on_career_step(session: AsyncSession, user: User, need: int) -> int:
    return await earn(session, user.id, economy.career_credits(need), f"c:{need}", user)


async def sync(session: AsyncSession, user: User) -> int:
    """Credits for steps and upgrades made before credits existed (each paid once anyway)."""
    got = 0
    taken = set(
        (
            await session.scalars(
                select(RewardGrant.source_key).where(
                    RewardGrant.user_id == user.id, RewardGrant.source_key.like("career:%")
                )
            )
        ).all()
    )
    for need, _, _ in economy.CAREER_STEPS:
        if f"career:{need}" in taken:
            got += await on_career_step(session, user, need)
    rows = (
        await session.execute(
            select(UserCard.id, UserCard.level).where(
                UserCard.user_id == user.id,
                UserCard.level > 0,
                UserCard.source.not_like("trade:%"),  # levels made by someone else
            )
        )
    ).all()
    for card_id, level in rows:
        for lvl in range(1, level + 1):
            got += await on_upgrade(session, user.id, card_id, lvl)
    if got:
        user.credits = await session.scalar(select(User.credits).where(User.id == user.id))
    return got


@dataclass(frozen=True, slots=True)
class RoadCard:
    template: CardTemplate
    price: int
    owned: bool


PAGE = 6  # road cards on one screen


@dataclass(frozen=True, slots=True)
class View:
    credits: int
    target: RoadCard | None
    road: list[RoadCard]
    page: int = 0

    @property
    def ready(self) -> bool:
        return self.target is not None and self.credits >= self.target.price

    @property
    def pages(self) -> int:
        return max(1, (len(self.road) + PAGE - 1) // PAGE)

    @property
    def shown(self) -> list[tuple[int, RoadCard]]:
        """(index on the road, card) of the current page."""
        a = self.page * PAGE
        return list(enumerate(self.road))[a : a + PAGE]


async def road(session: AsyncSession, user_id: int) -> list[RoadCard]:
    ids = list(economy.CREDIT_ROAD)
    tpls = {
        t.id: t
        for t in (await session.scalars(select(CardTemplate).where(CardTemplate.id.in_(ids)))).all()
    }
    have = set(
        (
            await session.scalars(
                select(UserCard.template_id).where(
                    UserCard.user_id == user_id, UserCard.template_id.in_(ids)
                )
            )
        ).all()
    )
    return [RoadCard(tpls[i], price(tpls[i].base_ovr), i in have) for i in ids if i in tpls]


async def view(session: AsyncSession, user: User, page: int | None = None) -> View:
    """page None: the page of the target, otherwise the first page with a card to take."""
    cards = await road(session, user.id)
    target = next((c for c in cards if c.template.id == user.credit_target), None)
    if target is not None and target.owned:
        target = None
    pages = max(1, (len(cards) + PAGE - 1) // PAGE)
    if page is None:
        at = (
            cards.index(target)
            if target
            else next((i for i, c in enumerate(cards) if not c.owned), 0)
        )
        page = at // PAGE
    return View(user.credits or 0, target, cards, min(max(0, page), pages - 1))


async def choose(session: AsyncSession, user: User, template_id: str) -> RoadCard:
    card = next((c for c in await road(session, user.id) if c.template.id == template_id), None)
    if card is None:
        raise NotFound("Этой карты нет на дороге кредитов.")
    if card.owned:
        raise AlreadyDone("Эта карта у вас уже есть.")
    user.credit_target = template_id
    await session.flush()
    return card


async def claim(session: AsyncSession, user: User) -> OwnedCard:
    """Spend credits on the chosen card. The user row must be locked by the caller."""
    v = await view(session, user)
    if v.target is None:
        raise GameError("Сначала выберите карту на дороге кредитов.")
    if v.credits < v.target.price:
        raise GameError(f"Нужно {v.target.price} кредитов, у вас {v.credits}.")
    await session.execute(
        update(User)
        .where(User.id == user.id)
        .values(credits=User.credits - v.target.price)
        .execution_options(synchronize_session=False)
    )
    user.credits = v.credits - v.target.price
    user.credit_target = None
    card = await add_card(session, user.id, v.target.template.id, source="credits")
    await session.flush()
    return card
