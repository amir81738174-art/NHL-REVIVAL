"""League-free, private pre-season lobby for a fresh FACEOFF deployment."""

import os
from functools import lru_cache

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import (
    BufferedInputFile,
    KeyboardButton,
    Message,
    ReplyKeyboardMarkup,
)

from hockey_bot.bot import rendering as art
from hockey_bot.game.users import get_or_create_user

PROFILE = "Мой профиль"
STATUS = "Статус игры"


@lru_cache(maxsize=1)
def cover(title: str) -> bytes:
    image, draw = art.canvas(540)
    art.faceoff(draw, 990, 150, 230)
    art.eyebrow(draw, (72, 64), title)
    art.label(draw, (72, 122), "Добро пожаловать", 68, weight="bold")
    art.label(draw, (72, 202), "на лёд.", 68, weight="bold")
    art.hairline(draw, 360)
    art.label(draw, (72, 406), "Предсезонье", 42, weight="bold")
    return art.encode(image, themed=False)


def build_lobby(sessions, allowed: frozenset[int] | None, title: str) -> Dispatcher:
    dp = Dispatcher()
    keyboard = ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=PROFILE), KeyboardButton(text=STATUS)]],
        resize_keyboard=True,
    )

    @dp.message(F.chat.type == "private", Command("start", "profile", "status"))
    @dp.message(F.chat.type == "private", F.text.in_({PROFILE, STATUS}))
    async def show(message: Message) -> None:
        sender = message.from_user
        if not sender or (allowed is not None and sender.id not in allowed):
            await message.answer("Идёт закрытая проверка. Вход по приглашению.")
            return
        command = (message.text or "").split(" ", 1)[0].split("@", 1)[0]
        async with sessions() as session, session.begin():
            user, _ = await get_or_create_user(session, sender.id, sender.full_name)
            profile = f"{user.display_name}\nПрофиль №{user.id} · Монеты: {user.coins}"
        if command == "/profile" or message.text == PROFILE:
            await message.answer(profile, reply_markup=keyboard)
        elif command == "/status" or message.text == STATUS:
            await message.answer(
                "Предсезонье. Организатор готовит карточки. Матчи пока закрыты.",
                reply_markup=keyboard,
            )
        else:
            await message.answer_photo(
                BufferedInputFile(cover(title), filename="welcome.jpg"),
                caption=f"{title}\nПрофиль готов. Выбери раздел в меню.",
                reply_markup=keyboard,
            )

    return dp


async def serve(sf, settings):
    title = os.getenv("CLUB_NAME", "").strip()[:30] or "FACEOFF"
    dp = build_lobby(sf, settings.allowed_tg_ids, title)
    async with Bot(settings.bot_token) as bot:
        await bot.get_me()
        await bot.delete_webhook(drop_pending_updates=False)
        print("FACEOFF lobby ready", flush=True)
        await dp.start_polling(bot, close_bot_session=False)
