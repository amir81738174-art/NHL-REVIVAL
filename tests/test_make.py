"""FACEOFF MAKE: up to five works per player, delete own, take down, winner, the screens."""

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


def test_the_contests_one_after_another():
    assert make.current(DURING)["key"] == "ny27" and make.is_open(make.current(DURING), DURING)
    assert make.deadline(FIRST) == "10.11 19:00 МСК"  # closed early by the owner
    free = make.by_key("free1")
    between = datetime.fromisoformat(FIRST["end"]) + timedelta(hours=1)  # before 11.11 10:00
    assert make.current(between) is FIRST and not make.is_open(FIRST, between)
    start = datetime.fromisoformat(free["start"])
    assert make.current(start) is free and make.is_open(free, start)  # the later one is shown
    assert make.deadline(free) == "13.11 10:00 МСК" and free["participation_coins"] == 1000
    later = datetime.fromisoformat(free["end"]) + timedelta(days=economy.MAKE_REVIEW_DAYS)
    assert make.current(later) is None
    for c in economy.MAKE_CONTESTS:
        assert (project_root() / "data" / c["template"]).is_file()


def test_the_free_theme_post_and_screen():
    post = next(p for p in announce.POSTS if p.code == "make_free1")
    text = post.text()
    assert "Свободная тема" in text and "300 звёзд" in text and "1000 монет" in text
    assert len(re.sub(r"<[^>]+>", "", text)) <= 1024
    assert post.at == make.by_key("free1")["start"]  # goes out at the start
    timed = [p.at for p in announce.POSTS if p.at]
    assert timed == sorted(timed)  # timed posts wait in time order: none blocks an earlier one
    screen = screens.screen_text(make.View(make.by_key("free1"), True, 0, [], []))
    assert "За участие — 1000 монет" in screen and "Тема — любая" in screen
    assert "свой шаблон карточки" in screen


