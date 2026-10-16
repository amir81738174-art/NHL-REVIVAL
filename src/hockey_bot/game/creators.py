"""Official creators: applications, the creator profile, «Поддержи креатора», month results.

A player applies (a channel link and a few words about it); every admin gets the application
with «Одобрить» / «Отклонить» buttons; the first decision wins (the row is locked). An approved
player becomes a creator: his panel (/creator) runs tournaments and giveaways, his link
t.me/<bot>?start=c_<id> brings players in.

Support: a player picks one creator (changed once a week). Every rewarded ranked or tournament
match of a supporter gives the creator points for the Moscow month. On the 1st the top 3 creator
accounts and the most active fans of the winner get rewards (economy.SUPPORT_*), once per month.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import (
    AppSetting,
    CardTemplate,
    Creator,
    CreatorApplication,
    CreatorPoints,
    User,
)
from hockey_bot.game import economy, loot, notices
from hockey_bot.game.errors import AlreadyDone, Forbidden, GameError, NotFound
from hockey_bot.game.ledger import grant_once

PREFIX = "c_"
MSK = timedelta(hours=economy.DAILY_RESET_UTC_OFFSET_HOURS)
INPUT_MINUTES = 15  # a creator screen waits this long for the next text message


def link(bot_username: str, creator_id: int) -> str:
    return f"https://t.me/{bot_username}?start={PREFIX}{creator_id}"


def parse(start_payload: str) -> int | None:
    raw = start_payload[len(PREFIX) :] if start_payload.startswith(PREFIX) else ""
    return int(raw) if raw.isdigit() else None


def month_of(now: datetime) -> str:
    return (now + MSK).strftime("%Y-%m")


def previous_month(now: datetime) -> str:
    first = (now + MSK).replace(day=1)
    return (first - timedelta(days=1)).strftime("%Y-%m")


# --- text input: the next message of a player is taken by a creator screen ------------------


def _ask_key(user_id: int) -> str:
    return f"creator:ask:{user_id}"


async def ask(session: AsyncSession, user_id: int, what: str, now: datetime) -> None:
    """Take the player's next text message as `what` (apply_channel, apply_text, tname:<id>)."""
    value = {"what": what, "at": now.isoformat()}
    await session.execute(
        insert(AppSetting)
        .values(key=_ask_key(user_id), value=value)
        .on_conflict_do_update(index_elements=[AppSetting.key], set_={"value": value})
    )


async def asking(session: AsyncSession, user_id: int, now: datetime) -> str | None:
    row = await session.get(AppSetting, _ask_key(user_id))
    if row is None:
        return None
    at = datetime.fromisoformat(row.value.get("at", "1970-01-01T00:00:00+00:00"))
    return row.value.get("what") if now - at < timedelta(minutes=INPUT_MINUTES) else None


async def stop_asking(session: AsyncSession, user_id: int) -> None:
    row = await session.get(AppSetting, _ask_key(user_id))
    if row is not None:
        await session.delete(row)


# --- applications ------------------------------------------------------------------------------

_HANDLE = re.compile(r"^@?([A-Za-z][A-Za-z0-9_]{3,31})$")
_TG_LINK = re.compile(r"^(?:https?://)?(?:t\.me|telegram\.me)/([A-Za-z][A-Za-z0-9_]{3,31})/?$")
_URL = re.compile(r"^https?://[^\s/]+\.[^\s]{2,}$")


def parse_channel(raw: str) -> tuple[str, str]:
    """(url, @handle) of a channel given as @name, t.me/name or another https link."""
    value = raw.strip()
    for pattern in (_HANDLE, _TG_LINK):
        found = pattern.match(value)
        if found:
            name = found.group(1)
            return f"https://t.me/{name}", f"@{name}"
    if _URL.match(value) and len(value) <= 200:
        tail = value.rstrip("/").rsplit("/", 1)[-1].lstrip("@")
        name = re.sub(r"[^A-Za-z0-9_]", "", tail)[:32] or "creator"
        return value, f"@{name}"
    raise GameError(
        "Не похоже на ссылку на канал. Пришлите @имя канала или ссылку вида t.me/имя "
        "(YouTube, TikTok и другие — полной ссылкой https://…)."
    )


async def by_user(session: AsyncSession, user_id: int) -> Creator | None:
    return await session.scalar(select(Creator).where(Creator.user_id == user_id))


