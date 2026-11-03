"""The opponent's line before a match: the cards of the frozen match lineup, the picture."""

from __future__ import annotations

import random
from datetime import UTC, datetime
from io import BytesIO

from PIL import Image

from hockey_bot.bot import rendering, texts
from hockey_bot.db.models import Match, User
from hockey_bot.game import bots
from hockey_bot.game.matches import rival_line
from hockey_bot.sim.types import Side

from .test_game_services import TIMING, new_player


async def test_the_rival_line_is_the_frozen_one(session_factory):
    sf = session_factory
    uid = await new_player(sf, 9101)
    now = datetime.now(UTC)
    async with sf() as s, s.begin():
        match = await bots.start_match(s, uid, TIMING, now, random.Random(4))
        mid = match.id
    async with sf() as s:
        match = await s.get(Match, mid)
        me = Side.HOME if match.home_user_id == uid else Side.AWAY
        opponent, line, strength = await rival_line(s, match, me)
        assert opponent.is_bot and opponent.id != uid
        assert [slot for slot, _ in line] == ["LW", "C", "RW", "LD", "RD", "G"]
        assert all(card is not None for _, card in line) and strength
        frozen = {
            p["slot"]: p["template"]
            for p in (match.away_lineup if me is Side.HOME else match.home_lineup)
        }
        assert {slot: card.template_id for slot, card in line} == frozen
        mine, _, _ = await rival_line(s, match, me.other)  # the bot's view: me
        assert mine.id == uid
    text = texts.rival_text(opponent, strength)
    assert "Состав соперника" in text and "Сила звена" in text and "рейтинг" not in text
    assert match.stage == 1  # a new match: show_rivals must fire at this stage
    picture = Image.open(BytesIO(rendering.render_cards(text, line, "rival")))
    assert picture.width == rendering.WIDTH and picture.height > 1500


async def test_a_missing_card_leaves_an_empty_slot(session_factory):
    sf = session_factory
    a, b = await new_player(sf, 9102), await new_player(sf, 9103)
    async with sf() as s:
        user = await s.get(User, b)
        fake = type("M", (), {})()
        fake.home_user_id, fake.away_user_id = a, b
        fake.home_lineup, fake.away_lineup = [], [{"slot": "C", "card_id": "999999"}]
        opponent, line, strength = await rival_line(s, fake, Side.HOME)
        assert opponent.id == user.id and all(card is None for _, card in line)
        assert strength is None
    assert "неполный" in texts.rival_text(opponent, None)


async def test_the_notifier_sends_the_rival_line_at_the_start(session_factory):
    from types import SimpleNamespace

    from hockey_bot.bot.notifier import TelegramNotifier

    sf = session_factory
    uid = await new_player(sf, 9104)
    async with sf() as s, s.begin():
        mid = (await bots.start_match(s, uid, TIMING, datetime.now(UTC), random.Random(5))).id
    sent = []

    async def send_photo(chat, photo, caption=None, **kwargs):
        sent.append((chat, caption))

    notifier = TelegramNotifier(SimpleNamespace(send_photo=send_photo), sf)
    await notifier.show_rivals(mid)
    assert [chat for chat, _ in sent] == [9104]  # the person, never the bot
    assert "Состав соперника" in sent[0][1]
