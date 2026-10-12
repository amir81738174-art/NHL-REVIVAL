"""Team of the Week cards: every week adds six NHL and six KHL cards with images."""

from __future__ import annotations

import json
from collections import Counter

from hockey_bot.bot.rendering import asset_name
from hockey_bot.paths import project_root


def test_week_two_is_in_the_collection_with_images_and_known_clubs():
    cards = json.loads((project_root() / "data/catalog.json").read_text(encoding="utf-8"))["cards"]
    week = [c for c in cards if c["collection"] == "totw" and c["id"].endswith("_W02")]
    assert Counter(c["league"] for c in week) == {"NHL": 6, "KHL": 6}
    clubs = {c["club"] for c in cards if c["collection"] == "default"}
    for c in week:
        assert c["club"] in clubs  # same spelling as the default cards: chemistry works
        assert 75 <= c["base_ovr"] <= 77
        for level in range(6):
            assert (project_root() / "data/season_cards" / asset_name(c["id"], level)).exists()
    for league in ("NHL", "KHL"):
        positions = sorted(c["position"] for c in week if c["league"] == league)
        assert positions == ["C", "D", "D", "G", "LW", "RW"]
