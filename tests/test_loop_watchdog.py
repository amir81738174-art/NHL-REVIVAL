"""The watchdog logs a blocking call inside async code with its stack."""

from __future__ import annotations

import asyncio
import logging
import time

from hockey_bot.loop_watchdog import LoopWatchdog


def blocking_work() -> None:
    time.sleep(0.5)


async def test_a_blocking_call_is_logged_with_its_stack(caplog):
    caplog.set_level(logging.WARNING, logger="hockey_bot.loop_watchdog")
    dog = LoopWatchdog(threshold=0.2)
    dog.start()
    await asyncio.sleep(0.15)
    blocking_work()
    await asyncio.sleep(0.3)
    await dog.stop()
    stalled = [r for r in caplog.records if r.getMessage() == "event loop stalled"]
    assert stalled and "blocking_work" in stalled[0].stack
    assert any(r.getMessage() == "event loop resumed" for r in caplog.records)
