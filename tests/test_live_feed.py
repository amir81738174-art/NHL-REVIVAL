"""The match broadcast: one edited «Эфир» message per segment, a goal is its own message."""

from __future__ import annotations

from types import SimpleNamespace

from hockey_bot.bot import texts
from hockey_bot.bot.notifier import TelegramNotifier
from hockey_bot.sim.types import Side, SimEvent


class FakeBot:
    def __init__(self):
        self.sent: list[tuple[int, str, bool]] = []
        self.edits: list[tuple[int, str]] = []

    async def send_message(self, chat_id, text, reply_markup=None, disable_notification=False):
        self.sent.append((len(self.sent) + 100, text, disable_notification))
        return SimpleNamespace(message_id=self.sent[-1][0])

    async def edit_message_text(self, text, chat_id, message_id):
        self.edits.append((message_id, text))


def ev(kind, side=Side.HOME, minute=1.0, **kw):
    return SimEvent(minute, kind, side, player="Макдэвид", **kw)


async def test_a_segment_is_one_feed_and_goals_apart():
    bot = FakeBot()
    notifier = TelegramNotifier(bot, None)
    match = SimpleNamespace(id=1, playback={"segment_index": 0}, segment_index=0)
    names = {Side.HOME: "Я", Side.AWAY: "Он"}
    first = [ev("c_faceoff"), ev("c_shot"), ev("save", Side.AWAY)]
    await notifier._feed(match, Side.HOME, 5, first, names)
    await notifier._feed(match, Side.HOME, 5, [ev("c_hit")], names)  # the next tick: an edit
    goal = ev("goal", minute=4.0, score=(1, 0))
    await notifier._feed(match, Side.HOME, 5, [goal, ev("penalty", Side.AWAY)], names)
    messages = [text for _, text, _ in bot.sent]
    assert len(messages) == 3  # the feed, the goal, the feed after the goal
    assert messages[0].count("\n") == 3 and "Эфир · Отрезок 1/4" in messages[0]
    assert "ГОЛ" in messages[1] and not bot.sent[1][2]  # the goal rings
    assert bot.sent[0][2] and bot.sent[2][2]  # the feed is silent
    assert bot.edits and bot.edits[-1][0] == bot.sent[0][0]
    assert bot.edits[-1][1].count("\n") == 4  # four lines under the title
    match.playback = {"segment_index": 1}  # the next segment starts a new feed
    await notifier._feed(match, Side.HOME, 5, [ev("c_shot", minute=6.0)], names)
    assert len(bot.sent) == 4 and "Отрезок 2/4" in bot.sent[-1][1]


def test_the_feed_keeps_the_last_lines():
    text = texts.live_feed(3, [f"строка {i}" for i in range(30)])
    assert text.count("\n") == texts.LIVE_FEED_LINES and "строка 29" in text
    assert "Овертайм" in texts.live_feed(4, ["x"])