async def active_by_user(session: AsyncSession, user_id: int) -> Creator | None:
    creator = await by_user(session, user_id)
    return creator if creator is not None and creator.status == "active" else None


async def get(session: AsyncSession, creator_id: int) -> Creator:
    creator = await session.get(Creator, creator_id)
    if creator is None or creator.status != "active":
        raise NotFound("Такого креатора нет.")
    return creator


async def pending_application(session: AsyncSession, user_id: int) -> CreatorApplication | None:
    return await session.scalar(
        select(CreatorApplication).where(
            CreatorApplication.user_id == user_id, CreatorApplication.status == "pending"
        )
    )


async def check_can_apply(session: AsyncSession, user: User, now: datetime) -> None:
    if await by_user(session, user.id) is not None:
        raise AlreadyDone("Вы уже официальный креатор — откройте панель: /creator")
    if await pending_application(session, user.id) is not None:
        raise AlreadyDone("Ваша заявка уже на рассмотрении. Мы ответим здесь, в боте.")
    if user.matches_played < economy.CREATOR_APPLY_MIN_MATCHES:
        raise GameError(
            f"Заявку можно подать после {economy.CREATOR_APPLY_MIN_MATCHES} сыгранных матчей — "
            f"креатор должен знать игру. Сыграно: {user.matches_played}."
        )
    declined = await session.scalar(
        select(func.max(CreatorApplication.decided_at)).where(
            CreatorApplication.user_id == user.id, CreatorApplication.status == "declined"
        )
    )
    wait = timedelta(days=economy.CREATOR_APPLY_COOLDOWN_DAYS)
    if declined is not None and now - declined < wait:
        again = declined + wait + MSK
        raise GameError(f"Новую заявку можно подать с {again:%d.%m} — после прошлого отказа.")


_COUNT = re.compile(r"^(\d+(?:[.,]\d+)?)\s*(к|k|тыс\.?|м|m|млн\.?)?$")


def parse_subscribers(raw: str) -> int:
    """«12000», «12 000», «12к», «1,5k», «2 млн» → a number of subscribers."""
    value = raw.strip().lower().replace("\u00a0", "").replace(" ", "")
    found = _COUNT.match(value)
    if found is None:
        raise GameError("Пришлите число подписчиков цифрами — например, 12000 или 12к.")
    number = float(found.group(1).replace(",", "."))
    unit = (found.group(2) or "").rstrip(".")
    number *= {"к": 1e3, "k": 1e3, "тыс": 1e3, "м": 1e6, "m": 1e6, "млн": 1e6}.get(unit, 1)
    count = round(number)
    if not 1 <= count <= 500_000_000:
        raise GameError("Такого числа подписчиков не бывает — проверьте и пришлите ещё раз.")
    return count


async def submit_application(
    session: AsyncSession, user: User, channel: str, subscribers: int, text: str, now: datetime
) -> CreatorApplication:
    await check_can_apply(session, user, now)
    url, _ = parse_channel(channel)
    body = text.strip()
    if len(body) < 20:
        raise GameError("Расскажите чуть подробнее: о чём канал и как часто выходят посты.")
    application = CreatorApplication(
        user_id=user.id,
        channel=url,
        subscribers=subscribers,
        text=body[: economy.CREATOR_APPLICATION_MAX_CHARS],
    )
    session.add(application)
    await session.flush()
    return application


async def decide(
    session: AsyncSession, application_id: int, approve: bool, admin_tg_id: int, now: datetime
) -> tuple[CreatorApplication, Creator | None]:
    """Approve or decline once (the row is locked: two admins pressing at once is fine)."""
    application = await session.scalar(
        select(CreatorApplication).where(CreatorApplication.id == application_id).with_for_update()
    )
    if application is None:
        raise NotFound("Заявка не найдена.")
    if application.status != "pending":
        verdict = "одобрена" if application.status == "approved" else "отклонена"
        raise AlreadyDone(f"Заявка #{application.id} уже {verdict}.")
    application.status = "approved" if approve else "declined"
    application.decided_by_tg = admin_tg_id
    application.decided_at = now
    creator = None
    if approve:
        creator = await make_creator(session, application.user_id, application.channel)
        await notices.push(session, application.user_id, "creator_approved", creator_id=creator.id)
    else:
        await notices.push(session, application.user_id, "creator_declined")
    await session.flush()
    return application, creator


