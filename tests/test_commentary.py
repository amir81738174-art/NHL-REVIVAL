"""Broadcast lines never contradict the result and read from the player's side."""

from __future__ import annotations

import random

from hockey_bot.bot import texts
from hockey_bot.game import commentary
from hockey_bot.sim.types import Side, SimEvent

from .test_sim_engine import random_lineup


def test_lines_match_shots_and_segment():
    rng = random.Random(4)
    lineups = {Side.HOME: random_lineup(rng), Side.AWAY: random_lineup(rng)}
    goal = {"minute": 20.0, "kind": "goal", "side": "home", "player": "X", "score": [1, 0]}
    lines = commentary.build(7, 1, lineups, {Side.HOME: 6, Side.AWAY: 3}, [goal])
    shots = [c for c in lines if c["kind"] == "c_shot"]
    assert sum(c["side"] == "home" for c in shots) == min(5, commentary.MAX_SHOTS_PER_SIDE)
    assert sum(c["side"] == "away" for c in shots) == 3
    assert all(15 <= c["minute"] <= 30 for c in lines)
    merged = commentary.merge([goal], lines)
    assert [e["minute"] for e in merged] == sorted(e["minute"] for e in merged)
    assert commentary.build(7, 5, lineups, {Side.HOME: 0, Side.AWAY: 0}, []) == []  # shootout
    for c in lines:
        line = texts.live_event(SimEvent.from_dict(c), Side.HOME, {})
        assert line and "None" not in line
