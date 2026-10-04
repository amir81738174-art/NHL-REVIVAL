"""Local end-to-end run with REAL timings (about 2 minutes), without Telegram.

Two simulated players go through: /start -> side -> starter line -> /play -> live match ->
rewards. Prints how the board looked for player 1 and the final result.

Requires a migrated database:
    DATABASE_URL=postgresql://... alembic upgrade head
    DATABASE_URL=postgresql://... python -m hockey_bot.tools.sync
    DATABASE_URL=postgresql://... python scripts/e2e_local.py
"""

from __future__ import annotations

import asyncio
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]

from sqlalchemy import or_, select  # noqa: E402

from hockey_bot.bot.app import build_dispatcher, create_bot  # noqa: E402
from hockey_bot.config import load_settings  # noqa: E402
from hockey_bot.db.models import Match, User  # noqa: E402
from hockey_bot.db.session import create_engine, create_session_factory  # noqa: E402
from tests.fake_telegram import FakePlayer, FakeSession, FakeTelegram  # noqa: E402


async def main() -> None:
    settings = load_settings()
    engine = create_engine(settings.database_url)
    sf = create_session_factory(engine)
    tg = FakeTelegram()
    bot = create_bot("42:LOCAL", session=FakeSession(tg))
    dp, runner, _ = build_dispatcher(bot, settings, sf, "hockey_local_bot")
    runner.start()
    base = random.randint(10_000_000, 90_000_000)
    p1 = FakePlayer(tg, dp, bot, base + 1, "Тест-НХЛ")
    p2 = FakePlayer(tg, dp, bot, base + 2, "Тест-КХЛ")

    print(f"segments: {settings.segment_seconds}s, decision window: {settings.decision_seconds}s")
    for player, side in ((p1, "Играть за НХЛ"), (p2, "Играть за КХЛ")):
        await player.send("/start")
        await player.press_button(side)
        print(f"[{player.first_name}] {tg.last(player.user_id).text.splitlines()[0]}")
    await p1.send("/play")
    print("[Тест-НХЛ]", tg.last(p1.user_id).text.splitlines()[0])
    await p2.send("/play")
    started = time.monotonic()

    rng = random.Random(1)
    pressed: set[tuple[int, str]] = set()
    shown = 0
    while True:
        done = 0
        for p in (p1, p2):
            board = tg.board(p.user_id)
            if board is None:
                continue
            if "🏁" in board.text:
                done += 1
                continue
            data = board.find_button("t:")
            if data:
                key = data.rsplit(":", 1)[0]
                if (p.user_id, key) not in pressed:
                    pressed.add((p.user_id, key))
                    await asyncio.sleep(rng.uniform(1, 6))  # a human thinks a bit
                    await p.press(board, f"{key}:{rng.choice('pbd')}")
        board = tg.board(p1.user_id)
        if board and len(board.history) > shown:
            for version in board.history[shown:]:
                tail = version.splitlines()[-2:]
                print(f"  +{time.monotonic() - started:6.1f}s | " + " / ".join(tail))
            shown = len(board.history)
        if done == 2:
            break
        if time.monotonic() - started > 400:
            raise SystemExit("match did not finish in time")
        await asyncio.sleep(0.2)

    elapsed = time.monotonic() - started
    print("\n===== FINAL BOARD (player 1) =====")
    print(tg.board(p1.user_id).text)
    async with sf() as s:
        u1 = await s.scalar(select(User).where(User.tg_id == p1.user_id))
        match = await s.scalar(
            select(Match)
            .where(or_(Match.home_user_id == u1.id, Match.away_user_id == u1.id))
            .order_by(Match.id.desc())
        )
        score = f"{match.home_score}:{match.away_score} ({match.decided_in})"
        print(f"\nmatch #{match.id}: status={match.status}, score {score}, seed={match.seed}")
        print(f"player 1: coins={u1.coins}, rating={u1.rating}, matches={u1.matches_played}")
    print(f"real duration of the match: {elapsed:.1f} s")
    await runner.stop()
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
