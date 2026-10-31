"""FACEOFF MAKE: one work per player and contest, replace, take down, winner, the screens."""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta

import pytest

from hockey_bot.bot import announce, keyboards
from hockey_bot.bot.handlers import make as screens
from hockey_bot.db.models import User
from hockey_bot.game import economy, make
from hockey_bot.game.errors import GameError
from hockey_bot.paths import project_root

from .test_game_services import new_player

FIRST = economy.MAKE_CONTESTS[0]
DURING = datetime.fromisoformat(FIRST["start"]) + timedelta(days=3)
AFTER = datetime.fromisoformat(FIRST["end"]) + timedelta(days=1)


def test_the_first_contest_window():
    assert make.current(DURING)["key"] == "ny27" and make.is_open(make.current(DURING), DURING)
    assert make.deadline(FIRST) == "30.11"
    review = make.current(AFTER)
    assert review is FIRST and not make.is_open(review, AFTER)  # the result is still shown
    later = AFTER + timedelta(days=economy.MAKE_REVIEW_DAYS)
    assert make.current(later) is None
    assert (project_root() / "data" / FIRST["template"]).is_file()


def test_screens_and_buttons():
    open_view = make.View(FIRST, True, 3, None, [])
    text = screens.screen_text(open_view)
    assert "Новогодний шаблон" in text and "30.11" in text and "Работ прислано: <b>3</b>" in text
    kb = str(screens.screen_kb(open_view))
    assert "mk_send" in kb and "mk_tpl" in kb and "mk_g_0" in kb
    closed = make.View(FIRST, False, 3, None, ["Анна"])
    assert "Победитель: <b>Анна</b>" in screens.screen_text(closed)
    assert "mk_send" not in str(screens.screen_kb(closed))
    assert "Сейчас конкурса нет" in screens.screen_text(make.View(None, False, 0, None, []))
    nav = str(screens.gallery_kb(0, 3))
    assert "mk_n_1" in nav and "mk_n_-1" not in nav
    assert "m:make" in str(keyboards.more_menu())
    assert "FACEOFF MAKE" in [b.text for b in keyboards._event_buttons(DURING)]


def test_the_launch_post_goes_to_every_player():
    post = next(p for p in announce.POSTS if p.code == "make_launch")
    assert post.dm and post.public_buttons is None and post.at is None  # the channel has its own
    assert (project_root() / "data" / post.image).is_file()
    text = post.text()
    assert "FACEOFF MAKE" in text and "Новогодний шаблон" in text
    assert len(re.sub(r"<[^>]+>", "", text)) <= 1024
    bare = re.sub(r"<tg-emoji[^>]*>.*?</tg-emoji>", "", text)
    assert not re.findall(r"[\U0001F000-\U0001FAFF☀-➿]", bare)
    first_timed = next(i for i, p in enumerate(announce.POSTS) if p.at)
    assert announce.POSTS.index(post) < first_timed  # not stuck behind a timed post


@pytest.mark.db
async def test_one_work_per_player_replace_remove_winner(session_factory):
    sf = session_factory
    a = await new_player(sf, 8801)
    b = await new_player(sf, 8802)
    async with sf() as s, s.begin():
        user_a = await s.get(User, a)
        entry, replaced = await make.submit(s, user_a, "P1", "F1", DURING)
        assert not replaced
        again, replaced = await make.submit(s, user_a, "P2", "F2", DURING)
        assert replaced and again.id == entry.id and again.photo_id == "P2"
        user_b = await s.get(User, b)
        other, _ = await make.submit(s, user_b, "P3", "F3", DURING)
        with pytest.raises(GameError):
            await make.submit(s, user_a, "P4", "F4", AFTER)  # closed
    async with sf() as s:
        works = await make.gallery(s, "ny27")
        assert [e.photo_id for e, _ in works] == ["P2", "P3"]
        view = await make.view(s, a, DURING)
        assert view.entries == 2 and view.mine.photo_id == "P2" and view.open
    async with sf() as s, s.begin():
        await make.remove(s, 1, other.id)
        with pytest.raises(GameError):
            await make.submit(s, await s.get(User, b), "P5", "F5", DURING)  # taken down
        _, author, fresh = await make.pick_winner(s, 1, entry.id)
        assert fresh and author.id == a
        _, _, fresh = await make.pick_winner(s, 1, entry.id)
        assert not fresh  # a repeat changes nothing
        with pytest.raises(GameError):
            await make.pick_winner(s, 1, other.id)
        with pytest.raises(GameError):
            await make.submit(s, await s.get(User, a), "P6", "F6", DURING)  # the winner stays
    async with sf() as s:
        assert [e.id for e, _ in await make.gallery(s, "ny27")] == [entry.id]
        view = await make.view(s, b, AFTER)
        assert view.winners and view.mine.status == "removed"


@pytest.mark.db
async def test_waiting_for_the_picture(session_factory):
    sf = session_factory
    uid = await new_player(sf, 8810)
    now = datetime.now(UTC)
    async with sf() as s, s.begin():
        assert not await make.asking(s, uid, now)
        await make.ask(s, uid, now)
        assert await make.asking(s, uid, now)
        assert not await make.asking(s, uid, now + timedelta(minutes=economy.MAKE_INPUT_MINUTES))
        await make.stop_asking(s, uid)
        assert not await make.asking(s, uid, now)


@pytest.mark.db
async def test_a_work_through_the_bot(session_factory, monkeypatch):
    from aiogram.types import Update

    from .test_e2e_bot import make_world, onboard

    now = datetime.now(UTC)
    contest = {
        **FIRST,
        "start": (now - timedelta(days=1)).isoformat(),
        "end": (now + timedelta(days=5)).isoformat(),
    }
    monkeypatch.setattr(economy, "MAKE_CONTESTS", (contest,))
    tg, bot, dp, runner, settings = await make_world(session_factory)
    try:
        anna = await onboard(tg, dp, bot, 9971, "Анна", "Играть за НХЛ")
        await anna.send("/menu")
        await anna.press_button("Ещё…", tg.last(9971))
        await anna.press_button("FACEOFF MAKE", tg.last(9971))
        assert "Новогодний шаблон" in tg.last(9971).text
        await anna.press_button("Скачать шаблон", tg.last(9971))
        assert tg.documents and tg.documents[-1].chat_id == 9971
        await anna.press_button("Отправить работу", tg.last(9971))
        assert "Отправьте работу" in tg.last(9971).text
        photo = {
            "update_id": next(tg._updates),
            "message": {
                "message_id": next(tg._ids),
                "date": int(now.timestamp()),
                "chat": {"id": 9971, "type": "private"},
                "from": anna._user(),
                "photo": [
                    {"file_id": "work-1", "file_unique_id": "w1", "width": 900, "height": 1260}
                ],
            },
        }
        await dp.feed_update(bot, Update.model_validate(photo, context={"bot": bot}))
        assert "Работа принята" in tg.last(9971).text
        admin_notice = tg.last(999)
        assert "FACEOFF MAKE" in admin_notice.text and admin_notice.find_button("Победитель")
        # a player cannot press the admins' buttons
        data = admin_notice.find_button("Победитель")
        assert await anna.press(tg.last(9971), data) == "Только для администраторов."
        async with session_factory() as s:
            view = await make.view(s, (await s.scalar(_uid(9971))), now)
        assert view.entries == 1 and view.mine.photo_id == "work-1"
    finally:
        await runner.stop()


def _uid(tg_id: int):
    from sqlalchemy import select

    return select(User.id).where(User.tg_id == tg_id)
