"""Live broadcast lines between the real match events: faceoffs, shots, saves, hits, chances.

They are pure presentation: built from the simulated segment (shots on goal, goals, lineups)
with a seeded RNG, so they never contradict the result — every non-goal shot of the segment
becomes a save, a miss, a block or a post. They live only in the playback, not in MatchSegment,
so stats and achievements stay on the real events.
"""

from __future__ import annotations

import random
from typing import Any

from hockey_bot.sim.engine import OT_MINUTES, REGULATION_SEGMENTS, SEGMENT_MINUTES
from hockey_bot.sim.types import Lineup, Side

KINDS = frozenset({"c_faceoff", "c_shot", "c_hit", "c_chance"})
MAX_SHOTS_PER_SIDE = 4  # a segment is ~15 broadcast seconds, not a full play-by-play


def _skaters(lineup: Lineup) -> list:
    return [p for p in lineup.players if p.slot != "G"]


def _goalie(lineup: Lineup) -> str:
    return next((p.name for p in lineup.players if p.slot == "G"), "вратарь")


def _shooter(rng: random.Random, lineup: Lineup) -> str:
    players = _skaters(lineup)
    weights = [3 if p.slot in ("C", "LW", "RW") else 1 for p in players]
    return rng.choices(players, weights=weights, k=1)[0].name


def build(
    seed: int,
    segment_index: int,
    lineups: dict[Side, Lineup],
    shots: dict[Side, int],
    events: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Broadcast lines for one segment; `shots` are the segment's shots on goal per side."""
    if segment_index > REGULATION_SEGMENTS:  # shootout: the attempts speak for themselves
        return []
    rng = random.Random(seed * 7919 + segment_index)
    if segment_index < REGULATION_SEGMENTS:
        start, length = segment_index * SEGMENT_MINUTES, SEGMENT_MINUTES
    else:
        start, length = REGULATION_SEGMENTS * SEGMENT_MINUTES, OT_MINUTES
    goals = {s: 0 for s in Side}
    end = start + length
    for e in events:
        if e["kind"] == "goal" and e.get("side"):
            goals[Side(e["side"])] += 1
        if e["kind"] == "goal" and segment_index == REGULATION_SEGMENTS:
            end = min(end, e["minute"])  # overtime ends with the goal
    out: list[dict[str, Any]] = []

    def at(lo: float = 0.02, hi: float = 0.98) -> float:
        return round(start + (end - start) * rng.uniform(lo, hi), 3)

    first = rng.choice(list(Side))
    centre = next((p.name for p in lineups[first].players if p.slot == "C"), None)
    if centre:
        out.append(
            {"minute": start + 0.01, "kind": "c_faceoff", "side": first.value, "player": centre}
        )
    for side in Side:
        rest = max(0, shots[side] - goals[side])
        for _ in range(min(rest, MAX_SHOTS_PER_SIDE)):
            result = rng.choices(["save", "miss", "block", "post"], weights=[60, 20, 14, 6])[0]
            out.append(
                {
                    "minute": at(),
                    "kind": "c_shot",
                    "side": side.value,
                    "player": _shooter(rng, lineups[side]),
                    "assists": [_goalie(lineups[side.other])],
                    "strength": result,
                }
            )
    if rng.random() < 0.7:
        side = rng.choice(list(Side))
        out.append(
            {
                "minute": at(),
                "kind": "c_hit",
                "side": side.value,
                "player": rng.choice(_skaters(lineups[side])).name,
                "assists": [rng.choice(_skaters(lineups[side.other])).name],
            }
        )
    if rng.random() < 0.5:
        side = rng.choice(list(Side))
        out.append(
            {
                "minute": at(),
                "kind": "c_chance",
                "side": side.value,
                "player": _shooter(rng, lineups[side]),
            }
        )
    return out


def merge(events: list[dict[str, Any]], lines: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Real events and broadcast lines in time order (real events win ties)."""
    tagged = [(e["minute"], 0, i, e) for i, e in enumerate(events)]
    tagged += [(c["minute"], 1, i, c) for i, c in enumerate(lines)]
    return [e for *_, e in sorted(tagged, key=lambda t: (t[0], t[1], t[2]))]
