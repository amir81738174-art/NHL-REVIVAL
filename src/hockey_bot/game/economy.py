"""Economy constants in one place, so balance changes do not touch game logic.

Balance target (economy v2, see docs/ECONOMY.md and scripts/economy_sim.py): a player who plays
1.5 hours a day (~33 matches) reaches a line of six 70+ cards at +2/+3 right at the end of the
14-day event. Coins are always slightly short; card XP sets the pace of upgrades.
"""

from __future__ import annotations

STARTING_COINS = 300
STARTER_MAX_OVR = 67  # starter line: one card per position, base OVR <= this value

# Match rewards (coins)
COINS_WIN = 30
COINS_OT_LOSS = 18
COINS_LOSS = 15
COINS_PER_GOAL = 2
COINS_GOALS_CAP = 3
FRIENDLY_MULTIPLIER = 0.5

# Daily bonus: the first N rewarded matches of a day give x2 coins and x2 card XP.
# The day starts at midnight Moscow time. There is no hard daily cap on rewards.
DAILY_BONUS_MATCHES = 15
DAILY_BONUS_MULTIPLIER = 2
DAILY_RESET_UTC_OFFSET_HOURS = 3

# Card XP: every card in the line gets XP for a rewarded match.
XP_PER_MATCH = 1
XP_PER_WIN = 1

# Event "First Line: NHL vs KHL" points per match
EVENT_POINTS_WIN = 10
EVENT_POINTS_OT_LOSS = 5
EVENT_POINTS_LOSS = 3

# Rating
ELO_K = 32
START_RATING = 1000

# Packs
PACK_SIZES = {"standard": 3, "single": 1}
STANDARD_PACK_SIZE = PACK_SIZES["standard"]
STANDARD_PACK_PRICE = 1000
SINGLE_PACK_PRICE = 380
FREE_PACK_AFTER_MATCHES = 3
# (min_ovr, max_ovr, weight) for picking cards in a pack
STANDARD_PACK_ODDS: tuple[tuple[int, int, int], ...] = (
    (0, 67, 60),
    (68, 70, 30),
    (71, 72, 8),
    (73, 99, 2),
)
# Every N-th card from packs is a guaranteed card of GUARANTEE_MIN_OVR+ for the weakest slot.
GUARANTEE_EVERY_CARDS = 9
GUARANTEE_MIN_OVR = 70

# Card upgrades: index = current level. Both coins and accumulated card XP are required.
UPGRADE_COSTS = (400, 700, 1100, 1700, 2500)
UPGRADE_XP = (120, 350, 800, 1400, 2400)
MAX_LEVEL = 5


def quick_sell_price(base_ovr: int, level: int) -> int:
    return max(25, 25 + (base_ovr - 65) * 10) + level * 40
