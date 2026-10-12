"""Transfers collection: cards of the players who changed clubs, with images and known clubs."""

from __future__ import annotations

import json
from collections import Counter

from hockey_bot.bot.rendering import asset_name
from hockey_bot.game.cards import COLLECTION_NAMES
from hockey_bot.paths import project_root


def test_transfers_cards_have_images_and_default_club_names():
    cards = json.loads((project_root() / "data/catalog.json").read_text(encoding="utf-8"))["cards"]
    transfers = [c for c in cards if c["collection"] == "transfers"]
    assert Counter(c["league"] for c in transfers) == {"KHL": 7, "NHL": 6}
    clubs = {c["club"] for c in cards if c["collection"] == "default"}
    for c in transfers:
        assert c["club"] in clubs  # same spelling as the default cards: chemistry works
        assert 72 <= c["base_ovr"] <= 76
        for level in range(6):
            assert (project_root() / "data/season_cards" / asset_name(c["id"], level)).exists()
    assert "transfers:KHL_TORPEDO_DYBLENKO" in {c["id"] for c in transfers}
    assert COLLECTION_NAMES["transfers"] == "Transfers"
