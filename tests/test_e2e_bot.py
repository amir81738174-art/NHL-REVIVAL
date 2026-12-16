from hockey_bot.bot.app import build_dispatcher, create_bot
from .conftest import fast_settings
from .fake_telegram import FakePlayer, FakeSession, FakeTelegram


async def make_world(session_factory, **overrides):
    settings = fast_settings(**overrides)
    tg = FakeTelegram()
    bot = create_bot("42:TEST", session=FakeSession(tg))
    dp, runner, _ = build_dispatcher(bot, settings, session_factory, "hockey_test_bot")
    runner.start()
    return tg, bot, dp, runner, settings


async def onboard(tg, dp, bot, tg_id: int, name: str, side_button: str) -> FakePlayer:
    player = FakePlayer(tg, dp, bot, tg_id, name)
    await player.send("/start")
    return player
