"""Tester commands of the test bot (game/testmode.py). Built only with settings.test_mode."""

from __future__ import annotations

from datetime import UTC, datetime
from html import escape

from aiogram.filters import Command, CommandObject
from aiogram.types import InlineKeyboardMarkup, Message

from hockey_bot.bot.callbacks import MenuCb
from hockey_bot.bot.keyboards import _btn
from hockey_bot.bot.routes import RouteTable
from hockey_bot.db.models import User
from hockey_bot.game import nhlpass, testmode
from hockey_bot.game.errors import GameError

router = RouteTable("testmode")

GUIDE = """<b>Тест: FACEOFF Pass · Сезон 2 «Вальхалла»</b>

Это тестовый бот: база отдельная, прод не задет. Ничего не нужно гриндить — команды ниже дают опыт, руны и монеты. Нашли что-то странное — скрин и пара слов в чат тестеров.

<b>1. Старт</b>
• Выберите сторону, нажмите /pass. Должно быть: «Сезон 2 «Вальхалла»», уровень 0/30, 0/400 опыта.

<b>2. Быстрые уровни и бесплатная дорожка</b>
• /t_xp 4000 — это ровно 10 уровней (первые 10 по 400).
• В /pass нажмите «Забрать»: монеты, 3 карты до 70 (ур. 5), карта до 72 (ур. 10), руны.
• Карты на выбор ждут кнопками в «Магазине» — откройте и выберите.
• Проверьте: следующий уровень стоит 800 опыта.

<b>3. Pass+</b>
• /t_pass — откроет Pass+ (как покупка у продавца).
• В /pass «Забрать»: Петтерссон 77, оформление «Вальхалла» (все экраны с рунами и сиянием), карта TOTW на выбор (ур. 2), карты до 75.
• Оформление переключается в «Магазин» → «Оформление».

<b>4. Кузня</b>
• /t_runes 1000, затем в /pass кнопка «Кузня».
• Купите легенду Баркова 82 за руны (вторую купить нельзя).
• Купите карту Вальхаллы за руны, а «+500 опыта звену» — за монеты (/t_coins 10000).
• Проверьте лимиты и ошибку «не хватает рун».

<b>5. До конца и дальше</b>
• /t_level 30 и «Забрать»: Рантанен 80 (Pass+), карта Вальхаллы на выбор (бесплатно).
• /t_xp 4000 — бонусные уровни после 30-го: 300 монет и карта до 72.

<b>6. «Рывок»</b>
• /t_reset, затем /t_boost — сразу Pass+ и +10 уровней.

<b>7. Обычная игра</b>
• Сыграйте 1 матч (бот подключится сам секунд через 20): первая победа дня даёт +100 опыта пасса (видно в итогах матча), вторая — нет.

<b>Команды</b>
/t_xp N — опыт пасса · /t_level N — встать на уровень · /t_runes N — руны · /t_coins N — монеты
/t_pass — Pass+ · /t_boost — «Рывок» · /t_reset — начать сезон заново · /test — этот гайд"""


def _kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_btn("FACEOFF Pass", MenuCb(action="pass"), "pass")],
            [_btn("Кузня", MenuCb(action="forge"), "gift")],
        ]
    )


def _amount(command: CommandObject, default: int, top: int) -> int:
    raw = (command.args or "").strip()
    if not raw:
        return default
    if not raw.isdigit() or not 0 < int(raw) <= top:
        raise GameError(f"Нужно число от 1 до {top}.")
    return int(raw)


async def _run(message: Message, sf, user: User, action) -> None:
    try:
        async with sf() as session, session.begin():
            fresh = await session.get(User, user.id, with_for_update=True)
            text = await action(session, fresh, datetime.now(UTC))
    except GameError as exc:
        text = exc.message
    await message.answer(text, reply_markup=_kb())


@router.message(Command("test"))
async def cmd_test(message: Message) -> None:
    await message.answer(GUIDE, reply_markup=_kb())


@router.message(Command("t_xp"))
async def cmd_xp(message: Message, command: CommandObject, sf, user: User) -> None:
    async def do(s, u, now):
        n = _amount(command, 2000, 100_000)
        return f"+{n} опыта пасса · уровень {await testmode.add_xp(s, u, n, now)}. Заберите награды в /pass."

    await _run(message, sf, user, do)


@router.message(Command("t_level"))
async def cmd_level(message: Message, command: CommandObject, sf, user: User) -> None:
    async def do(s, u, now):
        n = _amount(command, 30, 60)
        return f"Уровень {await testmode.set_level(s, u, n, now)}. Заберите награды в /pass."

    await _run(message, sf, user, do)


@router.message(Command("t_runes"))
async def cmd_runes(message: Message, command: CommandObject, sf, user: User) -> None:
    async def do(s, u, now):
        n = _amount(command, 1000, 100_000)
        return f"Руны: {await testmode.add_runes(s, u, n, now)}. Кузня — в /pass."

    await _run(message, sf, user, do)


@router.message(Command("t_coins"))
async def cmd_coins(message: Message, command: CommandObject, sf, user: User) -> None:
    async def do(s, u, now):
        n = _amount(command, 10_000, 1_000_000)
        return f"Монеты: {await testmode.add_coins(s, u, n)}."

    await _run(message, sf, user, do)


@router.message(Command("t_pass"))
async def cmd_pass(message: Message, sf, user: User) -> None:
    async def do(s, u, now):
        new = await nhlpass.grant_pass(s, u.id, now, {"test": True})
        return "Pass+ открыт. Заберите награды в /pass." if new else "Pass+ уже открыт."

    await _run(message, sf, user, do)


@router.message(Command("t_boost"))
async def cmd_boost(message: Message, sf, user: User) -> None:
    async def do(s, u, now):
        levels = await nhlpass.boost(s, u.id, now, {"test": True})
        if not levels:
            return "«Рывок» уже был в этом сезоне. Чтобы проверить снова — /t_reset."
        return f"«Рывок»: Pass+ и +{levels} уровней. Заберите награды в /pass."

    await _run(message, sf, user, do)


@router.message(Command("t_reset"))
async def cmd_reset(message: Message, sf, user: User) -> None:
    async def do(s, u, now):
        await testmode.reset(s, u, now)
        return (
            "Сезон начат заново: опыт, руны, Pass+, «Рывок», покупки Кузни и оформление "
            f"сброшены. Карты, которые вы уже взяли, остались, {escape(u.display_name)}."
        )

    await _run(message, sf, user, do)
