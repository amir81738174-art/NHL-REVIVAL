"""Monte Carlo check of the economy (docs/ECONOMY.md). No database, no Telegram.

python scripts/economy_sim.py            # uses constants from hockey_bot.game.economy
python scripts/economy_sim.py --runs 500

A simulated player spends greedily: buys cards while a slot of the line is below the target OVR
(single cards, or a 3-card pack when coins allow), keeps the better card for each slot, quick
sells the rest, then upgrades the lowest-level card whose XP allows it. Outcome odds come from
`python -m hockey_bot.sim stats` (win 50 %, OT/SO 18 %, 2.75 goals per team).
"""

from __future__ import annotations

import argparse
import json
import random
import statistics
from pathlib import Path

from hockey_bot.game import economy as E

ROOT = Path(__file__).resolve().parents[1]
SLOTS = ("LW", "C", "RW", "LD", "RD", "G")
TARGET_OVR = 70  # every slot: a card with base OVR >= 70 ...
TARGET_MIN_LEVEL = 2  # ... at least +2 ...
TARGET_LEVEL_SUM = 15  # ... and +2/+3 on average
P_WIN, P_OT_LOSS = 0.5, 0.092
PROFILES = (("1 ч", 22), ("1.5 ч", 33), ("2 ч", 44))  # ~2.7 min per match incl. queue


def fits(slot: str, position: str) -> bool:
    return position == slot or (position == "D" and slot in ("LD", "RD"))


class Player:
    def __init__(self, cards: list[dict], rng: random.Random):
        self.rng, self.cards = rng, cards
        league = rng.choice(["NHL", "KHL"])
        self.line = {}
        for slot in SLOTS:
            pool = [
                c
                for c in cards
                if c["league"] == league and c["base_ovr"] <= E.STARTER_MAX_OVR
                if c["position"] == slot
            ]
            self.line[slot] = [rng.choice(pool)["base_ovr"], 0, 0]  # base, level, xp
        self.coins, self.opened, self.purchases = E.STARTING_COINS, 0, []
        self.pass_xp = 0

    def pick(self) -> dict:
        self.opened += 1
        if self.opened % E.GUARANTEE_EVERY_CARDS == 0:
            weak = min(SLOTS, key=lambda s: self.line[s][0] + self.line[s][1])
            pool = [
                c
                for c in self.cards
                if fits(weak, c["position"]) and c["base_ovr"] >= E.GUARANTEE_MIN_OVR
            ]
            return self.rng.choice(pool)
        tiers = [
            ([c for c in self.cards if lo <= c["base_ovr"] <= hi], w)
            for lo, hi, w in E.STANDARD_PACK_ODDS
        ]
        roll = self.rng.random() * sum(w for _, w in tiers)
        for pool, weight in tiers:
            if roll < weight:
                return self.rng.choice(pool)
            roll -= weight
        return self.rng.choice(tiers[-1][0])

    def offer(self, card: dict) -> None:
        base, best = card["base_ovr"], None
        for slot in SLOTS:
            b, lvl, _ = self.line[slot]
            if fits(slot, card["position"]) and base > b + lvl:
                if best is None or b + lvl < sum(self.line[best][:2]):
                    best = slot
        if best is None:
            self.coins += E.quick_sell_price(base, 0)
            return
        old_base, old_level, _ = self.line[best]
        self.coins += E.quick_sell_price(old_base, old_level)
        self.line[best] = [base, 0, 0]

    def done(self) -> bool:
        line = self.line.values()
        return all(b >= TARGET_OVR and lvl >= TARGET_MIN_LEVEL for b, lvl, _ in line) and (
            sum(lvl for _, lvl, _ in line) >= TARGET_LEVEL_SUM
        )

    def spend(self, match_no: int) -> None:
        while True:
            if any(b < TARGET_OVR for b, _, _ in self.line.values()):
                if self.coins >= E.STANDARD_PACK_PRICE:
                    self.coins -= E.STANDARD_PACK_PRICE
                    count = E.PACK_SIZES["standard"]
                elif self.coins >= E.SINGLE_PACK_PRICE:
                    self.coins -= E.SINGLE_PACK_PRICE
                    count = 1
                else:
                    return
                self.purchases.append(match_no)
                for _ in range(count):
                    self.offer(self.pick())
                continue
            ready = [
                s
                for s in SLOTS
                if self.line[s][1] < E.MAX_LEVEL
                and self.line[s][2] >= E.UPGRADE_XP[self.line[s][1]]
            ]
            if not ready:
                return
            slot = min(ready, key=lambda s: self.line[s][1])
            cost = E.UPGRADE_COSTS[self.line[slot][1]]
            if self.coins < cost:
                return
            self.coins -= cost
            self.line[slot][1] += 1
            self.purchases.append(match_no)


