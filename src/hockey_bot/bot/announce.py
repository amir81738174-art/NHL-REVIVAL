"""One-time posts to every player (picture + text + buttons), resumable after a restart:
each delivery is recorded with grant_once("announce:<code>"). A post can also go once to our chat
and our channel, and wait a few minutes after an earlier post (the start time is stored)."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from aiogram.exceptions import TelegramForbiddenError, TelegramRetryAfter
from aiogram.types import (
    BufferedInputFile,
    FSInputFile,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from hockey_bot.db.models import AppSetting, RewardGrant, User
from hockey_bot.game import economy
from hockey_bot.game.ledger import grant_once
from hockey_bot.paths import project_root

log = logging.getLogger(__name__)


def chat_top_text() -> str:
    from hockey_bot.bot.texts import icon

    return (
        icon("trophy", "🏆")
        + "<b>Топ чата — призы каждый день</b>\n\n"
        + "Общайтесь в нашем чате @nhl_card: бот сам считает сообщения и в 00:00 МСК "
        + "награждает трёх самых активных игроков:\n"
        + icon("top", "🥇")
        + "<b>1.</b> 3 карты на выбор + 300 монет\n"
        + icon("cards", "🥈")
        + "<b>2.</b> карточка + 200 монет\n"
        + icon("packs", "🥉")
        + "<b>3.</b> карточка + 100 монет\n\n"
        + "Засчитываются сообщения от 3 символов, фото и стикеры — не чаще раза в 15 секунд, "
        + "минимум 10 за день. Текущий топ — команда /chattop прямо в чате.\n\n"
        + icon("challenge", "🎁")
        + "А за вступление в чат — эксклюзивная карта Ивана Морозова (MADE BY EPSTEIN): "
        + "меню → «Наши соцсети»."
    )


def salavat_event_text() -> str:
    from hockey_bot.bot.texts import icon
    from hockey_bot.game import economy

    return (
        icon("event", "🏒")
        + f"<b>Ивент «{economy.BS_EVENT_TITLE}»</b>\n\n"
        + f"Выиграйте {economy.BS_EVENT_WINS} матчей в @nhlplay_bot до 30.11 — и карта "
        + "<b>Марата Хуснутдинова</b> (OVR 77, Бостон) ваша.\n\n"
        + "Считаются победы, за которые бот начисляет награду за матч. Прогресс и карта — "
        + "кнопка «Земля Салавата» в меню бота."
    )


def salavat_bundle_text() -> str:
    from hockey_bot.bot.texts import icon
    from hockey_bot.game import economy

    return (
        icon("packs", "🎁")
        + f"<b>Набор «{economy.BS_BUNDLE_TITLE}» — {economy.BS_BUNDLE_PRICE_RUB} ₽</b>\n\n"
        + "• <b>Андрей Василевский</b>, OVR 78, вратарь — эксклюзив с огнём\n"
        + "• <b>Александр Жаровский</b>, OVR 77 — эксклюзив с огнём\n"
        + "• оформление «Башкортостан» для всех экранов бота\n"
        + f"• {economy.BS_BUNDLE_COINS} монет\n\n"
        + "Обе карты есть только в этом наборе. В продаже до 30.11.\n"
        + f"Купить: напишите @{economy.BS_BUNDLE_SELLER} — кнопка ниже откроет чат."
    )


def halloween_bundle_post_text() -> str:
    from hockey_bot.bot.texts import icon
    from hockey_bot.game import economy

    return (
        icon("packs", "🎁")
        + f"<b>Набор Хэллоуина — теперь {economy.HW_BUNDLE_PRICE_RUB} ₽</b>\n\n"
        + f"• {economy.HW_BUNDLE_PICKS} карты Haunted Ice — выбираете сами\n"
        + "• <b>Брэд Маршан</b>, OVR 78 — огненный эксклюзив, только в этом наборе\n"
        + "• оформление «Хэллоуин» для всех экранов бота\n"
        + f"• {economy.HW_BUNDLE_CANDLES} свечей для личного трека\n\n"
        + "Ничего случайного: всё, что в наборе, видно заранее. В продаже до 01.11.\n"
        + f"Купить: напишите @{economy.BS_BUNDLE_SELLER} — кнопка ниже откроет чат."
    )


def contest_fphl_text() -> str:
    from hockey_bot.bot.texts import icon
    from hockey_bot.game.contest import C

    names = [chat for _, chat in C["chats"]]
    chats = ", ".join(names[:-1]) + " и " + names[-1]
    return (
        icon("gift", "🎁")
        + "<b>Розыгрыш FPHL × FACEOFF</b>\n\n"
        + f"Разыгрываем {C['winners']} приза. В каждом — коллаб-карта "
        + "<b>Максим Комтуа · 76</b> и <b>обмотка в игре Puck</b>. "
        + "Карту можно получить только в этом розыгрыше.\n\n"
        + "<b>Как участвовать</b>\n"
        + icon("check", "✅")
        + f"подпишись на {chats}\n"
        + icon("play", "🏒")
        + f"сыграй {C['min_matches']} матча в @nhlplay_bot\n"
        + icon("gift", "🎁")
        + "нажми «Участвую» в боте\n\n"
        + icon("cards", "🃏")
        + f"Каждые {C['matches_per_ticket']} матчей после входа дают +1 билет, максимум "
        + f"{C['max_tickets']}. Больше билетов — больше шанс.\n"
        + icon("trophy", "🏆")
        + "Итоги 25.10 в 12:00 МСК, победителей выберет бот."
    )


def live_text() -> str:
    from hockey_bot.bot.texts import icon
    from hockey_bot.game import economy

    games = economy.LIVE_FORM_GAMES
    return (
        icon("play", "🔴")
        + "<b>Новая коллекция — LIVE</b>\n\n"
        + "Карты, которые играют вместе с реальным игроком. Набрал очки в матче НХЛ или КХЛ — "
        + f"карта стала сильнее. Уровень карты — это форма: очки за последние {games} матчей "
        + f"(у вратаря — победы), до +{economy.LIVE_MAX_FORM}. Обновляется сама каждый час — "
        + "вверх и вниз.\n\n"
        + icon("forward", "🏒")
        + "НХЛ: Мичков, Бедард, Селебрини, Демидов, Хатсон, Аскаров и ещё 6\n"
        + icon("forward", "🏒")
        + "КХЛ: Голдобин, Жаровский, Ремпал, Федотов, Плотников и ещё 7\n\n"
        + icon("gift", "🎁")
        + "Уилл Смит (Сан-Хосе, 72) — бесплатно каждому: кнопка в магазине.\n"
        + icon("shop", "🛒")
        + "Остальные: LIVE-карта дня в магазине, шанс в каждом паке с шансами и еженедельная "
        + "сборка «LIVE-форма»."
    )


def packs_back_text() -> str:
    from hockey_bot.bot.texts import icon
    from hockey_bot.game import economy

    packs = economy.COIN_PACKS
    return (
        icon("packs", "🎁")
        + "<b>Паки вернулись!</b>\n\n"
        + "В магазине — «Паки с шансами»: 3 карты в каждом и шанс на Team of the Week, "
        + "а в Редком и Элитном — ещё и на Team of the Season.\n\n"
        + "".join(
            icon("coin", "🪙") + f"{p['title']} — {p['price']} монет\n" for p in packs.values()
        )
        + "\n"
        + icon("trophy", "🏆")
        + f"{economy.PACK_PITY_EVERY} паков подряд без элитной карты? "
        + f"{economy.PACK_PITY_EVERY}-й — точно с элитной 73–75. Все шансы — на экране паков."
    )


def transfers_text() -> str:
    from hockey_bot.bot.texts import icon
    from hockey_bot.game import economy

    n = economy.TRANSFER_SBC_COUNT
    return (
        icon("cards", "🔁")
        + "<b>Новая коллекция — Transfers</b>\n\n"
        + "13 карт игроков, сменивших клуб в это трансферное окно: Марченко, Мерзликинс и Вуд "
        + "в «Торонто», Соколов и Зернов в «Ак Барсе», Дыбленко в «Торпедо» и другие. "
        + "OVR 72–76.\n\n"
        + icon("gift", "🎁")
        + "<b>Одна карта — в подарок каждому:</b> магазин → «Подарок Transfers», до 26.10. "
        + "Какая карта ваша, видно сразу.\n\n"
        + icon("cards", "🃏")
        + f"<b>Остальные — в «Трансферных сборках»:</b> сдайте {n} обычные карты клуба, "
        + f"из которого ушёл игрок, и получите его карту. Например, {n} карты «Коламбуса» → "
        + "Марченко."
    )


def creators_text() -> str:
    from hockey_bot.bot.texts import icon
    from hockey_bot.game import economy

    biggest = max(economy.TOURNAMENT_SIZES)
    return (
        icon("trophy", "🏆")
        + "<b>Креаторы в FACEOFF</b>\n\n"
        + "В боте появились официальные креаторы — авторы хоккейных каналов. Теперь они "
        + "проводят для вас:\n\n"
        + icon("challenge", "⚔️")
        + f"<b>Турниры</b> — на выбывание, сетка до {biggest} игроков, вход бесплатный. "
        + "Матчи как в рейтинге и начинаются сами, сетка обновляется в боте. Призы платит игра: "
        + "победителю — карта Team of the Week на выбор и монеты.\n\n"
        + icon("gift", "🎁")
        + "<b>Розыгрыши</b> — монеты, карты на выбор и карты из коллекции самого креатора. "
        + "Приз приходит в бот сразу после итогов.\n\n"
        + icon("top", "📊")
        + "<b>Поддержите креатора</b> — ваши матчи приносят ему очки месяца. Лучшие креаторы "
        + "месяца и самые активные фанаты креатора №1 получают награды.\n\n"
        + icon("play", "🏒")
        + "Ведёте канал о хоккее? Подайте заявку: меню → «Креаторы» → «Стать креатором»."
    )


def _creators_picture() -> bytes:
    from hockey_bot.bot.rendering_creators import render_announce

    return render_announce()


def hunt_text() -> str:
    """«Охота за элитой»: the start post (players, the chat, the channel)."""
    from hockey_bot.bot.texts import icon
    from hockey_bot.game import hunt

    end = (hunt.END + timedelta(hours=3) - timedelta(minutes=1)).strftime("%d.%m")
    steps = " · ".join(
        f"{n} — {f'{v} монет' if k == 'coins' else economy.COIN_PACKS[str(v)]['title']}"
        for n, k, v in economy.HUNT_STEPS
    )
    return (
        icon("trophy", "🎯")
        + f"<b>Ивент «{economy.HUNT_TITLE}» — до {end}</b>\n\n"
        + "Охота началась — играйте и собирайте жетоны:\n"
        + f"• победа в рейтинговом матче — {economy.HUNT_TOKENS_WIN}\n"
        + f"• «Вечерний кубок FACEOFF» в 21:00 МСК — {economy.HUNT_TOKENS_CUP}, "
        + f"победа в нём — {economy.HUNT_TOKENS_CUP_WIN}\n\n"
        + f"Ступени: {steps}.\n"
        + f"Топ-{economy.HUNT_TOP} охотников получает {economy.HUNT_TOP_REWARD_TITLE}.\n\n"
        + "Паки на ступенях — те самые «Паки с шансами»: "
        + "в них может выпасть Team of the Week и Team of the Season."
    )


def elite_text() -> str:
    """«Элита FACEOFF»: the start post (players, the chat, the channel)."""
    from hockey_bot.bot.texts import heart
    from hockey_bot.game import elite

    h = heart()
    end = (elite.END + timedelta(hours=3)).strftime("%d.%m %H:%M")
    shop = "; ".join(f"{title} — {price}" for title, price, *_ in economy.ELITE_SHOP.values())
    goals = "\n".join(f"• {n} — {title}" for n, _k, _v, title in economy.ELITE_GOALS)
    return (
        h
        + f" <b>{economy.ELITE_TITLE} — 72 часа, до {end} МСК</b>\n\n"
        + "Розовая ава — знак элиты комьюнити. Поставьте её, откройте ивент и нажмите "
        + "«Проверить аву»: бот сам посмотрит аву и сразу даст карту Элиты — Готье 74.\n\n"
        + f"<b>Сердечки {h}</b> — только элите: победа над человеком "
        + f"{economy.ELITE_HEARTS_PVP_WIN}, поражение {economy.ELITE_HEARTS_PVP_LOSS}, "
        + f"матч с ботом {economy.ELITE_HEARTS_BOT}, «Отметиться» раз в день "
        + f"{economy.ELITE_HEARTS_DAILY}.\n"
        + f"<b>Лавка элиты</b>: {shop}.\n\n"
        + "<b>Соберём элиту вместе</b> — награда каждому с розовой авой:\n"
        + goals
        + "\n\n"
        + f"Топ по {h}: 1 место — {economy.ELITE_TOP[1][2]}, 2–5 — {economy.ELITE_TOP[2][2]}, "
        + f"6–{economy.ELITE_TOP_SIZE} — {economy.ELITE_TOP[6][2]}.\n\n"
        + "Сняли аву — лавка и награды закрываются, пока не вернёте."
    )


def elite_last_text() -> str:
    """«Элита FACEOFF»: the last 2 hours."""
    from hockey_bot.bot.texts import heart
    from hockey_bot.game import elite

    end = (elite.END + timedelta(hours=3)).strftime("%H:%M")
    return (
        heart()
        + f" <b>{economy.ELITE_TITLE}: последние 2 часа</b>\n\n"
        + f"В {end} МСК закрываются сердечки и топ. Кто ещё без розовой авы — успейте "
        + "вступить: карта Элиты сразу, а цель «40 в элите» даёт каждому Пастрняка 80.\n\n"
        + "Лавка и цели работают ещё сутки после конца, потом сердечки сгорают."
    )


def _hunt_picture() -> bytes:
    from hockey_bot.bot.rendering import render_summary

    return render_summary(hunt_text(), "screen")


GIFT_ICONS = {
    "coins": ("coin", "🪙"),
    "pack": ("packs", "🎁"),
    "pass_xp": ("pass", "🎟"),
    "card": ("trophy", "🏆"),
}
WEEKDAYS = ("Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс")


def gift_week_text() -> str:
    from hockey_bot.bot.texts import icon
    from hockey_bot.game import economy, giftweek

    lines = [
        icon("gift", "🎁") + "<b>Неделя подарков в FACEOFF</b>",
        "",
        "Семь дней подряд — подарок каждый день. Он лежит в магазине, забрать его можно только "
        "в свой день, так что заходите каждый день:",
        "",
    ]
    for i, (kind, _) in enumerate(economy.GIFT_WEEK):
        day = giftweek.day_date(i)
        lines.append(
            icon(*GIFT_ICONS[kind])
            + f"<b>{WEEKDAYS[day.weekday()]} {day:%d.%m}</b> — {giftweek.title(i)}"
        )
    lines += ["", "Первый подарок уже ждёт: меню → «Магазин»."]
    return "\n".join(lines)


def _totw_lines(rows: list[tuple[str, str, str]]) -> str:
    from hockey_bot.bot.texts import icon

    icons = {"G": ("goalie", "🥅"), "D": ("defense", "🛡")}
    return "\n".join(
        icon(*icons.get(pos, ("forward", "🏒"))) + f"<b>{name}</b> · {why}"
        for pos, name, why in rows
    )


def _totw_tail(until: str = "25.10") -> str:
    from hockey_bot.bot.texts import icon

    return (
        "\n\n"
        + icon("shop", "🛒")
        + "Все шесть — уже в боте. Любую карту недели можно взять за 5000 монет, "
        + f"не больше двух, до {until} — @nhlplay_bot"
    )


def totw3_khl_text() -> str:
    from hockey_bot.bot.texts import icon

    return (
        icon("trophy", "🏆")
        + "<b>Команда недели КХЛ · Week 03</b> (12–18 октября)\n\n"
        + _totw_lines(
            [
                (
                    "G",
                    "Андрей Шутов (Барыс) · 77",
                    "лучший вратарь недели: 98,3% отражённых "
                    "бросков, «сухарь» против «Сибири» (1:0)",
                ),
                (
                    "D",
                    "Валерий Орехов (Металлург) · 77",
                    "лучший защитник недели: 5 (2+3) очков "
                    "за 3 матча и победный гол в овертайме против «Торпедо»",
                ),
                (
                    "RW",
                    "Шелдон Ремпал (Салават Юлаев) · 78",
                    "лучший нападающий недели: 4 (3+1) очка за 3 матча",
                ),
                (
                    "C",
                    "Майкл Маклауд (Авангард) · 76",
                    "первый хет-трик в КХЛ, «Автомобилисту» (4:2)",
                ),
                ("LW", "Даниэль Спронг (Автомобилист) · 76", "дубль против «Металлурга»"),
                (
                    "C",
                    "Максим Загребин (Салават Юлаев) · 76",
                    "лучший новичок недели: 3 (1+2) очка и победная шайба «Нефтехимику»",
                ),
            ]
        )
        + _totw_tail()
    )


def totw3_nhl_text() -> str:
    from hockey_bot.bot.texts import icon

    return (
        icon("trophy", "🏆")
        + "<b>Команда недели НХЛ · Week 03</b> (12–18 октября)\n\n"
        + _totw_lines(
            [
                (
                    "LW",
                    "Брэди Ткачук (Флорида) · 78",
                    "10 (6+4) очков, лучший нападающий недели в лиге",
                ),
                ("C", "Сэм Райнхарт (Флорида) · 78", "8 (5+3) очков"),
                ("RW", "Марк Стоун (Вегас) · 77", "7 (4+3) очков"),
                ("D", "Сет Джонс (Флорида) · 77", "9 передач, лучший защитник недели"),
                ("D", "Нил Пионк (Виннипег) · 76", "5 (1+4) очков, «+4»"),
                ("G", "Илья Сорокин (Айлендерс) · 76", "2 победы из 2, 94,5% отражённых бросков"),
            ]
        )
        + _totw_tail()
    )


def totw4_khl_text() -> str:
    from hockey_bot.bot.texts import icon

    return (
        icon("trophy", "🏆")
        + "<b>Команда недели КХЛ · Week 04</b> (19–25 октября)\n\n"
        + _totw_lines(
            [
                (
                    "G",
                    "Евгений Аликин (Автомобилист) · 77",
                    "лучший вратарь недели: 2 победы, 96,5% отражённых бросков",
                ),
                (
                    "D",
                    "Либор Шулак (Адмирал) · 77",
                    "лучший защитник недели: 5 (1+4) очков, «+4»",
                ),
                (
                    "C",
                    "Матвей Гуськов (Сочи) · 77",
                    "лучший нападающий недели: 5 (2+3) очков и две победные шайбы",
                ),
                ("RW", "Ярослав Лихачёв (Амур) · 76", "хет-трик «Барысу» (5:2)"),
                ("LW", "Виталий Абрамов (Амур) · 76", "дубль «Адмиралу» (3:0)"),
                ("D", "Иван Выдренков (Трактор) · 76", "гол в победе над «Ак Барсом» (3:1)"),
            ]
        )
        + _totw_tail("01.11")
    )


def totw4_nhl_text() -> str:
    from hockey_bot.bot.texts import icon

    return (
        icon("trophy", "🏆")
        + "<b>Команда недели НХЛ · Week 04</b> (19–25 октября)\n\n"
        + _totw_lines(
            [
                ("LW", "Кирилл Капризов (Миннесота) · 78", "6 (3+3) очков, «+5»"),
                ("C", "Леон Драйзайтль (Эдмонтон) · 78", "9 (6+3) очков за 3 матча"),
                ("RW", "Микко Рантанен (Даллас) · 77", "6 (4+2) очков"),
                ("D", "Адам Фокс (Рейнджерс) · 77", "7 передач"),
                ("D", "Морган Райлли (Торонто) · 76", "5 передач, «+4»"),
                ("G", "Девин Кули (Калгари) · 76", "2 победы из 2, 97,1% отражённых бросков"),
            ]
        )
        + _totw_tail("01.11")
    )


def totw5_khl_text() -> str:
    from hockey_bot.bot.texts import icon

    return (
        icon("trophy", "🏆")
        + "<b>Команда недели КХЛ · Week 05</b> (26 октября – 1 ноября)\n\n"
        + _totw_lines(
            [
                (
                    "G",
                    "Максим Моторыгин (Динамо Москва) · 78",
                    "лучший вратарь недели: 2 победы, 98,4% отражённых бросков, «сухарь» Минску",
                ),
                (
                    "D",
                    "Василий Мачулин (Амур) · 77",
                    "лучший защитник недели: 3 (1+2) очка, «+4»",
                ),
                (
                    "LW",
                    "Егор Виноградов (Торпедо) · 78",
                    "лучший нападающий недели: 6 (5+1) очков и две победные шайбы",
                ),
                ("RW", "Максим Мамин (ЦСКА) · 77", "4 (2+2) очка в двух победах, «+4»"),
                ("C", "Джованни Фьоре (Локомотив) · 76", "3 (1+2) очка в победе над «Сочи» (6:2)"),
                ("D", "Джейк Масси (Барыс) · 76", "2 (1+1) очка и 13 блокированных бросков"),
            ]
        )
        + _totw_tail("08.11")
    )


def totw5_nhl_text() -> str:
    from hockey_bot.bot.texts import icon

    return (
        icon("trophy", "🏆")
        + "<b>Команда недели НХЛ · Week 05</b> (26 октября – 1 ноября)\n\n"
        + _totw_lines(
            [
                ("LW", "Каттер Готье (Анахайм) · 78", "6 (5+1) очков, 19 бросков за 3 матча"),
                ("C", "Тейдж Томпсон (Баффало) · 78", "8 (5+3) очков за 3 матча, «+4»"),
                ("RW", "Мэтт Коронато (Калгари) · 77", "6 (1+5) очков, «+3»"),
                ("D", "Дрю Даути (Лос-Анджелес) · 77", "6 (1+5) очков, «+6»"),
                ("D", "Джексон Лакомб (Анахайм) · 76", "6 передач за 3 матча"),
                ("G", "Пётр Кочетков (Каролина) · 77", "3 победы из 3, 95,6% отражённых, «сухарь»"),
            ]
        )
        + _totw_tail("08.11")
    )


def _totm_tail() -> str:
    from hockey_bot.bot.texts import icon

    return (
        "\n\n"
        + icon("shop", "🛒")
        + "Любую карту месяца (OVR 81–83) можно взять за 15 000 монет — одну, до 30.11. "
        + "Ещё карты месяца дают сборка «Команда месяца», Элитный пак и топ-3 месяца "
        + "по победам — @nhlplay_bot"
    )


def totm10_khl_text() -> str:
    from hockey_bot.bot.texts import icon

    return (
        icon("trophy", "🏆")
        + "<b>Команда месяца КХЛ · Октябрь</b> — новая коллекция Team of the Month\n\n"
        + _totw_lines(
            [
                (
                    "G",
                    "Андрей Шутов (Барыс) · 82",
                    "лучший вратарь октября: 5 побед в 7 матчах, 94,57% отражённых бросков",
                ),
                (
                    "D",
                    "Янни Калдис (Северсталь) · 82",
                    "лучший защитник октября: 10 (2+8) очков в 13 матчах, «+11»",
                ),
                (
                    "RW",
                    "Нэйтан Тодд (Металлург) · 82",
                    "лучший нападающий октября: 12 (5+7) очков в 12 матчах",
                ),
                (
                    "C",
                    "Максим Загребин (Салават Юлаев) · 81",
                    "лучший новичок октября: 7 (3+4) очков в 11 матчах",
                ),
                ("LW", "Джастин Бэйли (Барыс) · 81", "лидер гонки бомбардиров лиги"),
                ("D", "Григорий Дронов (Трактор) · 81", "один из самых результативных защитников"),
            ]
        )
        + _totm_tail()
    )


def totm10_nhl_text() -> str:
    from hockey_bot.bot.texts import icon

    return (
        icon("trophy", "🏆")
        + "<b>Команда месяца НХЛ · Октябрь</b> — новая коллекция Team of the Month\n\n"
        + _totw_lines(
            [
                ("C", "Коннор Макдэвид (Эдмонтон) · 83", "35 (8+27) очков в 13 матчах, «+17»"),
                ("LW", "Кирилл Капризов (Миннесота) · 82", "24 (14+10) очка, 14 голов за месяц"),
                ("RW", "Давид Пастрняк (Бостон) · 81", "19 (8+11) очков"),
                ("D", "Куинн Хьюз (Миннесота) · 82", "20 (4+16) очков"),
                ("D", "Эван Бушар (Эдмонтон) · 81", "18 (4+14) очков, «+18»"),
                ("G", "Пётр Кочетков (Каролина) · 81", "9 побед в 9 матчах"),
            ]
        )
        + _totm_tail()
    )


def totw6_khl_text() -> str:
    from hockey_bot.bot.texts import icon

    return (
        icon("trophy", "🏆")
        + "<b>Команда недели КХЛ · Week 06</b> (2–8 ноября)\n\n"
        + _totw_lines(
            [
                (
                    "G",
                    "Никита Бояркин (Адмирал) · 82",
                    "лучший вратарь недели: 2 победы, 95,35% отражённых, «сухарь» СКА и гол",
                ),
                (
                    "D",
                    "Рушан Рафиков (Локомотив) · 81",
                    "лучший защитник недели: 6 (1+5) очков за 4 матча, «+4»",
                ),
                (
                    "RW",
                    "Нэйтан Легаре (Трактор) · 81",
                    "лучший нападающий недели: 4 (3+1) очка за 3 матча, «+5»",
                ),
                (
                    "C",
                    "Никита Гусев (Сочи) · 81",
                    "победа в овертайме над минским «Динамо», 11 матчей подряд с очками",
                ),
                (
                    "LW",
                    "Егор Коробкин (Металлург) · 80",
                    "дубль, одна шайба в меньшинстве, в разгроме «Нефтехимика» 8:1",
                ),
                ("D", "Григорий Дронов (Трактор) · 80", "гол в камбэке над «Ак Барсом» 5:3"),
            ]
        )
        + _totw_tail("15.11")
    )


def totw6_nhl_text() -> str:
    from hockey_bot.bot.texts import icon

    return (
        icon("trophy", "🏆")
        + "<b>Команда недели НХЛ · Week 06</b> (2–8 ноября)\n\n"
        + _totw_lines(
            [
                ("LW", "Йеспер Братт (Нью-Джерси) · 80", "6 (1+5) очков за 4 матча, «+6»"),
                ("C", "Микаэль Гранлунд (Анахайм) · 82", "10 (2+8) очков за 4 матча, «+6»"),
                ("RW", "Беккетт Сеннеке (Анахайм) · 81", "10 (2+8) очков за 4 матча, «+5»"),
                ("D", "Эрик Чернак (Тампа-Бэй) · 81", "5 передач за 4 матча, «+5»"),
                ("D", "Томас Харли (Даллас) · 80", "5 (1+4) очков за 3 матча"),
                ("G", "Коннор Хеллебайк (Нью-Джерси) · 80", "3 победы из 3 и «сухарь»"),
            ]
        )
        + _totw_tail("15.11")
    )


def _event_picture() -> bytes:
    from hockey_bot.bot import rendering, texts
    from hockey_bot.game import bashkortostan, economy

    view = bashkortostan.View(True, 0, economy.BS_EVENT_WINS, False)
    return rendering.render_summary(texts.bashkortostan_event_text(view), "bashkortostan")


def _bundle_picture() -> bytes:
    from hockey_bot.bot import rendering, texts

    return rendering.render_summary(texts.offer_text("bs_bundle"), "offer")


def starter_text() -> str:
    from hockey_bot.bot.texts import icon
    from hockey_bot.game import coinpacks

    pack = economy.COIN_PACKS[economy.STARTER_PACK]
    return (
        icon("gift", "🎁")
        + f"<b>{economy.STARTER_TITLE} — {economy.STARTER_PRICE_RUB} ₽</b>\n\n"
        + "Самое выгодное предложение в FACEOFF — только для первой покупки:\n"
        + "• <b>Кирилл Капризов</b>, TOTS Rebirth, OVR 79 — огненный эксклюзив, есть "
        + "только в этом наборе\n"
        + "• карта Team of the Week на выбор\n"
        + f"• {pack['title']} ({coinpacks.odds_text(economy.STARTER_PACK)})\n"
        + f"• {economy.STARTER_COINS} монет\n\n"
        + "Один раз на аккаунт.\n"
        + f"Купить: напишите @{economy.BS_BUNDLE_SELLER} — кнопка ниже откроет чат."
    )


def _starter_picture() -> bytes:
    from hockey_bot.bot import rendering, texts

    return rendering.render_summary(texts.offer_text("starter"), "offer")


def gs_pack_text() -> str:
    from hockey_bot.bot.texts import icon

    return (
        icon("event", "🌍")
        + f"<b>{economy.GS_PACK_TITLE} — {economy.GS_PACK_PRICE_RUB} ₽</b>\n\n"
        + "Global Series · Finland 2026: НХЛ едет в Хельсинки, а в FACEOFF — новая коллекция. "
        + "Три огненных эксклюзива «Каролины», которых нет ни в одном другом паке:\n"
        + "• <b>Себастьян Ахо</b>, C, OVR 83\n"
        + "• <b>Андрей Свечников</b>, RW, OVR 82\n"
        + "• <b>Пётр Кочетков</b>, G, OVR 82\n\n"
        + "В паке — одна карта, которой у вас ещё нет: шансы равные, повторов не бывает. "
        + "Три пака — вся коллекция.\n"
        + f"Купить: напишите @{economy.BS_BUNDLE_SELLER} — кнопка ниже откроет чат."
    )


def _seller_for(code: str) -> str:
    from hockey_bot.bot.keyboards import seller_url_for

    return seller_url_for(code)


def _hw_bundle_picture() -> bytes:
    from hockey_bot.bot import rendering, texts

    return rendering.render_summary(texts.offer_text("hw_bundle"), "offer")


def _hw_seller() -> str:
    from hockey_bot.bot.keyboards import seller_url_for

    return seller_url_for("hw_bundle")


def _button(text: str, url: str | None = None, action: str | None = None) -> InlineKeyboardButton:
    if url:
        return InlineKeyboardButton(text=text, url=url)
    from hockey_bot.bot.callbacks import MenuCb

    return InlineKeyboardButton(text=text, callback_data=MenuCb(action=action).pack())


def trick_soon_text() -> str:
    from hockey_bot.bot.texts import TRICK_RULES, icon, trick_prizes_text
    from hockey_bot.game import trick

    head = (
        "Trick or Treating уже идёт!"
        if datetime.now(UTC) >= trick.START
        else "В полночь — Trick or Treating!"
    )
    return (
        icon("gift", "🎃")
        + f"<b>{head}</b> Как играть — в видео.\n\n"
        + f"31.10 с 00:00 до 24:00 МСК у каждого своя улица из {economy.TRICK_DOORS} домов. "
        + "Стучись в двери: Treat, Trick или сюрприз. Ведьмины часы в 12:00, 18:00 и 23:00 — "
        + "конфеты ×2.\n\n"
        + TRICK_RULES
        + "\n\n"
        + trick_prizes_text()
    )


def trick_day_text() -> str:
    from hockey_bot.bot.texts import icon

    return (
        icon("gift", "🎃")
        + "<b>Trick or Treating идёт!</b>\n\n"
        + "В 12:00 МСК первый ведьмин час: 20 минут конфеты ×2. Стуки ждут — "
        + "король Хэллоуина получит эксклюзив Анже Копитар 79, один на весь сервер."
    )


def bears_text() -> str:
    from hockey_bot.bot.texts import icon

    return (
        icon("gift", "🎁")
        + f"<b>{economy.BEARS['title']}!</b>\n\n"
        + f"Разыгрываем {economy.BEARS['winners']} хэллоуинских мишки.\n\n"
        + icon("check", "✅")
        + "Условие одно: сыграй хотя бы 1 матч сегодня, 31.10, до 22:00 МСК. Матчи, сыгранные "
        + "с полуночи, уже считаются.\n"
        + icon("trophy", "🏆")
        + "В 22:00 бот случайно выберет 3 победителей и напишет им. Итоги — в канале."
    )


def neon_start_text() -> str:
    from hockey_bot.bot.texts import icon
    from hockey_bot.game import neon

    end = (neon.END + timedelta(hours=3) - timedelta(seconds=1)).strftime("%d.%m")
    cash = economy.NEON_WIN_CASH
    return (
        icon("event", "🌴")
        + f"<b>{economy.NEON_TITLE}</b>\n"
        + f"Новый ивент в @nhlplay_bot — уже идёт, до {end} включительно.\n\n"
        + "Побеждай в рейтинговых матчах: каждая победа — грязный кэш и звезда розыска. "
        + f"Чем выше розыск, тем жирнее куш — от {cash[0]} до {cash[-1]} за победу. "
        + f"Проиграешь на {economy.NEON_ARREST_STARS}+ звёздах — арест, половина кэша сгорает. "
        + "Успей отмыть!\n\n"
        + icon("check", "✅")
        + f"{economy.NEON_CONTRACTS_PER_DAY} контракта каждый день\n"
        + icon("shop", "🛒")
        + "Магазин: карты Neon Coast 81–82 — Карлссон, Орлов, Минтюков, Смит и «Сочи»: "
        + "Гусев, Гуськов, Грэм, Андреянов\n"
        + icon("gift", "🎁")
        + "«Большое ограбление» — общая цель сервера, награда каждому\n"
        + icon("cards", "🗺")
        + f"Ахо 82 — за {economy.NEON_MAP_CONTRACTS} контрактов\n"
        + icon("trophy", "🏆")
        + "Топ: 1 место — единственный на сервере <b>Айкел 82</b>, 2–3 — <b>Ткачак 82</b>"
    )


def make_launch_text() -> str:
    from hockey_bot.bot.texts import icon
    from hockey_bot.game import make

    c = economy.MAKE_CONTESTS[0]
    return (
        icon("cards", "🎨")
        + "<b>Новый раздел — FACEOFF MAKE</b>\n\n"
        + "Конкурсы дизайна от игроков: рисуете свою карточку по нашему шаблону — лучшая "
        + "работа становится настоящей картой в игре.\n\n"
        + icon("event", "❄️")
        + f"<b>Первый конкурс — «{c['title']}».</b> {c['task']}\n\n"
        + icon("check", "✅")
        + "Скачайте шаблон в разделе, нарисуйте свою версию и отправьте её там же. "
        + f"До {economy.MAKE_MAX_WORKS} работ на игрока.\n"
        + icon("gift", "🎁")
        + f"Приз: {c['prize']}.\n"
        + icon("history", "⏳")
        + f"Работы {make.until_phrase(c)}, итоги {c['result']}.\n\n"
        + "Раздел — кнопка ниже, меню «Ещё…» или /make."
    )


def make_free_text() -> str:
    """FACEOFF MAKE «Свободная тема»: players, the chat and the channel at the start."""
    from hockey_bot.bot.texts import icon
    from hockey_bot.game import make

    c = make.by_key("free1")
    return (
        icon("cards", "🎨")
        + f"<b>FACEOFF MAKE · «{c['title']}» — 2 дня</b>\n\n"
        + f"{c['task']}\n\n"
        + icon("check", "✅")
        + "Скачайте наш шаблон в разделе для примера, нарисуйте свой и отправьте его там же. "
        + f"До {economy.MAKE_MAX_WORKS} работ на игрока.\n"
        + icon("gift", "🎁")
        + f"Приз: {c['prize']}.\n"
        + icon("coin", "🪙")
        + f"За участие — {c['participation_coins']} монет каждому, чья работа останется в "
        + "галерее.\n"
        + icon("history", "⏳")
        + f"Работы {make.until_phrase(c)}, итоги {c['result']}.\n\n"
        + "Раздел — кнопка ниже, меню «Ещё…» или /make."
    )


def valhalla_start_text() -> str:
    from hockey_bot.bot.texts import icon

    r = economy.PASS_RULES["s2"]
    title, runes, *_ = economy.FORGE_ITEMS["legend"]
    return (
        icon("pass", "🎟")
        + "<b>FACEOFF Pass · Сезон 2 «Вальхалла» начался!</b>\n\n"
        + "Пасс переделан с нуля:\n"
        + icon("play", "🏒")
        + "первые уровни быстрые: 3 матча в день и задания — около 18 уровней за сезон\n"
        + icon("trophy", "🏆")
        + f"первая победа дня +{r['first_win_xp']} опыта, последняя неделя — опыт "
        + f"×{r['final_mult']:g}\n"
        + icon("xp", "⚡")
        + "после 30-го — бонусные уровни без лимита\n"
        + icon("gift", "🎁")
        + "каждый уровень даёт руны: в «Кузне» — карты Вальхаллы, карты до 74, опыт звену и "
        + f"легенда {title.split('· ')[-1]} за {runes} рун\n\n"
        + icon("cards", "🃏")
        + "Бесплатно: награда на каждом уровне, на 30-м — карта Вальхаллы на выбор.\n"
        + icon("plus", "💎")
        + f"<b>FACEOFF Pass+ · {economy.PASS_PLUS_PRICE_RUB} ₽</b>: Петтерссон 77 и "
        + "оформление «Вальхалла» сразу, Далин 78, Рантанен 80, 4 TOTW и 9 карт до 75 на "
        + "выбор, руны ×3. "
        + f"«Рывок» за {economy.PASS_BOOST_PRICE_RUB} ₽ — Pass+ и сразу "
        + f"+{economy.PASS_BOOST_LEVELS} уровней.\n\n"
        + "Ничего случайного: все награды видны заранее."
    )


def _pass_offer_picture() -> bytes:
    from hockey_bot.bot import rendering, texts

    return rendering.render_summary(texts.offer_text("pass_plus"), "offer")


def sp_bundle_post_text() -> str:
    from hockey_bot.bot.texts import icon

    return (
        icon("packs", "🎁")
        + f"<b>Стимпанк · Ранний доступ — {economy.SP_BUNDLE_PRICE_RUB} ₽</b>\n\n"
        + "Ивент «Стимпанк» начнётся 16.11, а набор уже в продаже — что в нём, в видео.\n\n"
        + f"• {economy.SP_BUNDLE_PICKS} стимпанк-карты — выбираете сами\n"
        + "• <b>Максим Мамин</b>, OVR 81 — огненный эксклюзив, только в этом наборе\n"
        + "• оформление «Стимпанк» для всех экранов бота\n"
        + f"• {economy.SP_BUNDLE_GEARS} шестерёнок и {economy.SP_BUNDLE_BLUEPRINTS} чертежа "
        + "на снаряжение и крафт с первого дня\n\n"
        + "Ничего случайного: всё, что в наборе, видно заранее. В продаже до 30.11.\n"
        + f"Купить: напишите @{economy.BS_BUNDLE_SELLER} — кнопка ниже откроет чат."
    )


def sp_start_text() -> str:
    from hockey_bot.bot.texts import icon

    craft = ", ".join(name for _, _, _, name in economy.SP_CRAFT)
    return (
        icon("event", "⚙")
        + "<b>Ивент «Стимпанк» начался!</b> Как играть — в видео.\n\n"
        + icon("play", "🏒")
        + f"Матчи дают шестерёнки: победа +{economy.SP_GEARS_WIN}, поражение "
        + f"+{economy.SP_GEARS_LOSS} (первые {economy.SP_GEAR_MATCHES_PER_DAY} матчей дня).\n"
        + icon("gears", "⚙")
        + f"Шестерёнки — на чертёж ({economy.SP_BLUEPRINT_PRICE}), стимпанк-карту на выбор "
        + f"({economy.SP_CARD_PRICE}) и снаряжение ({economy.SP_GEAR_PRICE}).\n"
        + icon("lineup", "🛡")
        + f"Снаряжение надевается на карточки звена ({economy.SP_GEAR_SLOTS} сразу) и "
        + "улучшается: сталь → латунь → золото.\n"
        + icon("cards", "🃏")
        + f"Крафт из чертежей и шестерёнок: {craft}.\n\n"
        + "Ивент идёт до 30.11. 01.12 шестерёнки, чертежи и снаряжение сгорают — "
        + "собранные карты остаются."
    )


def _sp_offer_picture() -> bytes:
    from hockey_bot.bot.rendering import render_summary
    from hockey_bot.bot.texts import offer_text

    return render_summary(offer_text("sp_bundle"), "offer")


def _king_picture() -> bytes:
    from hockey_bot.bot.rendering import asset_name
    from hockey_bot.paths import project_root

    return (project_root() / "data/season_cards" / asset_name(economy.TRICK_KING, 0)).read_bytes()


def _seller() -> str:
    from hockey_bot.bot.keyboards import seller_url

    return seller_url()


@dataclass(frozen=True, slots=True)
class Post:
    code: str
    image: str | Callable[[], bytes]  # a file under data/ or a renderer
    text: str | Callable[[], str]
    dm_buttons: Callable[[str], list[InlineKeyboardButton]]  # bot username -> buttons
    public_buttons: Callable[[str], list[InlineKeyboardButton]] | None = None  # chat + channel
    after: tuple[str, int] | None = None  # (code of an earlier post, seconds after it started)
    at: str | None = None  # not before this moment (UTC, ISO); a later post waits for it
    dm: bool = True  # False: only the public post, no message to the players
    channel_only: bool = False  # the public post goes to the channel, not to the chat
    until: str | None = None  # stale from this moment (UTC, ISO): a late deploy skips the post
    video: str | None = None  # a video under data/ sent instead of the picture (DMs and public)


POSTS: tuple[Post, ...] = (
    Post(
        "chattop1",
        "announce/chat_top.jpg",
        chat_top_text,
        lambda bot: [_button("Зайти в чат", url="https://t.me/nhl_card")],
    ),
    # «Земля Салавата»: the event first, the bundle five minutes later; players, chat, channel
    Post(
        "salavat_event",
        _event_picture,
        salavat_event_text,
        lambda bot: [_button("Открыть ивент", action="bs")],
        lambda bot: [_button("Играть в боте", url=f"https://t.me/{bot}")],
    ),
    Post(
        "salavat_bundle",
        _bundle_picture,
        salavat_bundle_text,
        lambda bot: [
            _button("Купить", url=_seller()),
            _button("Что в наборе", action="offer_bs_bundle"),
        ],
        lambda bot: [_button("Купить", url=_seller())],
        after=("salavat_event", 300),
    ),
    # Transfers: players only (the gift and the challenges are in the bot)
    Post(
        "transfers",
        "announce/transfers.jpg",
        transfers_text,
        lambda bot: [
            _button("Забрать подарок", action="packs"),
            _button("Трансферные сборки", action="sbc"),
        ],
    ),
    # Creators: the launch of the section, to players, the chat and the channel
    Post(
        "creators_launch",
        _creators_picture,
        creators_text,
        lambda bot: [_button("Открыть «Креаторы»", action="creators")],
        lambda bot: [_button("Играть в боте", url=f"https://t.me/{bot}")],
    ),
    # TOTW Week 03: the channel only, KHL first and NHL a minute later
    Post(
        "totw3_khl",
        "announce/totw_03_khl.jpg",
        totw3_khl_text,
        lambda bot: [],
        lambda bot: [_button("Играть в боте", url=f"https://t.me/{bot}")],
        dm=False,
        channel_only=True,
    ),
    Post(
        "totw3_nhl",
        "announce/totw_03_nhl.jpg",
        totw3_nhl_text,
        lambda bot: [],
        lambda bot: [_button("Играть в боте", url=f"https://t.me/{bot}")],
        after=("totw3_khl", 60),
        dm=False,
        channel_only=True,
    ),
    # the same TOTW Week 03 posts to every player, with a button to the week's offer
    Post(
        "totw3_khl_dm",
        "announce/totw_03_khl.jpg",
        totw3_khl_text,
        lambda bot: [_button("Взять карту недели", action="packs")],
    ),
    Post(
        "totw3_nhl_dm",
        "announce/totw_03_nhl.jpg",
        totw3_nhl_text,
        lambda bot: [_button("Взять карту недели", action="packs")],
        after=("totw3_khl_dm", 60),
    ),
    # Halloween early access at the new price (480 ₽), sold by the seller: players, chat, channel
    Post(
        "hw_bundle_480",
        _hw_bundle_picture,
        halloween_bundle_post_text,
        lambda bot: [
            _button("Купить", url=_hw_seller()),
            _button("Что в наборе", action="offer_hw_bundle"),
        ],
        lambda bot: [_button("Купить", url=_hw_seller())],
    ),
    # «Неделя подарков»: players only, the moment the first gift opens (13.10 12:00 MSK).
    # Partner contest FPHL × FACEOFF: our channel only, FPHL forwards it from there
    Post(
        "contest_fphl",
        "announce/contest_fphl.jpg",
        contest_fphl_text,
        lambda bot: [],
        lambda bot: [_button("Участвовать", url=f"https://t.me/{bot}?start=c_fphl")],
        dm=False,
        channel_only=True,
    ),
    # Packs with chances are back: players, the chat and the channel right after the release
    Post(
        "packs_back",
        "announce/packs_back.jpg",
        packs_back_text,
        lambda bot: [_button("Открыть паки", action="cpacks")],
        lambda bot: [_button("Открыть пак", url=f"https://t.me/{bot}")],
    ),
    # TOTW Week 04: the channel (KHL, then NHL a minute later), then every player
    Post(
        "totw4_khl",
        "announce/totw_04_khl.jpg",
        totw4_khl_text,
        lambda bot: [],
        lambda bot: [_button("Играть в боте", url=f"https://t.me/{bot}")],
        dm=False,
        channel_only=True,
    ),
    Post(
        "totw4_nhl",
        "announce/totw_04_nhl.jpg",
        totw4_nhl_text,
        lambda bot: [],
        lambda bot: [_button("Играть в боте", url=f"https://t.me/{bot}")],
        after=("totw4_khl", 60),
        dm=False,
        channel_only=True,
    ),
    Post(
        "totw4_khl_dm",
        "announce/totw_04_khl.jpg",
        totw4_khl_text,
        lambda bot: [_button("Взять карту недели", action="packs")],
    ),
    Post(
        "totw4_nhl_dm",
        "announce/totw_04_nhl.jpg",
        totw4_nhl_text,
        lambda bot: [_button("Взять карту недели", action="packs")],
        after=("totw4_khl_dm", 60),
    ),
    # TOTW Week 05 (the new Holo design): the channel, then every player
    Post(
        "totw5_khl",
        "announce/totw_05_khl.jpg",
        totw5_khl_text,
        lambda bot: [],
        lambda bot: [_button("Играть в боте", url=f"https://t.me/{bot}")],
        dm=False,
        channel_only=True,
    ),
    Post(
        "totw5_nhl",
        "announce/totw_05_nhl.jpg",
        totw5_nhl_text,
        lambda bot: [],
        lambda bot: [_button("Играть в боте", url=f"https://t.me/{bot}")],
        after=("totw5_khl", 60),
        dm=False,
        channel_only=True,
    ),
    Post(
        "totw5_khl_dm",
        "announce/totw_05_khl.jpg",
        totw5_khl_text,
        lambda bot: [_button("Взять карту недели", action="packs")],
    ),
    Post(
        "totw5_nhl_dm",
        "announce/totw_05_nhl.jpg",
        totw5_nhl_text,
        lambda bot: [_button("Взять карту недели", action="packs")],
        after=("totw5_khl_dm", 60),
    ),
    # TOTW Week 06 (80–82, one below Team of the Month): the channel, then every player
    Post(
        "totw6_khl",
        "announce/totw_06_khl.jpg",
        totw6_khl_text,
        lambda bot: [],
        lambda bot: [_button("Играть в боте", url=f"https://t.me/{bot}")],
        dm=False,
        channel_only=True,
    ),
    Post(
        "totw6_nhl",
        "announce/totw_06_nhl.jpg",
        totw6_nhl_text,
        lambda bot: [],
        lambda bot: [_button("Играть в боте", url=f"https://t.me/{bot}")],
        after=("totw6_khl", 60),
        dm=False,
        channel_only=True,
    ),
    Post(
        "totw6_khl_dm",
        "announce/totw_06_khl.jpg",
        totw6_khl_text,
        lambda bot: [_button("Взять карту недели", action="packs")],
    ),
    Post(
        "totw6_nhl_dm",
        "announce/totw_06_nhl.jpg",
        totw6_nhl_text,
        lambda bot: [_button("Взять карту недели", action="packs")],
        after=("totw6_khl_dm", 60),
    ),
    # Team of the Month · October (the new collection, Platinum): the channel, then every player
    Post(
        "totm10_khl",
        "announce/totm_oct_khl.jpg",
        totm10_khl_text,
        lambda bot: [],
        lambda bot: [_button("Играть в боте", url=f"https://t.me/{bot}")],
        dm=False,
        channel_only=True,
    ),
    Post(
        "totm10_nhl",
        "announce/totm_oct_nhl.jpg",
        totm10_nhl_text,
        lambda bot: [],
        lambda bot: [_button("Играть в боте", url=f"https://t.me/{bot}")],
        after=("totm10_khl", 60),
        dm=False,
        channel_only=True,
    ),
    Post(
        "totm10_khl_dm",
        "announce/totm_oct_khl.jpg",
        totm10_khl_text,
        lambda bot: [_button("Взять карту месяца", action="packs")],
    ),
    Post(
        "totm10_nhl_dm",
        "announce/totm_oct_nhl.jpg",
        totm10_nhl_text,
        lambda bot: [_button("Взять карту месяца", action="packs")],
        after=("totm10_khl_dm", 60),
    ),
    # FACEOFF MAKE: the new section and its first contest, to every player (the channel has
    # its own post)
    Post(
        "make_launch",
        "make/ny27_template.png",
        make_launch_text,
        lambda bot: [_button("Открыть FACEOFF MAKE", action="make")],
        until=economy.MAKE_CONTESTS[0]["end"],
    ),
    # Timed posts stay last: run() sends the posts one by one and this one waits for its time.
    Post(
        "gift_week",
        "announce/gift_week.jpg",
        gift_week_text,
        lambda bot: [_button("Забрать подарок", action="packs")],
        at=economy.GIFT_WEEK_START,
    ),
    # «Охота за элитой»: players, the chat and the channel at the start
    Post(
        "hunt_start",
        _hunt_picture,
        hunt_text,
        lambda bot: [_button("Открыть ивент", action="hunt")],
        lambda bot: [_button("Играть в боте", url=f"https://t.me/{bot}")],
        at=economy.HUNT_POST_AT,
    ),
    # «Стартовый набор»: players, the chat and the channel at 12:00 MSK on 20.10
    Post(
        "starter_launch",
        _starter_picture,
        starter_text,
        lambda bot: [
            _button("Купить", url=_seller_for("starter")),
            _button("Что в наборе", action="offer_starter"),
        ],
        lambda bot: [_button("Открыть бота", url=f"https://t.me/{bot}")],
        at=economy.STARTER_POST_AT,
    ),
    # LIVE collection: players, the chat and the channel at its start (26.10 12:00 MSK)
    Post(
        "live",
        "announce/live.jpg",
        live_text,
        lambda bot: [_button("Забрать Смита", action="shop_live")],
        lambda bot: [_button("Забрать Смита", url=f"https://t.me/{bot}")],
        at=economy.LIVE_START,
    ),
    # «Trick or Treating»: the evening before (players, chat, channel) and a reminder before noon
    Post(
        "trick_soon",
        _king_picture,
        trick_soon_text,
        lambda bot: [_button("Открыть ивент", action="trick")],
        lambda bot: [_button("Открыть бота", url=f"https://t.me/{bot}?start=trick")],
        at=economy.TRICK_POST_AT,
        until="2026-10-31T18:00:00+00:00",  # the guide is useful while the day runs, not after 21:00
        video="announce/trick_guide.mp4",
    ),
    # «Розыгрыш мишек»: every player and our channel (not the chat), until the draw
    Post(
        "bears",
        "announce/bears.jpg",
        bears_text,
        lambda bot: [_button("Сыграть матч", action="play")],
        lambda bot: [_button("Сыграть матч", url=f"https://t.me/{bot}")],
        at=economy.BEARS["post_at"],
        until=economy.BEARS["end"],
        channel_only=True,
    ),
    Post(
        "trick_day",
        _king_picture,
        trick_day_text,
        lambda bot: [_button("Стучаться в двери", action="trick")],
        at=economy.TRICK_REMIND_AT,
        until="2026-10-31T18:00:00+00:00",  # not after 21:00 MSK
    ),
    # FACEOFF Pass season 2 «Вальхалла» (01.11 10:00 MSK, at the start): players, the chat and the channel
    Post(
        "valhalla_start",
        _pass_offer_picture,
        valhalla_start_text,
        lambda bot: [
            _button("Открыть FACEOFF Pass", action="pass"),
            _button("Кузня", action="forge"),
        ],
        lambda bot: [_button("Играть в боте", url=f"https://t.me/{bot}")],
        at=economy.PASS_S2_POST_AT,
        until=economy.NHL_PASS_SEASONS[1][3],
    ),
    # «Элита FACEOFF»: players, the chat and the channel at the start, a reminder 2 hours before
    # the end
    Post(
        "elite_start",
        "announce/elite.jpg",
        elite_text,
        lambda bot: [_button("Проверить аву", action="elite")],
        lambda bot: [_button("Вступить в элиту", url=f"https://t.me/{bot}?start=elite")],
        at=economy.ELITE_POST_AT,
        until=economy.ELITE_END,
    ),
    Post(
        "elite_last",
        "announce/elite.jpg",
        elite_last_text,
        lambda bot: [_button("Открыть ивент", action="elite")],
        lambda bot: [_button("Вступить в элиту", url=f"https://t.me/{bot}?start=elite")],
        at=economy.ELITE_LAST_POST_AT,
        until=economy.ELITE_END,
    ),
    # «Neon Coast: Большой куш» (07.11 – 20.11): only our channel, at once
    Post(
        "neon_start",
        "announce/neon.jpg",
        neon_start_text,
        lambda bot: [],
        lambda bot: [_button("Играть в Neon Coast", url=f"https://t.me/{bot}?start=neon")],
        at=economy.NEON_START,
        until=economy.NEON_END,
        dm=False,
        channel_only=True,
    ),
    # «Стимпанк · Ранний доступ» on sale (09.11 12:00 MSK): players, the chat and the channel
    Post(
        "sp_bundle",
        _sp_offer_picture,
        sp_bundle_post_text,
        lambda bot: [
            _button("Купить", url=_seller_for("sp_bundle")),
            _button("Что в наборе", action="offer_sp_bundle"),
        ],
        lambda bot: [_button("Купить", url=_seller_for("sp_bundle"))],
        at=economy.SP_BUNDLE_POST_AT,
        until=economy.SP_BUNDLE_SALE[1],
        video="announce/sp_early_guide.mp4",
    ),
    # FACEOFF MAKE «Свободная тема»: players, the chat and the channel at the start
    Post(
        "make_free1",
        "make/ny27_template.png",
        make_free_text,
        lambda bot: [_button("Открыть FACEOFF MAKE", action="make")],
        lambda bot: [_button("Участвовать", url=f"https://t.me/{bot}?start=make")],
        at="2026-11-11T07:00:00+00:00",  # 11.11 10:00 MSK, the start
        until="2026-11-13T07:00:00+00:00",
    ),
    # «Пак Global Series» on sale (15.11 11:30 MSK): players, the chat and the channel
    Post(
        "gs_pack",
        "announce/gs_pack.jpg",
        gs_pack_text,
        lambda bot: [
            _button("Купить", url=_seller_for("gs_pack")),
            _button("Что в паке", action="offer_gs_pack"),
        ],
        lambda bot: [_button("Купить", url=_seller_for("gs_pack"))],
        at=economy.GS_PACK_POST_AT,
        until="2026-11-17T21:00:00+00:00",  # a deploy later than 18.11 skips it
    ),
    # «Стимпанк» starts (16.11 12:00 MSK): the guide video to players, the chat and the channel
    Post(
        "sp_start",
        _sp_offer_picture,
        sp_start_text,
        lambda bot: [_button("Открыть ивент", action="sp")],
        lambda bot: [_button("Играть в боте", url=f"https://t.me/{bot}")],
        at=economy.SP_START_POST_AT,
        until=economy.SP_END,
        video="announce/sp_guide.mp4",
    ),
)


async def _pending(sf, code: str, started: datetime | None = None) -> list[tuple[int, int]]:
    """Players who have not got the post yet. Only accounts that existed when the post started:
    a newcomer who joins later must not get old posts after every restart."""
    done = select(RewardGrant.user_id).where(RewardGrant.source_key == f"announce:{code}")
    async with sf() as session:
        query = select(User.id, User.tg_id).where(
            User.is_bot.is_(False), User.is_banned.is_(False), User.id.not_in(done)
        )
        if started is not None:
            query = query.where(User.created_at <= started)
        rows = await session.execute(query.order_by(User.id))
        return [(a, b) for a, b in rows.all()]


async def _started(sf, code: str, mark: bool) -> datetime | None:
    """When the post started going out (set once, so a restart keeps the 5 minutes)."""
    key = f"announce:{code}:at"
    async with sf() as session, session.begin():
        if mark:
            await session.execute(
                insert(AppSetting)
                .values(key=key, value={"at": datetime.now(UTC).isoformat()})
                .on_conflict_do_nothing(index_elements=["key"])
            )
        row = await session.get(AppSetting, key)
    return datetime.fromisoformat(row.value["at"]) if row else None


def _photo(post: Post) -> object:
    if post.video:
        return FSInputFile(project_root() / "data" / post.video)
    if callable(post.image):
        return BufferedInputFile(post.image(), f"{post.code}.jpg")
    return FSInputFile(project_root() / "data" / post.image)


async def _send(bot, chat_id, post: Post, media: object, text: str, markup):
    """The post's picture, or its video, with the caption and buttons."""
    if post.video:
        return await bot.send_video(
            chat_id,
            media,
            caption=text,
            parse_mode="HTML",
            reply_markup=markup,
            supports_streaming=True,
            width=720,
            height=1280,
        )
    return await bot.send_photo(
        chat_id, media, caption=text, parse_mode="HTML", reply_markup=markup
    )


