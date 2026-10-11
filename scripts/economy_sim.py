"""Monte Carlo model of the economy (docs/ECONOMY.md). No database, no Telegram.

python scripts/economy_sim.py                 # 200 players per profile, 90 days
python scripts/economy_sim.py --runs 50 --days 60 --out sim.json

Every simulated player plays a fixed number of matches a day at 50 % wins (matchmaking pairs by
rating and bots match the player's strength), completes 75 % of the quests he can do and spends
greedily: the cheapest +1 OVR of the line first (upgrades, cards of the day in the shop, a choice
up to 75), credits go to the next road card. Free choices are the whole list up to
economy.FREE_PICK_SOFT_CAP. Line strength = average base OVR + level of the six cards.
Engine fit: a gap of d OVR wins 1 / (1 + exp(-0.195 d)) of the games (5 OVR -> 73 %).
Constants come from hockey_bot.game.economy, so run this after every balance change.
"""

from __future__ import annotations

import argparse
import json
import math
import random
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from hockey_bot.game import economy as E  # noqa: E402

CATALOG = json.loads((ROOT / "data/catalog.json").read_text(encoding="utf-8"))["cards"]
DEFAULT = [c for c in CATALOG if c["collection"] == "default"]
BY_ID = {c["id"]: c for c in CATALOG}
SLOTS = ("LW", "C", "RW", "LD", "RD", "G")
QUEST_RATE = 0.75
AVG_DAILY_QUEST = (148, 48)  # pass XP, coins: averages of economy.DAILY_QUESTS
AVG_WEEKLY_QUEST = (515, 162)
ACHIEVEMENT_COINS_PER_DAY = 150  # 27 410 coin-equivalent over 180 days (achievements xlsx)
PASS_PLUS_EXCLUSIVE_OVR = {10: 77, 20: 78, 30: 80}
PROFILES = (
    ("F2P 30 мин (11 матчей)", 11, False),
    ("F2P 1 ч (22)", 22, False),
    ("F2P 1,5 ч (33)", 33, False),
    ("F2P 3 ч (66)", 66, False),
    ("FACEOFF+ 1 ч (22)", 22, True),
    ("FACEOFF+ 1,5 ч (33)", 33, True),
)


def fits(slot: str, position: str) -> bool:
    return position == slot or (position == "D" and slot in ("LD", "RD"))


def win_chance(gap: float) -> float:
    return 1 / (1 + math.exp(-0.195 * gap))


def match_coins(won: bool, overtime: bool, goals: int) -> int:
    base = E.COINS_WIN if won else (E.COINS_OT_LOSS if overtime else E.COINS_LOSS)
    return base + E.COINS_PER_GOAL * min(goals, E.COINS_GOALS_CAP)


