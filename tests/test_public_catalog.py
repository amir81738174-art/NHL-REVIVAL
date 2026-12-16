from unittest.mock import AsyncMock

import pytest

from hockey_bot.game.catalog_sync import sync_catalog
from hockey_bot.game.public_catalog import ready, validate
from hockey_bot.sim.types import SLOTS


def test_starter_threshold():
    rows = [
        dict(id=slot, position=slot, club="Club", first_name="A", last_name="B", base_ovr=67)
        for slot in SLOTS
    ]
    assert ready(validate({"cards": rows}))
    assert not ready(validate({"cards": rows[:-1]}))
    rows[-1]["base_ovr"] = 68
    assert not ready(validate({"cards": rows}))
    with pytest.raises(ValueError):
        validate({"cards": rows + rows})


async def test_empty():
    session = AsyncMock()
    assert await sync_catalog(session, validate({"cards": []})) == 0
    session.execute.assert_not_awaited()
