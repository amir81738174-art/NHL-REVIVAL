"""Event loop watchdog: finds blocking calls inside async code.

A coroutine updates a heartbeat every PERIOD seconds. A daemon thread checks it; when the loop has
not run for longer than THRESHOLD, the thread logs the stack of the loop's thread once per stall
(file:line and function only — no values), and the total stall length when it ends. Every screen
of every player waits during such a stall, so these lines point at what to move off the loop.
"""

from __future__ import annotations

import asyncio
import logging
import sys
import threading
import time
import traceback

log = logging.getLogger(__name__)
PERIOD = 0.1
THRESHOLD = 0.7


class LoopWatchdog:
    def __init__(self, threshold: float = THRESHOLD) -> None:
        self.threshold = threshold
        self.beat = time.monotonic()
        self.loop_thread = threading.get_ident()
        self._task: asyncio.Task | None = None
        self._stop = threading.Event()

    def start(self) -> None:
        self.loop_thread = threading.get_ident()
        self.beat = time.monotonic()
        self._task = asyncio.create_task(self._heartbeat(), name="loop-watchdog")
        threading.Thread(target=self._watch, name="loop-watchdog", daemon=True).start()

    async def stop(self) -> None:
        self._stop.set()
        if self._task:
            self._task.cancel()

    async def _heartbeat(self) -> None:
        while True:
            self.beat = time.monotonic()
            await asyncio.sleep(PERIOD)

    def stack(self) -> str:
        frame = sys._current_frames().get(self.loop_thread)
        if frame is None:
            return ""
        lines = [
            f"{f.filename.rsplit('/site-packages/', 1)[-1]}:{f.lineno} {f.name}"
            for f in traceback.extract_stack(frame)[-14:]
        ]
        return " < ".join(reversed(lines))

    def _watch(self) -> None:
        stalled_since = None
        while not self._stop.wait(PERIOD):
            lag = time.monotonic() - self.beat
            if lag > self.threshold and stalled_since is None:
                stalled_since = self.beat
                log.warning(
                    "event loop stalled",
                    extra={"duration_ms": round(lag * 1000), "stack": self.stack()},
                )
            elif lag <= self.threshold and stalled_since is not None:
                log.warning(
                    "event loop resumed",
                    extra={"duration_ms": round((time.monotonic() - stalled_since) * 1000)},
                )
                stalled_since = None
