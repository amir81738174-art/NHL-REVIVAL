"""A section that is in production but not released yet (clans, «Альбом» until the New Year).

`gate` registers the first handlers of a section's router: while the section is closed they take
its commands and buttons and answer when it opens; once it is open the filter is false and the
section's own handlers run. Every press is checked on the server, so an old button or a forwarded
link cannot open the section early.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from aiogram import F
from aiogram.filters import Command, Filter
from aiogram.types import CallbackQuery, Message

from hockey_bot.bot.callbacks import MenuCb


class Closed(Filter):
    def __init__(self, is_open: Callable[[datetime], bool]) -> None:
        self.is_open = is_open

    async def __call__(self, event) -> bool:
        return not self.is_open(datetime.now(UTC))


def soon_text(title: str, opens_at: str) -> str:
    """`title` holds the verb: «Кланы откроются», «Альбом откроется»."""
    day = datetime.fromisoformat(opens_at) + timedelta(hours=3)
    return f"{title} {day:%d.%m} — в новогоднем обновлении. Следите за каналом!"


def gate(
    router,
    is_open: Callable[[datetime], bool],
    title: str,
    opens_at: str,
    actions: Callable[[str], bool],
    commands: tuple[str, ...],
    extra_messages: tuple = (),
) -> None:
    """Register the closed-section handlers first on `router` (a RouteTable)."""
    text = soon_text(title, opens_at)
    closed = Closed(is_open)

    @router.callback_query(MenuCb.filter(F.action.func(actions)), closed)
    async def _soon_press(query: CallbackQuery) -> None:
        await query.answer(text, show_alert=True)

    @router.message(Command(*commands), closed)
    async def _soon_command(message: Message) -> None:
        await message.answer(text)

    for flt in extra_messages:

        @router.message(flt, closed)
        async def _soon_message(message: Message) -> None:
            await message.answer(text)