def test_screens_and_buttons():
    open_view = make.View(FIRST, True, 3, [], [])
    text = screens.screen_text(open_view)
    assert "Новогодний шаблон" in text and "10.11" in text and "Работ прислано: <b>3</b>" in text
    kb = str(screens.screen_kb(open_view))
    assert "mk_send" in kb and "mk_tpl" in kb and "mk_g_0" in kb
    closed = make.View(FIRST, False, 3, [], ["Анна"])
    assert "Победитель: <b>Анна</b>" in screens.screen_text(closed)
    assert "mk_send" not in str(screens.screen_kb(closed))
    assert "Сейчас конкурса нет" in screens.screen_text(make.View(None, False, 0, [], []))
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
async def test_five_works_delete_remove_winner(session_factory, monkeypatch):
    monkeypatch.setattr(economy, "MAKE_CONTESTS", (FIRST,))  # one contest: «after» is closed
    sf = session_factory
    a = await new_player(sf, 8801)
    b = await new_player(sf, 8802)
    limit = economy.MAKE_MAX_WORKS
    async with sf() as s, s.begin():
        user_a = await s.get(User, a)
        works = []
        for i in range(limit):
            entry, used = await make.submit(s, user_a, f"P{i}", f"F{i}", DURING)
            assert used == i + 1
            works.append(entry)
        with pytest.raises(GameError):
            await make.submit(s, user_a, "P9", "F9", DURING)  # all places taken
        other, _ = await make.submit(s, await s.get(User, b), "Q1", "G1", DURING)
        with pytest.raises(GameError):
            await make.submit(s, await s.get(User, b), "Q2", "G2", AFTER)  # closed
    async with sf() as s:
        view = await make.view(s, a, DURING)
        assert view.entries == limit + 1 and view.used == limit and not view.can_send
    async with sf() as s, s.begin():
        with pytest.raises(GameError):
            await make.delete_own(s, b, works[0].id, DURING)  # not his work
        await make.delete_own(s, a, works[0].id, DURING)  # frees a place
        _, used = await make.submit(s, await s.get(User, a), "P10", "F10", DURING)
        assert used == limit
        with pytest.raises(GameError):
            await make.delete_own(s, a, works[1].id, AFTER)  # the contest is closed
        await make.remove(s, 1, works[1].id)  # taken down: the place stays taken
        with pytest.raises(GameError):
            await make.submit(s, await s.get(User, a), "P11", "F11", DURING)
        with pytest.raises(GameError):
            await make.delete_own(s, a, works[1].id, DURING)
        _, author, fresh = await make.pick_winner(s, 1, works[2].id)
        assert fresh and author.id == a
        _, _, fresh = await make.pick_winner(s, 1, works[2].id)
        assert not fresh  # a repeat changes nothing
        with pytest.raises(GameError):
            await make.pick_winner(s, 1, works[1].id)  # taken down
        with pytest.raises(GameError):
            await make.delete_own(s, a, works[2].id, DURING)  # the winner stays
    async with sf() as s:
        shown = [e.photo_id for e, _ in await make.gallery(s, "ny27")]
        assert shown == ["P2", "P3", "P4", "Q1", "P10"]  # deleted and taken down are not shown
        view = await make.view(s, a, AFTER)
        assert view.winners == [view.winners[0]] and len(view.mine) == limit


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
        assert view.entries == 1 and view.mine[0].photo_id == "work-1"
        # the waiting goes on: a second picture is a second work
        photo["update_id"], photo["message"]["message_id"] = next(tg._updates), next(tg._ids)
        photo["message"]["photo"][0]["file_id"] = "work-2"
        await dp.feed_update(bot, Update.model_validate(photo, context={"bot": bot}))
        assert "2 из 5" in tg.last(9971).text
        await anna.press_button("FACEOFF MAKE", tg.last(9971))
        await anna.press_button("Мои работы", tg.last(9971))
        assert "Работа 1 из 2" in tg.last(9971).text
        assert await anna.press_button("Удалить работу", tg.last(9971)) == "Работа удалена"
        async with session_factory() as s:
            view = await make.view(s, (await s.scalar(_uid(9971))), now)
        assert [e.photo_id for e in view.mine] == ["work-2"]
    finally:
        await runner.stop()


def _uid(tg_id: int):
    from sqlalchemy import select

    return select(User.id).where(User.tg_id == tg_id)


@pytest.mark.db
async def test_participants_get_their_coins_once(session_factory):
    from sqlalchemy import func, select

    from hockey_bot.db.models import CoinLedger, Notice

    sf = session_factory
    free = make.by_key("free1")
    during = datetime.fromisoformat(free["start"]) + timedelta(hours=1)
    after = datetime.fromisoformat(free["end"]) + timedelta(minutes=1)
    a = await new_player(sf, 8901)
    b = await new_player(sf, 8902)
    c = await new_player(sf, 8903)
    async with sf() as s, s.begin():
        await make.submit(s, await s.get(User, a), "p1", "f1", during)
        await make.submit(s, await s.get(User, a), "p2", "f2", during)
        taken_down, _ = await make.submit(s, await s.get(User, b), "p3", "f3", during)
        taken_down.status = "removed"  # an admin took b's only work down: no coins
    async with sf() as s, s.begin():
        assert await make.pay_participants(s, during) == 0  # not before the end
        coins = {uid: (await s.get(User, uid)).coins for uid in (a, b, c)}
        assert await make.pay_participants(s, after) == 1
        assert await make.pay_participants(s, after) == 0  # once
    async with sf() as s:
        assert (await s.get(User, a)).coins == coins[a] + 1000
        assert (await s.get(User, b)).coins == coins[b]
        assert (await s.get(User, c)).coins == coins[c]
        rows = await s.scalar(
            select(func.count()).where(CoinLedger.source_key == "make:free1:part")
        )
        assert rows == 1
        assert await s.scalar(select(func.count()).where(Notice.kind == "make_part")) == 1
