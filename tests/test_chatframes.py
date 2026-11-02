"""FACEOFF frames in group chats: the caption, the frame picture, sticker packs and the button."""

from __future__ import annotations

from io import BytesIO
from types import SimpleNamespace

import pytest
from PIL import Image

from hockey_bot.bot import chatframes as chat
from hockey_bot.bot import rendering_frame
from hockey_bot.game import chatframes
from hockey_bot.game.errors import GameError

BOT = "nhlplay_bot"


def photo(color=(255, 79, 163), size=(800, 400)) -> bytes:
    out = BytesIO()
    Image.new("RGB", size, color).save(out, "JPEG")
    return out.getvalue()


def test_caption_and_pack_names():
    assert chatframes.caption_text(f"@{BOT}  Когда   выиграл\n\nв ОТ", BOT) == "Когда выиграл\nв ОТ"
    assert chatframes.caption_text("@NHLPLAY_BOT мем", BOT) == "мем"
    assert len(chatframes.caption_text("а" * 500, BOT)) == chatframes.MAX_TEXT
    assert chatframes.pack_name(42, 1, BOT) == "fo42_1_by_nhlplay_bot"
    assert chatframes.pack_title("Мемы чата", BOT) == "Мемы чата (@nhlplay_bot)"
    long = chatframes.pack_title("x" * 100, BOT)
    assert len(long) == chatframes.TITLE_LIMIT and long.endswith("… (@nhlplay_bot)")
    with pytest.raises(GameError):
        chatframes.pack_title("   ", BOT)
    full = [{"number": n} for n in range(1, chatframes.MAX_PACKS + 1)]
    assert chatframes.next_number(full[:2]) == 3
    with pytest.raises(GameError):
        chatframes.next_number(full)


