# Economy v2

Goal set by the owner: coins are always slightly short, and a player who plays 1–2 hours a day
reaches a strong line (six cards with base OVR 70+, each at +2 or +3) right at the end of the
14-day event. There is no hard daily cap; a daily bonus narrows the gap between short and long
sessions instead.

All numbers live in `src/hockey_bot/game/economy.py`. Check any change with
`PYTHONPATH=src python scripts/economy_sim.py` before deploying.

## Income

| Source | Coins |
|---|---|
| Win / OT or shootout loss / loss | 30 / 18 / 15 |
| Goal | +2, up to 3 goals |
| Friendly match | x0.5 |
| First 15 rewarded matches of the day (reset 00:00 Moscow) | x2 coins and x2 card XP |
| Event tasks (4 tasks, once) | 500 in total + a First Line card (OVR 72) |
| Quick sell | 25–125 + 40 per level |

About 1,340 coins a day at ~33 matches (1.5 hours).

## Spending

| Item | Price |
|---|---|
| One card | 380 |
| Pack of 3 cards | 1000 |
| Upgrade +1 / +2 / +3 / +4 / +5 | 400 / 700 / 1100 / 1700 / 2500 coins |
| Card XP needed (cumulative) | 120 / 350 / 800 / 1400 / 2400 |

Card XP: every card in the line gets 1 XP per rewarded match, +1 for a win, x2 during the daily
bonus. XP is not spent; it stays with the card. A new card starts at 0 XP, so changing the line
late has a cost.

Guarantee: every 9th card from packs (single cards count too, free packs as well) is a 70+ card
for the weakest or empty slot of the line. This removes most of the luck from the timeline.

## How a season goes (simulation, 1.5 hours a day)

| Day | What happens | Avg line OVR | Avg level | Coins on hand |
|---|---|---|---|---|
| 1 | Starter line, free pack, First Line card, first single cards | 69.5 | 0 | ~240 |
| 3–5 | Buying cards; every slot reaches 70+ around day 5 | 70–71 | 0–0.2 | ~200–260 |
| 7 | First upgrades (+1) as XP arrives | 72 | 0.6 | ~240 |
| 10 | +1/+2 on most cards | 73 | 1.5 | ~430 |
| 12–14 | +2/+3, target reached around day 13 | 74 | 2.4 | ~600–850 |

| Play time | Matches a day | Target reached (median, 25–75 %) |
|---|---|---|
| 1 hour | 22 | day 17 (16–19): does not quite make it |
| 1.5 hours | 33 | day 13 (12.4–15) |
| 2 hours | 44 | day 10.5 (10–12) |

A purchase happens about every 10–12 matches (~30 minutes of play).

## Assumptions and limits

- Outcome odds from `python -m hockey_bot.sim stats`: 50 % wins, 18 % of games go to OT/SO,
  2.75 goals per team. Real win rates depend on matchmaking and line strength.
- About 2.7 minutes per match including the queue.
- Existing players keep their coins and cards; card XP starts at 0 for everyone. A full reset of
  the closed test is a separate decision of the owner.
- Anti-abuse remains: rewards against the same opponent are limited to 3 matches a day.
