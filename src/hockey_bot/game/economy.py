"""Economy constants in one place, so balance changes do not touch game logic."""

from __future__ import annotations

STARTING_COINS = 300
STARTER_MAX_OVR = 67  # starter line: one card per position, base OVR <= this value

# Match rewards (coins)
COINS_WIN = 150
COINS_OT_LOSS = 90
COINS_LOSS = 60
COINS_PER_GOAL = 10
COINS_GOALS_CAP = 5
FRIENDLY_MULTIPLIER = 0.5

# Event "First Line: NHL vs KHL" points per match
EVENT_POINTS_WIN = 10
EVENT_POINTS_OT_LOSS = 5
EVENT_POINTS_LOSS = 3

# Rating
ELO_K = 32
START_RATING = 1000

# Packs
STANDARD_PACK_SIZE = 3
STANDARD_PACK_PRICE = 750
FREE_PACK_AFTER_MATCHES = 3
# (min_ovr, max_ovr, weight) for picking cards in a standard pack
STANDARD_PACK_ODDS: tuple[tuple[int, int, int], ...] = (
    (0, 67, 60),
    (68, 70, 30),
    (71, 72, 8),
    (73, 99, 2),
)

# Card upgrades: cost to go from level N to N+1 (index = current level)
UPGRADE_COSTS = (150, 250, 400, 600, 900)
MAX_LEVEL = 5


def quick_sell_price(base_ovr: int, level: int) -> int:
    return max(25, 25 + (base_ovr - 65) * 10) + level * 40