async def make_creator(session: AsyncSession, user_id: int, channel: str) -> Creator:
    """Create (or switch back on) the creator of a player; he gets the creator theme once."""
    from hockey_bot.game import themes

    url, handle = parse_channel(channel)
    user = await session.get(User, user_id)
    if user is None:
        raise NotFound("Игрок не найден.")
    creator = await by_user(session, user_id)
    if creator is None:
        creator = Creator(user_id=user_id, title=user.display_name[:64], handle=handle)
        session.add(creator)
    creator.channel_url = url
    creator.handle = handle
    creator.status = "active"
    await themes.grant(session, user_id, "creator", "creator")
    await session.flush()
    return creator


async def set_card(session: AsyncSession, creator_id: int, template_id: str) -> Creator:
    """Bind the creator's exclusive card and give it to the creator himself, once per card.
    The card is never a prize: nobody else can get it."""
    creator = await session.get(Creator, creator_id)
    if creator is None:
        raise NotFound("Креатор не найден.")
    tpl = await session.get(CardTemplate, template_id)
    if tpl is None:
        raise NotFound("Такой карточки нет в каталоге.")
    creator.card_template_id = tpl.id
    if await grant_once(session, creator.user_id, f"creator_card:{tpl.id}"):
        owner = await session.get(User, creator.user_id)
        got = await loot.grant(session, owner, "template", (tpl.id, 0), f"creator_card:{tpl.id}")
        await notices.push(session, owner.id, "creator_card", card=got.text if got else tpl.id)
    await session.flush()
    return creator


# --- prizes ------------------------------------------------------------------------------------


async def grant_reward(
    session: AsyncSession, user: User, kind: str, value: object, key: str
) -> str | None:
    """Pay one game-funded prize. Returns its text, or None if this key was paid before."""
    got = await loot.grant(session, user, kind, value, key)
    return got.text if got else None


def reward_title(kind: str, value: object) -> str:
    """How a prize reads before it is paid."""
    if kind == "coins":
        return f"{value} монет"
    if kind == "pack":
        return loot.pack_name(str(value))
    if kind == "card":
        return loot.pack_name(f"pick:{value}")
    return str(value)


# --- support -----------------------------------------------------------------------------------


async def attach_via_link(session: AsyncSession, user: User, creator_id: int) -> bool:
    """A creator's link: a brand-new account remembers the creator and supports him."""
    creator = await session.get(Creator, creator_id)
    if creator is None or creator.status != "active" or creator.user_id == user.id:
        return False
    fresh = user.side is None and user.matches_played == 0
    if fresh and user.came_via_creator_id is None:
        user.came_via_creator_id = creator.id
    if user.support_creator_id is None:
        user.support_creator_id = creator.id
        user.support_since = None  # the first choice can be changed at once
        await session.flush()
        return True
    await session.flush()
    return False


async def support(session: AsyncSession, user: User, creator_id: int, now: datetime) -> Creator:
    creator = await get(session, creator_id)
    if creator.user_id == user.id:
        raise GameError("Себя поддержать нельзя — позовите своих зрителей по ссылке из панели.")
    if user.support_creator_id == creator.id:
        raise AlreadyDone(f"Вы уже поддерживаете {creator.handle}.")
    lock = timedelta(days=economy.SUPPORT_LOCK_DAYS)
    if user.support_creator_id is not None and user.support_since is not None:
        if now - user.support_since < lock:
            again = user.support_since + lock + MSK
            raise GameError(f"Сменить креатора можно раз в неделю — с {again:%d.%m %H:%M} МСК.")
    user.support_creator_id = creator.id
    user.support_since = now
    await session.flush()
    return creator


async def on_match(session: AsyncSession, user: User, won: bool, now: datetime) -> int:
    """Points for the supported creator from one rewarded ranked/tournament match."""
    if user.support_creator_id is None or user.is_bot:
        return 0
    points = economy.SUPPORT_POINTS_WIN if won else economy.SUPPORT_POINTS_MATCH
    await session.execute(
        insert(CreatorPoints)
        .values(
            creator_id=user.support_creator_id,
            month=month_of(now),
            user_id=user.id,
            points=points,
        )
        .on_conflict_do_update(
            index_elements=["creator_id", "month", "user_id"],
            set_={"points": CreatorPoints.points + points},
        )
    )
    return points