def trophy(p: Player, rng: random.Random) -> None:
    roll = rng.random() * sum(t[2] for t in E.TROPHY_TABLE)
    kind, value = E.TROPHY_TABLE[0][3], E.TROPHY_TABLE[0][4]
    for row in E.TROPHY_TABLE:
        if roll < row[2]:
            kind, value = row[3], row[4]
            break
        roll -= row[2]
    if kind == "coins":
        p.coins += rng.randint(*value)
    elif kind == "pack":
        for _ in range(E.PACK_SIZES[value]):
            p.offer(p.pick())
    elif value == "first_line":
        p.offer({"position": rng.choice(["C", "D", "LW", "RW"]), "base_ovr": 72})
    else:  # TOTW 75-77, any position
        p.offer({"position": rng.choice(["C", "D", "LW", "RW", "G"]), "base_ovr": 76})


def run(cards: list[dict], per_day: int, seed: int, max_days: int = 40) -> tuple[float, float]:
    rng = random.Random(seed)
    p = Player(cards, rng)
    n = 0
    for day in range(max_days):
        wins_today = 0
        for m in range(per_day):
            n += 1
            bonus = m < E.DAILY_BONUS_MATCHES
            r = rng.random()
            won = r < P_WIN
            base = (
                E.COINS_WIN if won else E.COINS_OT_LOSS if r < P_WIN + P_OT_LOSS else E.COINS_LOSS
            )
            goals = min(sum(rng.random() < 0.23 for _ in range(12)), E.COINS_GOALS_CAP)
            coins = base + E.COINS_PER_GOAL * goals
            mult = E.DAILY_BONUS_MULTIPLIER if bonus else 1
            p.coins += coins * mult
            for card in p.line.values():
                card[2] += (E.XP_PER_MATCH + (E.XP_PER_WIN if won else 0)) * mult
            if n == E.FREE_PACK_AFTER_MATCHES:
                for _ in range(E.PACK_SIZES["standard"]):
                    p.offer(p.pick())
            if n == 6:  # event tasks + First Line card (OVR 72)
                p.coins += 500
                p.offer({"position": rng.choice(["C", "D", "LW", "RW"]), "base_ovr": 72})
            pass_xp = E.PASS_XP_MATCH + (E.PASS_XP_WIN if won else 0)
            if won and wins_today < E.TROPHIES_PER_DAY:
                wins_today += 1
                trophy(p, rng)
                pass_xp += E.PASS_XP_TROPHY
            level_before = min(E.PASS_MAX_LEVEL, p.pass_xp // E.PASS_LEVEL_XP)
            p.pass_xp += pass_xp
            for lvl in range(
                level_before + 1, min(E.PASS_MAX_LEVEL, p.pass_xp // E.PASS_LEVEL_XP) + 1
            ):
                kind, value = E.pass_reward("free", lvl)  # NHL Pass free track
                if kind == "coins":
                    p.coins += value
                elif kind == "pack":
                    for _ in range(E.PACK_SIZES[value]):
                        p.offer(p.pick())
                else:
                    p.offer({"position": rng.choice(SLOTS[:5] + ("G",)), "base_ovr": 76})
            p.spend(n)
            if p.done():
                gaps = [b - a for a, b in zip(p.purchases, p.purchases[1:], strict=False)]
                return day + (m + 1) / per_day, statistics.mean(gaps) if gaps else 0
    return float(max_days), 0.0


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=int, default=300)
    args = parser.parse_args()
    cards = json.loads((ROOT / "data/catalog.json").read_text(encoding="utf-8"))["cards"]
    cards = [c for c in cards if c["collection"] == "default"]
    print("Цель: звено из 6 карточек OVR 70+, каждая минимум +2, в среднем +2.5")
    for name, per_day in PROFILES:
        results = [run(cards, per_day, seed) for seed in range(args.runs)]
        days = sorted(r[0] for r in results)
        low, mid, high = (days[int(p * (len(days) - 1))] for p in (0.25, 0.5, 0.75))
        gap = statistics.mean(r[1] for r in results)
        print(
            f"{name:6} {per_day} матчей/день: день {mid:.1f} (25-75%: {low:.1f}-{high:.1f}),"
            f" покупка раз в {gap:.0f} матчей"
        )


if __name__ == "__main__":
    main()