class Player:
    def __init__(self, matches: int, plus: bool, rng: random.Random):
        self.matches, self.plus, self.rng = matches, plus, rng
        self.line = {}
        for slot in SLOTS:
            pool = [
                c
                for c in DEFAULT
                if fits(slot, c["position"]) and c["base_ovr"] <= E.STARTER_MAX_OVR
            ]
            self.line[slot] = self._card(rng.choice(pool)["base_ovr"])
        self.coins, self.credits, self.career = E.STARTING_COINS, 0, 0
        self.pass_xp = self.pass_level = self.career_step = 0
        self.road = list(E.CREDIT_ROAD)

    @staticmethod
    def _card(base: int) -> dict:
        return {"base": base, "lvl": 0, "xp": 0, "trophies": 0}

    def strength(self) -> float:
        return statistics.mean(c["base"] + c["lvl"] for c in self.line.values())

    def weakest(self, position: str | None = None) -> str:
        slots = [s for s in SLOTS if position is None or fits(s, position)]
        return min(slots, key=lambda s: self.line[s]["base"] + self.line[s]["lvl"])

    def _gain(self, base: int, position: str | None) -> int:
        slot = self.line[self.weakest(position)]
        return base - slot["base"] - slot["lvl"]

    def take(self, base: int, position: str | None = None) -> None:
        """Take a card if it beats the weakest fitting card (its upgrades are lost)."""
        if self._gain(base, position) > 0:
            self.line[self.weakest(position)] = self._card(base)
        elif base <= 75:
            self.coins += E.quick_sell_price(base, 0)

    def choice(self, max_ovr: int, free: bool = True) -> None:
        if free:
            weakest = min(c["base"] for c in self.line.values())
            max_ovr = max(max_ovr, min(weakest + 1, E.FREE_PICK_SOFT_CAP))
        pool = [c for c in DEFAULT if c["base_ovr"] <= max_ovr]
        best = max(pool, key=lambda c: self._gain(c["base_ovr"], c["position"]))
        self.take(best["base_ovr"], best["position"])

    def add_pass_xp(self, amount: float) -> None:
        if self.plus:
            amount *= E.PLUS_PASS_XP_MULTIPLIER
        self.pass_xp += amount
        while self.pass_xp >= E.PASS_LEVEL_XP and self.pass_level < E.PASS_MAX_LEVEL:
            self.pass_xp -= E.PASS_LEVEL_XP
            self.pass_level += 1
            self._pass_reward("free")
            if self.plus:
                self._pass_reward("plus")

    def _pass_reward(self, track: str) -> None:
        kind, value = E.pass_reward(track, self.pass_level)
        if kind == "coins":
            self.coins += value
        elif kind == "pack":
            self.choice(74 if value == "pick74" else 69, free=value != "pick74")
        elif kind == "template":
            self.take(PASS_PLUS_EXCLUSIVE_OVR[self.pass_level])
        elif kind == "card":
            self.take(76)  # season card or TOTW (75-77)

    def play_day(self, day: int) -> None:
        if day % 28 == 0:
            self.pass_level, self.pass_xp = 0, 0
        if self.plus and day % E.PLUS_DAYS == 0:
            self.coins += E.PLUS_MONTHLY_COINS
        bonus_matches = E.PLUS_DAILY_BONUS_MATCHES if self.plus else E.DAILY_BONUS_MATCHES
        trophies = E.PLUS_TROPHIES_PER_DAY if self.plus else E.TROPHIES_PER_DAY
        wins = 0
        for m in range(self.matches):
            won = self.rng.random() < 0.5
            overtime = not won and self.rng.random() < 0.2
            goals = max(0, round(self.rng.gauss(2.75 + (0.4 if won else -0.4), 1.4)))
            bonus = m < bonus_matches
            coins = match_coins(won, overtime, goals) * (E.DAILY_BONUS_MULTIPLIER if bonus else 1)
            xp = (E.XP_PER_MATCH + (E.XP_PER_WIN if won else 0)) * (2 if bonus else 1)
            if self.plus:
                coins = round(coins * E.PLUS_COINS_MULTIPLIER)
                xp = round(xp * E.PLUS_CARD_XP_MULTIPLIER)
            self.coins += coins
            for card in self.line.values():
                card["xp"] += xp
                delta = E.trophy_delta(card["trophies"], won, overtime)
                card["trophies"] += delta
                self.career += max(0, delta)
            pass_xp = E.PASS_XP_MATCH + (E.PASS_XP_WIN if won else 0)
            if won:
                wins += 1
                if wins <= trophies:
                    pass_xp += E.PASS_XP_TROPHY
                    self._trophy(wins)
            self.add_pass_xp(pass_xp)
        self._quests_gift_career(day)
        self._spend()

    def _trophy(self, number: int) -> None:
        _, _, kind, value = E.TROPHY_LADDER[number - 1]
        if kind == "coins":
            self.coins += value
        elif kind == "pack":
            for _ in range(3 if value == "standard" else 1):
                self.choice(70 if value == "standard" else 69)
        elif kind == "card":
            self.take(72)  # First Line

    def _quests_gift_career(self, day: int) -> None:
        daily = E.PLUS_DAILY_QUEST_COUNT if self.plus else E.DAILY_QUEST_COUNT
        done = daily * QUEST_RATE * min(1, self.matches / 15)
        self.coins += done * AVG_DAILY_QUEST[1]
        self.add_pass_xp(done * AVG_DAILY_QUEST[0])
        done = E.WEEKLY_QUEST_COUNT * QUEST_RATE * min(1, self.matches / 25) / 7
        self.coins += done * AVG_WEEKLY_QUEST[1]
        self.add_pass_xp(done * AVG_WEEKLY_QUEST[0])
        mega_xp = sum(q[4] for q in E.MEGA_QUESTS)
        self.add_pass_xp(min(1, self.matches / 33) * mega_xp / 28)
        kind, value = E.DAILY_GIFT[day % len(E.DAILY_GIFT)]
        if kind == "coins":
            self.coins += value
        elif kind == "pass_xp":
            self.add_pass_xp(value)
        else:
            for _ in range(3 if value == "standard" else 1):
                self.choice(70 if value == "standard" else 69)
        if self.plus:
            self.coins += E.PLUS_DAILY_COINS
            if day % 7 == 0:
                self.choice(74, free=False)
        self.coins += ACHIEVEMENT_COINS_PER_DAY * min(1, self.matches / 33)
        self._sbc(day)
        steps = E.CAREER_STEPS
        while self.career_step < len(steps) and self.career >= steps[self.career_step][0]:
            need, kind, value = steps[self.career_step]
            self.career_step += 1
            self.credits += E.career_credits(need)
            if kind == "coins":
                self.coins += value
            elif kind == "singles":
                for _ in range(value):
                    self.choice(69)
            elif kind == "pack":
                for _ in range(3 * value):
                    self.choice(70)
            elif kind == "totw":
                self.take(76)
            elif kind == "exclusive":
                self.take(BY_ID[value]["base_ovr"])

    def _sbc(self, day: int) -> None:
        """Сборки: spare free cards are handed in. Approximation: a player with 22+ matches a
        day has the spare cards for the daily ones; the weekly ones need 33+ matches."""
        if self.matches < 22:
            return
        for spec in E.SBC:
            if spec["repeat"] == "once" and day > 3:
                continue
            if spec["repeat"] == "weekly" and (day % 7 != 6 or self.matches < 33):
                continue
            if spec["repeat"] == "once" and spec.get("min_avg", 0) >= 72:
                continue  # elite / legend: not modelled (needs 72+ spares)
            for kind, value in spec["rewards"]:
                if kind == "coins":
                    self.coins += value
                elif kind == "pack":
                    self.choice(E.PICKS[value][3], free=False)
                elif kind == "card":
                    self.take(76)

    def _spend(self) -> None:
        shop = []
        for lo, hi in E.SHOP_DAILY_SLOTS + ((E.SHOP_PLUS_SLOT,) if self.plus else ()):
            shop.append(self.rng.choice([c for c in DEFAULT if lo <= c["base_ovr"] <= hi]))
        discount = (1 - E.PLUS_SHOP_DISCOUNT) if self.plus else 1
        while True:
            options = []  # (coins, OVR gained, action)
            for slot, card in self.line.items():
                if card["lvl"] < E.MAX_LEVEL and card["xp"] >= E.UPGRADE_XP[card["lvl"]]:
                    options.append((E.UPGRADE_COSTS[card["lvl"]], 1, ("upgrade", slot)))
            for card in shop:
                gain = self._gain(card["base_ovr"], card["position"])
                if gain > 0:
                    price = round(E.SHOP_CARD_PRICE[card["base_ovr"]] * discount)
                    options.append((price, gain, ("shop", card)))
            gain = self._gain(75, None)
            if gain > 0:
                options.append((round(E.SHOP_PRICES["pick75"] * discount), gain, ("pick75", None)))
            options = [o for o in options if o[0] <= self.coins]
            if not options:
                break
            cost, _, (action, target) = min(options, key=lambda o: o[0] / o[1])
            self.coins -= cost
            if action == "upgrade":
                card = self.line[target]
                card["lvl"] += 1
                self.credits += E.CREDITS_UPGRADE[card["lvl"] - 1]
            elif action == "shop":
                shop.remove(target)
                self.take(target["base_ovr"], target["position"])
            else:
                self.take(75)
        while self.road:
            card = BY_ID.get(self.road[0])
            if card is None:
                self.road.pop(0)
                continue
            prices = [p for ovr, p in E.CREDIT_PRICES.items() if ovr >= card["base_ovr"]]
            price = min(prices, default=max(E.CREDIT_PRICES.values()))
            if self.credits < price:
                break
            self.credits -= price
            self.road.pop(0)
            self.take(card["base_ovr"])


