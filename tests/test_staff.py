"""FACEOFF team cards: OVR follows the strongest card, one card per member, untradable."""

from __future__ import annotations

from sqlalchemy import func, select

from hockey_bot.bot.creator_texts import notice
from hockey_bot.bot.rendering import asset_name
from hockey_bot.db.models import Notice, User, UserCard
from hockey_bot.game import economy, staff, trades
from hockey_bot.game.catalog_sync import load_catalog_file
from hockey_bot.paths import project_root

from .test_game_services import new_player

OWNER = "staff:NHL_COLORADO_88_NECAS"


def test_ratings_follow_the_strongest_card():
    cards = load_catalog_file()["cards"]
    top = staff.top_ovr(cards)
    by_id = {c["id"]: c for c in cards}
    for template_id, (role, _tg) in economy.STAFF_CARDS.items():
        card = by_id[template_id]
        assert card["collection"] == staff.COLLECTION
        # a stronger card joined the catalog: run scripts/build_staff_cards.py
        assert card["base_ovr"] == staff.rating(role, top) == card["rendered_ovr"]
        assert card["stats"] == staff.stats(role, card["base_ovr"])
        for level in range(economy.MAX_LEVEL + 1):
            assert (project_root() / "data/season_cards" / asset_name(template_id, level)).is_file()
    assert by_id[OWNER]["base_ovr"] == top
    assert staff.rating("head_admin", 81) == 78 and staff.rating("admin", 81) == 77
    assert staff.rating("recruiter", 81) == staff.rating("tester", 81) == 76


def test_staff_cards_cannot_be_traded():
    assert staff.COLLECTION in economy.TRADE_LOCKED_COLLECTIONS
    assert set(economy.STAFF_ROLES) == {"owner", "head_admin", "admin", "recruiter", "tester"}


async def test_member_gets_his_card_once_at_the_role_level(session_factory, monkeypatch):
    sf = session_factory
    uid = await new_player(sf, 7101)
    other = await new_player(sf, 7102)
    monkeypatch.setitem(economy.STAFF_CARDS, OWNER, ("owner", 7101))
    for _ in range(2):
        async with sf() as s, s.begin():
            await staff.grant_due(s)
    async with sf() as s:
        cards = (await s.scalars(select(UserCard).where(UserCard.template_id == OWNER))).all()
        assert [(c.user_id, c.level) for c in cards] == [(uid, economy.MAX_LEVEL)]
        tradable = await trades.tradable_cards(s, await s.get(User, uid))
        assert all(c.template_id != OWNER for c in tradable)
        sent = (await s.scalars(select(Notice).where(Notice.kind == "staff_card"))).all()
        assert [n.user_id for n in sent] == [uid]
        assert "OWNER" in notice("staff_card", sent[0].payload, None, None, None, {})
        theirs = select(func.count()).where(UserCard.user_id == other)
        assert await s.scalar(theirs.where(UserCard.template_id == OWNER)) == 0
        from hockey_bot.game import themes

        assert await themes.owned(s, uid) == [staff.STAFF_THEME]  # the team theme, switched on
        assert (await s.get(User, uid)).theme == staff.STAFF_THEME
        assert await themes.owned(s, other) == []


async def test_unbound_cards_go_to_nobody(session_factory, monkeypatch):
    sf = session_factory
    await new_player(sf, 7103)
    monkeypatch.setitem(economy.STAFF_CARDS, OWNER, ("owner", None))
    async with sf() as s, s.begin():
        assert await staff.grant_due(s) == 0


async def test_the_welcome_shows_the_card_itself():
    from types import SimpleNamespace

    from hockey_bot.bot import creator_texts
    from hockey_bot.bot.notifier import TelegramNotifier
    from hockey_bot.bot.rendering import card_picture

    payload = {
        "card": "Martin Necas · Staff · OVR 88",
        "role": "owner",
        "template": OWNER,
        "level": 5,
    }
    text = creator_texts.staff_card_text(payload)
    assert "Добро пожаловать в команду FACEOFF" in text and "OWNER" in text
    assert "Команда FACEOFF" in text
    assert card_picture(OWNER, 5)[:2] == b"\xff\xd8"  # the shipped JPEG of the level
    sent = []

    async def send_photo(chat, photo, **kwargs):
        sent.append((chat, kwargs["reply_markup"]))

    notifier = TelegramNotifier(SimpleNamespace(send_photo=send_photo), None)
    await notifier._staff_card(42, payload)
    chat, markup = sent[0]
    assert chat == 42
    assert [b.text for row in markup.inline_keyboard for b in row] == [
        "Открыть коллекцию",
        "Оформление",
    ]