def test_the_frame_keeps_proportions():
    picture = Image.open(BytesIO(rendering_frame.render(photo(), "Подпись\nвторая строка")))
    assert picture.size == (rendering_frame.W, rendering_frame.H)
    x0, y0, x1, y1 = rendering_frame.WINDOW
    # a wide photo fills the whole window (cut at the sides, not stretched or letterboxed)
    for xy in ((x0 + 5, y0 + 5), (x1 - 5, y1 - 5), ((x0 + x1) // 2, (y0 + y1) // 2)):
        r, g, b = picture.getpixel(xy)
        assert r > 230 and 50 < g < 110 and 130 < b < 190, xy
    assert picture.getpixel((5, 5)) == (0, 0, 0)  # the black around the frame
    assert picture.getpixel((300, 1200)) == (0, 0, 0)  # under the caption
    caption = picture.crop((0, y1 + 10, rendering_frame.W, rendering_frame.H))
    assert caption.convert("L").getextrema()[1] > 200  # the white text is there
    sticker = Image.open(BytesIO(rendering_frame.sticker(rendering_frame.render(photo(), ""))))
    assert max(sticker.size) == 512 and sticker.format == "PNG"
    transparent = BytesIO()
    Image.new("RGBA", (300, 300), (0, 0, 0, 0)).save(transparent, "PNG")
    clear = Image.open(BytesIO(rendering_frame.render(transparent.getvalue(), "")))
    assert clear.getpixel(((x0 + x1) // 2, (y0 + y1) // 2)) == (255, 255, 255)


def test_commands_and_mentions():
    def msg(text, entities=None):
        return SimpleNamespace(text=text, caption=None, entities=entities, caption_entities=None)

    assert chat._command(msg("/newpack Мемы"), BOT) == ("newpack", "Мемы")
    assert chat._command(msg(f"/mypacks@{BOT}"), BOT) == ("mypacks", "")
    assert chat._command(msg("/newpack@other_bot x"), BOT) is None
    assert chat._command(msg("/start"), BOT) is None
    mention = SimpleNamespace(type="mention", extract_from=lambda t: t[0:12])
    assert chat._mentions(msg(f"@{BOT} привет", [mention]), BOT)
    other = SimpleNamespace(type="mention", extract_from=lambda t: "@someone")
    assert not chat._mentions(msg("@someone привет", [other]), BOT)


async def test_packs_are_remembered(session_factory):
    sf = session_factory
    async with sf() as s, s.begin():
        assert await chatframes.current(s, 7) is None
        a = {"name": chatframes.pack_name(7, 1, BOT), "title": "A (@nhlplay_bot)", "number": 1}
        b = {"name": chatframes.pack_name(7, 2, BOT), "title": "B (@nhlplay_bot)", "number": 2}
        await chatframes.remember_pack(s, 7, a)
        await chatframes.remember_pack(s, 7, b)
        assert (await chatframes.current(s, 7))["name"] == b["name"]
        assert [p["number"] for p in await chatframes.packs(s, 7)] == [1, 2]
        assert (await chatframes.choose(s, 7, 1))["name"] == a["name"]
        with pytest.raises(GameError):
            await chatframes.choose(s, 7, 9)
        assert await chatframes.claim_add(s, a["name"], -100123, 55)
        assert not await chatframes.claim_add(s, a["name"], -100123, 55)
        assert await chatframes.added(s, a["name"], -100123, 55)
        await chatframes.release_add(s, a["name"], -100123, 55)
        assert await chatframes.claim_add(s, a["name"], -100123, 55)


class FakeBot:
    id = 999

    def __init__(self, picture: bytes, refuse: str | None = None):
        self.picture, self.refuse = picture, refuse
        self.sets: dict[str, list] = {}

    async def download(self, file_id):
        return BytesIO(self.picture)

    async def create_new_sticker_set(self, user_id, name, title, stickers, sticker_type):
        if self.refuse:
            raise RuntimeError(self.refuse)
        self.sets[name] = list(stickers)

    async def add_sticker_to_set(self, user_id, name, sticker):
        self.sets[name].append(sticker)


def frame_message(bot, message_id=10):
    return SimpleNamespace(
        photo=[SimpleNamespace(file_id="f", file_size=1000)],
        from_user=SimpleNamespace(id=bot.id),
        chat=SimpleNamespace(id=-100500, type="supergroup"),
        message_id=message_id,
    )


def command_message(bot, uid, reply_to):
    replies: list[str] = []

    async def reply(text, **kwargs):
        replies.append(text)

    return SimpleNamespace(
        bot=bot, from_user=SimpleNamespace(id=uid), reply_to_message=reply_to, reply=reply
    ), replies


def press(bot, uid, frame):
    answers: list[str] = []

    async def answer(text=None, show_alert=False):
        answers.append(text)

    return SimpleNamespace(
        bot=bot, from_user=SimpleNamespace(id=uid), message=frame, answer=answer
    ), answers


async def test_new_pack_and_the_button(session_factory):
    sf = session_factory
    bot = FakeBot(rendering_frame.render(photo(), "кадр"))
    frames = chat.ChatFrames(sf, BOT)
    first, second = frame_message(bot, 10), frame_message(bot, 11)
    query, answers = press(bot, 77, second)
    await frames._add(query)
    assert "нет пака" in answers[-1]
    message, replies = command_message(bot, 77, first)
    await frames._command(message, "newpack", "Мемы чата")
    name = chatframes.pack_name(77, 1, BOT)
    assert "создан" in replies[-1] and name in replies[-1] and len(bot.sets[name]) == 1
    await frames._add(press(bot, 77, first)[0])  # the first frame is in the pack already
    assert len(bot.sets[name]) == 1
    query, answers = press(bot, 77, second)
    await frames._add(query)
    await frames._add(query)  # a repeated press
    assert len(bot.sets[name]) == 2 and "уже" in answers[-1]
    message, replies = command_message(bot, 77, None)
    await frames._command(message, "newpack", "Ещё")
    assert "Ответьте этой командой на кадр" in replies[-1]
    await frames._command(message, "mypacks", "")
    assert "Мемы чата (@nhlplay_bot)" in replies[-1] and "текущий" in replies[-1]


async def test_a_person_who_never_started_the_bot(session_factory):
    bot = FakeBot(rendering_frame.render(photo(), ""), refuse="Bad Request: PEER_ID_INVALID")
    frames = chat.ChatFrames(session_factory, BOT)
    message, replies = command_message(bot, 78, frame_message(bot))
    await frames._command(message, "newpack", "Пак")
    assert "нажмите «Старт»" in replies[-1]
    async with session_factory() as s:
        assert await chatframes.current(s, 78) is None