@dataclass(frozen=True, slots=True)
class Standing:
    creator: Creator
    points: int
    supporters: int  # players who brought points this month


async def standings(session: AsyncSession, month: str) -> list[Standing]:
    rows = (
        await session.execute(
            select(
                Creator,
                func.coalesce(func.sum(CreatorPoints.points), 0),
                func.count(CreatorPoints.user_id),
            )
            .outerjoin(
                CreatorPoints,
                (CreatorPoints.creator_id == Creator.id) & (CreatorPoints.month == month),
            )
            .where(Creator.status == "active")
            .group_by(Creator.id)
            .order_by(func.coalesce(func.sum(CreatorPoints.points), 0).desc(), Creator.id)
        )
    ).all()
    return [Standing(c, int(p), int(n)) for c, p, n in rows]


async def supporters_count(session: AsyncSession, creator_id: int) -> int:
    return int(
        await session.scalar(
            select(func.count()).select_from(User).where(User.support_creator_id == creator_id)
        )
        or 0
    )


@dataclass(frozen=True, slots=True)
class PanelStats:
    supporters: int
    month_points: int
    place: int | None
    creators: int
    joined: int  # accounts that came by the creator's link
    joined_playing: int  # of them, played 3+ matches


async def panel_stats(session: AsyncSession, creator: Creator, now: datetime) -> PanelStats:
    table = await standings(session, month_of(now))
    place = next((i + 1 for i, s in enumerate(table) if s.creator.id == creator.id), None)
    mine = next((s for s in table if s.creator.id == creator.id), None)
    joined = await session.scalar(
        select(func.count()).select_from(User).where(User.came_via_creator_id == creator.id)
    )
    playing = await session.scalar(
        select(func.count())
        .select_from(User)
        .where(User.came_via_creator_id == creator.id, User.matches_played >= 3)
    )
    return PanelStats(
        supporters=await supporters_count(session, creator.id),
        month_points=mine.points if mine else 0,
        place=place if mine and mine.points > 0 else None,
        creators=len(table),
        joined=int(joined or 0),
        joined_playing=int(playing or 0),
    )


async def settle_month(session: AsyncSession, now: datetime) -> bool:
    """Pay last month's results once (the runner calls this; a settings row marks it done)."""
    month = previous_month(now)
    key = f"creators:settled:{month}"
    inserted = await session.scalar(
        insert(AppSetting)
        .values(key=key, value={"at": now.isoformat()})
        .on_conflict_do_nothing()
        .returning(AppSetting.key)
    )
    if inserted is None:
        return False
    table = [s for s in await standings(session, month) if s.points > 0]
    for place, (standing, rewards) in enumerate(
        zip(table, economy.SUPPORT_MONTH_TOP, strict=False), start=1
    ):
        owner = await session.get(User, standing.creator.user_id)
        got = []
        for i, (kind, value) in enumerate(rewards):
            text = await grant_reward(session, owner, kind, value, f"support:{month}:top:{i}")
            if text:
                got.append(text)
        await notices.push(
            session,
            owner.id,
            "support_top",
            month=month,
            place=place,
            points=standing.points,
            rewards=got,
        )
    if table:
        winner = table[0].creator
        fans = (
            await session.scalars(
                select(CreatorPoints.user_id).where(
                    CreatorPoints.creator_id == winner.id,
                    CreatorPoints.month == month,
                    CreatorPoints.points >= economy.SUPPORT_FAN_MIN_POINTS,
                )
            )
        ).all()
        for fan_id in fans:
            fan = await session.get(User, fan_id)
            got = []
            for i, (kind, value) in enumerate(economy.SUPPORT_FAN_REWARD):
                text = await grant_reward(session, fan, kind, value, f"support:{month}:fan:{i}")
                if text:
                    got.append(text)
            if got:
                await notices.push(
                    session, fan.id, "support_fan", month=month, creator_id=winner.id, rewards=got
                )
    return True


async def require_creator(session: AsyncSession, user_id: int) -> Creator:
    creator = await active_by_user(session, user_id)
    if creator is None:
        raise Forbidden("Это раздел официальных креаторов. Подать заявку: меню → «Креаторы».")
    return creator
