"""Legal documents, prices and support info: one source for the bot and the web pages.

Every document is a list of (heading, paragraph) sections. Prices are taken from economy,
so the documents never disagree with the shop.
"""

from __future__ import annotations

from html import escape

from hockey_bot.game import economy

PROJECT = "FACEOFF"
BOT_USERNAME = "nhlplay_bot"
EDITION = "5 октября 2026 года"
OPERATOR = "администрация проекта FACEOFF"
PAYMENT_PROVIDER = "Platega"
PAYMENT_METHOD = "СБП — QR-код или ссылка на оплату в приложении банка"
SUPPORT_HOW = "команда /support в боте @nhlplay_bot (обращение получает администратор)"


def _rub(value: int) -> str:
    return f"{value:,}".replace(",", " ") + " ₽"


def _sale_dates() -> str:
    from datetime import datetime, timedelta

    start, end = (datetime.fromisoformat(x) + timedelta(hours=3) for x in economy.CAP_HIT_PACK_SALE)
    return f"с {start:%d.%m.%Y %H:%M} до {end:%d.%m.%Y %H:%M} (МСК)"


def plus_perks() -> list[str]:
    from hockey_bot.bot.texts import PLUS_PERKS

    return list(PLUS_PERKS)


AGREEMENT = (
    "Пользовательское соглашение",
    "Условия использования Telegram-бота FACEOFF (@nhlplay_bot).",
    [
        (
            "1. Сервис",
            "FACEOFF — хоккейная карточная игра в Telegram: коллекция карточек, матчи против "
            "других игроков, события и обмены. Запуск бота означает согласие с этим "
            "соглашением и Политикой конфиденциальности. Если вы не согласны, не пользуйтесь ботом.",
        ),
        (
            "2. Возраст",
            "Если вам меньше 18 лет, платные покупки совершаются только с согласия родителей "
            "или других законных представителей.",
        ),
        (
            "3. Игровые ценности",
            "Монеты, карточки, карты к выбору, очки и награды — игровые данные. Они не имеют денежной "
            "стоимости, не выводятся и не обмениваются на деньги. Обмен карточками разрешён "
            "только внутри игры; продажа аккаунтов, карточек и монет за деньги или другие "
            "ценности запрещена.",
        ),
        (
            "4. Правила поведения",
            "Нельзя нарушать закон и права других людей, оскорблять игроков в чате обменов, "
            "обманывать, использовать ошибки, скрипты и несколько аккаунтов для получения "
            "наград, мешать работе сервиса. За нарушения доступ может быть ограничен, а "
            "полученные нечестно награды — списаны.",
        ),
        (
            "5. Соперники",
            "Если живой соперник долго не находится, матч может сыграть соперник под "
            "управлением компьютера. Награды за такой матч начисляются так же.",
        ),
        (
            "6. Платные услуги",
            f"Платные услуги и их цены указаны в разделе «Цены» (/prices). Оплата — {PAYMENT_METHOD} "
            f"через платёжный сервис {PAYMENT_PROVIDER}. До оплаты показываются итоговая цена, "
            "состав покупки и срок. Подписка FACEOFF+ не продлевается автоматически. "
            "Покупка выдаётся сразу после подтверждения оплаты.",
        ),
        (
            "7. Возвраты",
            "Если оплата прошла, а покупка не выдана, или произошла техническая ошибка, "
            "напишите в поддержку (/support): мы выдадим покупку или вернём деньги. Укажите "
            "дату, сумму и способ оплаты. Возврат после выдачи цифровой покупки возможен в "
            "случаях, предусмотренных законом. Соглашение не ограничивает права потребителя.",
        ),
        (
            "8. Доступность и ответственность",
            "Сервис предоставляется «как есть» и может быть временно недоступен из-за "
            "обслуживания, Telegram, сети или поставщиков. Мы исправляем подтверждённые "
            "ошибки, но не обещаем непрерывную работу. Баланс и состав игры могут меняться "
            "обновлениями.",
        ),
        (
            "9. Интеллектуальные права",
            "Интерфейс, тексты, оформление и программа FACEOFF принадлежат их правообладателям. "
            "Имена и статистика спортсменов используются для игры и не означают партнёрства "
            "с лигами или клубами.",
        ),
        (
            "10. Изменения и контакты",
            "Актуальная редакция всегда доступна по команде /terms. Продолжение игры после "
            f"изменений означает согласие с новой редакцией. Исполнитель: {OPERATOR}. "
            f"Связь: {SUPPORT_HOW}.",
        ),
    ],
)

