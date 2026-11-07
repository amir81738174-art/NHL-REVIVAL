"""The greeting of newcomers in our chat: one per join, bots skipped, the old one removed."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

from hockey_bot.bot import chatwelcome
from hockey_bot.game import elite


class FakeBot:
    def __init__(self):
        self.deleted: list[int] = []

    async def delete_message(self, chat, message_id):
        self.deleted.append(message_id)


def join(bot, sent, people, chat="nhl_card", chat_id=-100):
    async def answer(text, **kw):
        sent.append((text, kw["reply_markup"]))
        return SimpleNamespace(message_id=len(sent))

    event = SimpleNamespace(
        new_chat_members=[SimpleNamespace(id=i, first_name=n, is_bot=b) for i, n, b in people],
        chat=SimpleNamespace(id=chat_id, username=chat),
        bot=bot,
        answer=answer,
    )
    return event


async def test_newcomers_are_greeted_once(monkeypatch):
    monkeypatch.setattr(chatwelcome, "chat_username", lambda: "nhl_card")
    bot, sent, passed = FakeBot(), [], []
    welcome = chatwelcome.ChatWelcome("nhlplay_bot")

    async def handler(event, data):
        passed.append(event)

    m = chatwelcome.ChatWelcome.__call__
    await m(welcome, handler, _event(bot, sent, [(1, "Аня", False), (2, "Bot", True)]), {})
    assert len(sent) == 1 and "Аня" in sent[0][0] and "Bot" not in sent[0][0]
    button = sent[0][1].inline_keyboard[0][0]
    assert button.url == "https://t.me/nhlplay_bot" and len(passed) == 1
    await m(welcome, handler, _event(bot, sent, [(3, "Вова", False)]), {})
    assert len(sent) == 2 and bot.deleted == [1]  # the previous greeting is removed
    await m(welcome, handler, _event(bot, sent, [(4, "Робот", True)]), {})
    assert len(sent) == 2  # only bots joined
    await m(welcome, handler, _event(bot, sent, [(5, "Петя", False)], chat="other"), {})
    assert len(sent) == 2 and len(passed) == 4  # another chat: nothing, but it goes on


def _event(bot, sent, people, chat="nhl_card"):
    return join(bot, sent, people, chat)


def test_the_text():
    many = [(i, f"Игрок {i}") for i in range(8)]
    text = chatwelcome.welcome_text(many, datetime(2026, 11, 10, tzinfo=UTC))
    assert "Игрок 4" in text and "Игрок 5" not in text and "и ещё 3" in text
    assert "tg://user?id=0" in text and "Элита" not in text
    during = elite.START + timedelta(hours=1)
    assert "Элита FACEOFF" in chatwelcome.welcome_text([(1, "<b>x</b>")], during)
    assert "&lt;b&gt;x" in chatwelcome.welcome_text([(1, "<b>x</b>")], during)