def run(matches: int, plus: bool, days: int, runs: int) -> list[list[tuple]]:
    out = []
    for i in range(runs):
        player, history = Player(matches, plus, random.Random(i)), []
        for day in range(days):
            player.play_day(day)
            history.append((player.strength(), player.coins, player.credits, player.career))
        out.append(history)
    return out


def first_day(history: list[tuple], strength: float) -> int | None:
    return next((d + 1 for d, h in enumerate(history) if h[0] >= strength), None)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=int, default=200)
    parser.add_argument("--days", type=int, default=90)
    parser.add_argument("--out", type=Path, default=None, help="also write the table as JSON")
    args = parser.parse_args()
    table = {}
    for name, matches, plus in PROFILES:
        histories = run(matches, plus, args.days, args.runs)
        row = {}
        for day in (d for d in (1, 7, 14, 28, 60, 90) if d <= args.days):
            row[f"OVR д{day}"] = round(statistics.median(h[day - 1][0] for h in histories), 1)
        for target in (72, 75, 78, 80):
            days = [first_day(h, target) for h in histories]
            reached = [d for d in days if d]
            row[f"день {target}"] = (
                round(statistics.median(reached)) if len(reached) > len(days) / 2 else None
            )
        row["монет д28"] = round(statistics.median(h[min(27, args.days - 1)][1] for h in histories))
        row["монет в конце"] = round(statistics.median(h[-1][1] for h in histories))
        table[name] = row
        print(name, row, flush=True)
    if args.out:
        args.out.write_text(json.dumps(table, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
