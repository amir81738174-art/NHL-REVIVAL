"""Button presses while the previous press of the same player is still handled are dropped."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

from aiogram.types import CallbackQuery

from hockey_bot.bot.middlewares import ThrottleMiddleware


class Query(CallbackQuery):
    model_config = {"frozen": False}


def press(user_id: int, answers: list[str]) -> CallbackQuery:
    query = Query.model_construct(
        id="1", from_user=SimpleNamespace(id=user_id), chat_instance="c", data="x"
    )

    async def answer(text=None, **kwargs):
        answers.append(text)

    object.__setattr__(query, "answer", answer)
    return query


async def test_second_press_while_loading_is_answered_and_not_handled():
    mw = ThrottleMiddleware(interval=0)
    release = asyncio.Event()
    handled: list[int] = []
    answers: list[str] = []

    async def slow(event, data):
        handled.append(event.from_user.id)
        await release.wait()

    first = asyncio.create_task(mw(slow, press(1, answers), {}))
    await asyncio.sleep(0)
    await mw(slow, press(1, answers), {})  # the same player while the screen loads
    other = asyncio.create_task(mw(slow, press(2, answers), {}))  # another player is not held
    await asyncio.sleep(0)
    assert handled == [1, 2] and answers == ["Загружаю экран…"]
    release.set()
    await asyncio.gather(first, other)

    async def fast(event, data):
        handled.append(event.from_user.id)

    await mw(fast, press(1, answers), {})  # after it finished, presses work again
    assert handled == [1, 2, 1]


async def test_callback_answer_does_not_hold_the_handler():
    from aiogram.methods import AnswerCallbackQuery, SendMessage

    from hockey_bot.bot.middlewares import AnswerInBackground

    mw = AnswerInBackground()
    release = asyncio.Event()
    done: list[str] = []

    async def slow_request(bot, method):
        await release.wait()
        done.append(type(method).__name__)
        return "ok"

    assert await mw(slow_request, None, AnswerCallbackQuery(callback_query_id="1")) is True
    assert done == []  # the handler went on before Telegram answered
    release.set()
    assert await mw(slow_request, None, SendMessage(chat_id=1, text="x")) == "ok"
    await asyncio.sleep(0)
    assert sorted(done) == ["AnswerCallbackQuery", "SendMessage"]