PRIVACY = (
    "Политика конфиденциальности",
    "Какие данные FACEOFF получает, зачем и как их защищает.",
    [
        (
            "1. Какие данные обрабатываются",
            "Telegram ID, имя, username и язык из Telegram; игровые данные — сторона НХЛ/КХЛ, "
            "карточки, состав, матчи, монеты, обмены и сообщения в чате обменов; "
            "обращения в поддержку; сведения о покупках (дата, сумма, статус, номер платежа); "
            "технические журналы и сведения об ошибках. Паспортные данные и реквизиты "
            "банковских карт FACEOFF не запрашивает и не хранит.",
        ),
        (
            "2. Зачем нужны данные",
            "Чтобы вести аккаунт и игровой прогресс, подбирать соперников, показывать рейтинги, "
            "проводить обмены, выдавать покупки, отвечать в поддержке, защищать игру от "
            "мошенничества и улучшать сервис.",
        ),
        (
            "3. Кому передаются",
            "Telegram — для работы бота. Хостинг Railway — серверы могут находиться за пределами "
            f"Российской Федерации. Платёжные данные обрабатывают {PAYMENT_PROVIDER}, НСПК и "
            "банк плательщика; FACEOFF получает только статус и сумму платежа. Для партнёрских "
            "ивентов боту-партнёру передаются только Telegram ID и число сыгранных за ивент "
            "матчей. Другим лицам "
            "данные передаются только по закону или с согласия пользователя.",
        ),
        (
            "4. Что видят другие игроки",
            "Имя из Telegram, результаты матчей, место в рейтинге, а участники обмена — ваши "
            "карточки в обмене и сообщения чата обмена.",
        ),
        (
            "5. Хранение и защита",
            "Данные хранятся, пока существует аккаунт или пока это нужно для работы, учёта "
            "платежей и защиты сервиса. Применяются ограничение доступа, шифрование соединений "
            "и резервные копии. Абсолютная безопасность передачи данных через интернет не "
            "гарантируется.",
        ),
        (
            "6. Права пользователя",
            "Через /support можно запросить сведения о своих данных, их исправление или "
            "удаление аккаунта. Сведения о платежах могут храниться столько, сколько требует "
            "закон.",
        ),
        (
            "7. Изменения и контакты",
            f"Актуальная редакция доступна по команде /privacy. Оператор: {OPERATOR}. "
            f"Связь: {SUPPORT_HOW}.",
        ),
    ],
)


def prices() -> tuple[str, str, list[tuple[str, str]]]:
    perks = "; ".join(p[0].lower() + p[1:] if p[1:2].islower() else p for p in plus_perks())
    return (
        "Цены и тарифы",
        "Сколько стоит и что вы получаете. Без скрытых комиссий и автопродления.",
        [
            (
                "Бесплатно",
                "Матчи, состав, коллекция, монеты за матчи, карты на выбор за монеты, FACEOFF "
                "Pass (бесплатный трек), квесты, ивенты, обмены и реферальные награды. "
                "Монеты за деньги не продаются. В игре нет случайных наград: каждую карту вы "
                "выбираете сами, а награды за трофеи, сундуки и уровни известны заранее.",
            ),
            (
                f"FACEOFF+ — {_rub(economy.PLUS_PRICE_RUB)} за {economy.PLUS_DAYS} дней",
                f"Разовая оплата, без автопродления. Что даёт: {perks}.",
            ),
            (
                f"Карта Cap Hit на выбор — {_rub(economy.CAP_HIT_PACK_PRICE_RUB)}",
                "Вы сами выбираете одну карту Cap Hit из списка и видите её до оплаты. "
                f"В продаже {_sale_dates()}.",
            ),
            (
                f"Хэллоуин: ранний доступ — {_rub(economy.HW_BUNDLE_PRICE_RUB)}",
                f"{economy.HW_BUNDLE_PICKS} карты Haunted Ice, которые вы выбираете сами, "
                "эксклюзивная карта (только в этом наборе), оформление «Хэллоуин» для всех "
                f"экранов и {economy.HW_BUNDLE_CANDLES} свечей. В продаже с 11.10 (за неделю до "
                "старта) до конца ивента 01.11.",
            ),
            (
                f"Стимпанк: ранний доступ — {_rub(economy.SP_BUNDLE_PRICE_RUB)}",
                f"{economy.SP_BUNDLE_PICKS} карты Steampunk, которые вы выбираете сами, "
                "эксклюзивная карта (только в этом наборе), оформление «Стимпанк» для всех "
                f"экранов, {economy.SP_BUNDLE_GEARS} шестерёнок и {economy.SP_BUNDLE_BLUEPRINTS} "
                "чертежа. В продаже с 09.11 (за неделю до старта) до конца ивента 30.11. "
                "Шестерёнки и чертежи действуют только во время ивента.",
            ),
            (
                f"Набор «{economy.BS_BUNDLE_TITLE}» — {_rub(economy.BS_BUNDLE_PRICE_RUB)}",
                "Две эксклюзивные карты (только в этом наборе): Андрей Василевский, OVR 78, и "
                "Александр Жаровский, OVR 77; оформление «Башкортостан» для всех экранов и "
                f"{economy.BS_BUNDLE_COINS} монет. В продаже с 12.10 по 30.11. Пока оплата "
                f"в боте подключается, набор покупают через личное сообщение "
                f"@{economy.BS_BUNDLE_SELLER}, и он выдаётся вручную после оплаты.",
            ),
            (
                "Как платить",
                f"{PAYMENT_METHOD} через платёжный сервис {PAYMENT_PROVIDER}. FACEOFF не "
                "добавляет к цене комиссию; возможные комиссии банка зависят от вашего банка. "
                "Пока оплата подключается, кнопки покупки показывают «Доступно позже» и деньги "
                "не списывают.",
            ),
            ("Возвраты", "Условия — в пункте 7 Пользовательского соглашения (/terms)."),
        ],
    )