def _file_id(post: Post, msg) -> str | None:
    """The uploaded file of a sent post, reused for the next messages (one upload)."""
    if post.video:
        return msg.video.file_id if msg.video else None
    return msg.photo[-1].file_id if msg.photo else None


async def _public(bot, sf, post: Post, text: str, username: str) -> None:
    """Once to our chat and our channel (recorded before sending: never twice)."""
    from hockey_bot.bot.community_sync import once, targets

    if post.public_buttons is None:
        return
    async with sf() as session, session.begin():
        first = await once(session, f"announce:{post.code}:public")
    if not first:
        return
    markup = InlineKeyboardMarkup(inline_keyboard=[[b] for b in post.public_buttons(username)])
    media = _photo(post)
    for target in [economy.SOCIAL_CARDS["channel"][1]] if post.channel_only else targets():
        try:
            msg = await _send(bot, target, post, media, text, markup)
            media = _file_id(post, msg) or media
        except Exception:
            log.warning("announce public post failed", exc_info=True)


async def send_post(bot, sf, post: Post, username: str = "nhlplay_bot") -> tuple[int, int]:
    if post.at:
        wait = (datetime.fromisoformat(post.at) - datetime.now(UTC)).total_seconds()
        if wait > 0:
            await asyncio.sleep(wait)
    if post.after:
        earlier, delay = post.after
        started = await _started(sf, earlier, mark=False)
        if started is None:  # the earlier post has not gone out yet
            return 0, 0
        wait = (started + timedelta(seconds=delay) - datetime.now(UTC)).total_seconds()
        if wait > 0:
            await asyncio.sleep(wait)
    if post.until and datetime.now(UTC) >= datetime.fromisoformat(post.until):
        return 0, 0
    started = await _started(sf, post.code, mark=True)
    text = post.text() if callable(post.text) else post.text
    await _public(bot, sf, post, text, username)
    if not post.dm:
        log.info(f"announce {post.code}: public only")
        return 0, 0
    markup = InlineKeyboardMarkup(inline_keyboard=[[b] for b in post.dm_buttons(username)])
    photo: object = _photo(post)
    sent = failed = 0
    for user_id, tg_id in await _pending(sf, post.code, started):
        try:
            msg = await _send(bot, tg_id, post, photo, text, markup)
            photo = _file_id(post, msg) or photo  # upload once, then reuse
            sent += 1
        except TelegramRetryAfter as exc:
            await asyncio.sleep(exc.retry_after)
            continue  # this player gets it on the next start
        except TelegramForbiddenError:
            failed += 1
        except Exception:
            log.warning("announce failed", exc_info=True)
            failed += 1
        async with sf() as session, session.begin():
            await grant_once(session, user_id, f"announce:{post.code}")
        await asyncio.sleep(0.05)
    log.info(f"announce {post.code}: sent {sent}, failed {failed}")
    return sent, failed


async def run(bot, sf) -> None:
    await asyncio.sleep(40)
    try:
        username = (await bot.get_me()).username or "nhlplay_bot"
    except Exception:
        username = "nhlplay_bot"
    for post in POSTS:
        try:
            await send_post(bot, sf, post, username)
        except Exception:
            log.exception("announce run failed")