SUPPORT = (
    "Поддержка",
    "Обращение получает администратор FACEOFF, ответ придёт в чат с ботом.",
    [
        (
            "Как написать",
            "Отправьте боту @nhlplay_bot команду /support (или /paysupport для вопросов оплаты) "
            "и опишите вопрос одним сообщением. Каждое обращение получает номер.",
        ),
        (
            "Вопрос об оплате",
            "Укажите дату, сумму и способ оплаты. Никогда не присылайте номер карты, CVC, "
            "пароли и коды из SMS.",
        ),
        (
            "С чем помогаем",
            "Оплата и возвраты, невыданные покупки, ошибки в игре, обмены, удаление аккаунта и "
            "вопросы о данных.",
        ),
    ],
)


def documents() -> dict[str, tuple[str, str, list[tuple[str, str]]]]:
    return {"terms": AGREEMENT, "privacy": PRIVACY, "prices": prices(), "support": SUPPORT}


def as_telegram(key: str) -> str:
    title, lead, sections = documents()[key]
    parts = [f"<b>{escape(title)} · {PROJECT}</b>", escape(lead)]
    if key in ("terms", "privacy"):
        parts.append(f"Редакция: {EDITION}")
    for head, body in sections:
        parts.append(f"<b>{escape(head)}</b>\n{escape(body)}")
    return "\n\n".join(parts)


PAGES = {"terms": "agreement", "privacy": "privacy", "prices": "prices", "support": "support"}

_CSS = (
    "body{margin:0;background:#0b0d12;color:#e9edf3;font:16px/1.55 -apple-system,Segoe UI,"
    "Roboto,Arial,sans-serif}main{max-width:760px;margin:0 auto;padding:28px 16px 48px}"
    "a{color:#7fb2ff}nav a{margin-right:14px;font-size:14px}.brand{font-weight:800;"
    "letter-spacing:.08em;font-size:20px}h1{font-size:28px;margin:18px 0 6px}h2{font-size:18px;"
    "margin:26px 0 6px}.lead{color:#a9b3c1}.ed{color:#7d8796;font-size:14px}"
    ".btn{display:inline-block;margin-top:24px;padding:12px 18px;border-radius:12px;"
    "background:#2b6cff;color:#fff;text-decoration:none;font-weight:600}"
)


def as_html(key: str) -> str:
    title, lead, sections = documents()[key]
    nav = " ".join(
        f'<a href="/{PAGES[k]}">{escape(documents()[k][0])}</a>' for k in PAGES if k != key
    )
    body = "".join(f"<h2>{escape(h)}</h2><p>{escape(b)}</p>" for h, b in sections)
    edition = f'<p class="ed">Редакция: {EDITION}</p>' if key in ("terms", "privacy") else ""
    return (
        '<!doctype html><html lang="ru"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>{escape(title)} — {PROJECT}</title><style>{_CSS}</style></head><body><main>"
        f'<div class="brand">{PROJECT}</div><nav>{nav}</nav><h1>{escape(title)}</h1>'
        f'<p class="lead">{escape(lead)}</p>{edition}{body}'
        f'<a class="btn" href="https://t.me/{BOT_USERNAME}?start=support">Написать в поддержку</a>'
        "</main></body></html>"
    )


def index_html() -> str:
    links = "".join(
        f'<h2><a href="/{PAGES[k]}">{escape(documents()[k][0])}</a></h2>' for k in PAGES
    )
    return (
        '<!doctype html><html lang="ru"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>{PROJECT}</title><style>{_CSS}</style></head><body><main>"
        f'<div class="brand">{PROJECT}</div><h1>Хоккейная карточная игра в Telegram</h1>'
        f'<p class="lead">Играть: <a href="https://t.me/{BOT_USERNAME}">@{BOT_USERNAME}</a></p>'
        f"{links}</main></body></html>"
    )
