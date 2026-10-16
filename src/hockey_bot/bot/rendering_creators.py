"""Covers of the creators section. Same monochrome system as bot/rendering.py; the only colour is
the creator green of the Creators collection (#4ade80 on #0f3d28), used for the creator mark and
for the posts a creator forwards to his channel.

Every cover reads the screen text (bot/creator_texts.py); a parse miss falls back to the list.
"""

from __future__ import annotations

import re

from PIL import Image, ImageDraw

from hockey_bot.bot.rendering import (
    BG,
    INK,
    LINE,
    PAD,
    SCREENS,
    SECONDARY,
    SURFACE,
    WIDTH,
    _find,
    _lines,
    canvas,
    clean,
    encode,
    eyebrow,
    font,
    hairline,
    label,
    number,
    render_list,
    wrap,
)

GREEN = "#4ade80"
FIELD = "#0f3d28"
DEEP = "#06190f"
MINT = "#b7e4c7"
_ROUND = re.compile(r"^(Финал|Полуфинал|1/\d+ финала|Раунд \d+)$")
_DONE = re.compile(r"^• (.+?) (\d+:\d+(?: ОТ| Б)?|тех\.) (.+)$")
_BYE = re.compile(r"^• (.+?) проход$")
_PENDING = re.compile(r"^• (.+?) — (.+?)( · идёт матч)?$")


def mark(draw: ImageDraw.ImageDraw, cx: float, cy: float, r: float, color: str = GREEN) -> None:
    """The creator mark: a ring (a puck from above) with a play triangle."""
    width = max(3, round(r * 0.16))
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=color, width=width)
    t = r * 0.52
    draw.polygon(
        [(cx - t * 0.62, cy - t), (cx + t * 1.02, cy), (cx - t * 0.62, cy + t)], fill=color
    )


def _tiles(draw, y: int, items: list[tuple[str, str, str]], columns: int = 2) -> int:
    """Rows of (title, big value, note); returns the y below them."""
    col_w = (WIDTH - 2 * PAD) // columns
    for i, (title, value, note) in enumerate(items):
        col, row = i % columns, i // columns
        x, top = PAD + col * col_w, y + row * 230
        if col == 0:
            hairline(draw, top)
        eyebrow(draw, (x, top + 36), title)
        if re.fullmatch(r"[\d:.–/ #-]+", value):  # numbers in the display face
            number(draw, (x, top + 80), value, 64)
        else:
            row = wrap(value, 46, col_w - 24, weight="bold")[0]
            label(draw, (x, top + 84), row, 46, weight="bold")
        if note:
            label(draw, (x, top + 170), wrap(note, 24, col_w - 24)[0], 24, SECONDARY)
    rows = (len(items) + columns - 1) // columns
    return y + rows * 230


def _title_block(image, title: str, subtitle: str, size: int = 64) -> int:
    draw = ImageDraw.Draw(image)
    mark(draw, WIDTH - PAD - 70, 132, 70)
    eyebrow(draw, (PAD, 64), subtitle)
    rows = wrap(clean(title), size, WIDTH - 2 * PAD - 190, weight="bold")[:2]
    for i, row in enumerate(rows):
        label(draw, (PAD, 104 + i * (size + 12)), row, size, weight="bold")
    return 104 + len(rows) * (size + 12) + 40


def render_hub(text: str) -> bytes:
    lines = _lines(text)
    now = _find(lines, r"^Сейчас: (\d+) \S+ · (\d+)")
    top = [
        m
        for m in (re.match(r"^(\d)\. (@\S+) — (\d+) очк\. · (\d+) фанатов$", ln) for ln in lines)
        if m
    ]
    image, draw = canvas(330 + 230 + 120 + len(top) * 104 + 60)
    y = _title_block(image, "Креаторы", "FACEOFF · официальные авторы")
    y = _tiles(
        draw,
        y,
        [
            ("Турниры", now.group(1) if now else "0", "призы платит игра"),
            ("Розыгрыши", now.group(2) if now else "0", "итоги приходят в бот"),
        ],
    )
    if top:
        hairline(draw, y)
        eyebrow(draw, (PAD, y + 40), "Креаторы месяца")
        y += 90
        for m in top:
            rank, handle, points, fans = m.groups()
            number(draw, (PAD, y + 44), rank, 34, GREEN if rank == "1" else SECONDARY, "lm")
            label(draw, (PAD + 70, y + 8), handle, 34, weight="medium")
            label(draw, (PAD + 70, y + 54), f"{fans} фанатов", 22, SECONDARY)
            number(draw, (WIDTH - PAD, y + 44), points, 40, anchor="rm")
            y += 104
    return encode(image)


def render_creator(text: str) -> bytes:
    lines = _lines(text)
    handle = lines[0]
    fans = _find(lines, r"^Фанатов: (\d+)")
    points = _find(lines, r"^Очки месяца: (\d+)(?: · место #(\d+))?")
    image, draw = canvas(620)
    y = _title_block(image, handle, "Официальный креатор FACEOFF", 72)
    _tiles(
        draw,
        y,
        [
            ("Фанаты", fans.group(1) if fans else "0", "поддерживают креатора"),
            (
                "Очки месяца",
                points.group(1) if points else "0",
                f"место #{points.group(2)}" if points and points.group(2) else "итоги 1-го числа",
            ),
        ],
    )
    return encode(image)


def render_panel(text: str) -> bytes:
    lines = _lines(text)
    handle = lines[0].replace("Панель креатора · ", "")
    fans = _find(lines, r"^Фанатов: (\d+)")
    points = _find(lines, r"^Очки месяца: (\d+)(?: · место #(\d+) из (\d+))?")
    joined = _find(lines, r"^Пришли по ссылке: (\d+) · играют: (\d+)")
    image, draw = canvas(850)
    y = _title_block(image, handle, "Панель креатора", 68)
    _tiles(
        draw,
        y,
        [
            ("Фанаты", fans.group(1) if fans else "0", "ваша команда"),
            (
                "Очки месяца",
                points.group(1) if points else "0",
                f"место #{points.group(2)} из {points.group(3)}"
                if points and points.group(2)
                else "пока без места",
            ),
            ("По ссылке", joined.group(1) if joined else "0", "новых игроков"),
            ("Играют", joined.group(2) if joined else "0", "из них 3+ матча"),
        ],
    )
    return encode(image)


def _prize_rows(draw, y: int, lines: list[str], limit: int = 4) -> int:
    rows = [
        m
        for m in (re.match(r"^• (\d[–\d]* место|Каждому участнику): (.+)$", ln) for ln in lines)
        if m
    ]
    for m in rows[:limit]:
        place, reward = m.groups()
        hairline(draw, y)
        label(
            draw,
            (PAD, y + 22),
            place,
            28,
            GREEN if place.startswith("1 ") else INK,
            weight="semibold",
        )
        label(draw, (PAD + 250, y + 24), wrap(reward, 26, WIDTH - 2 * PAD - 250)[0], 26, SECONDARY)
        y += 78
    return y


def render_tournament(text: str) -> bytes:
    lines = _lines(text)
    title = lines[0]
    host = _find(lines, r"^Организатор: (.+)$")
    start = _find(lines, r"^Старт: (\d\d\.\d\d) в (\d\d:\d\d)")
    places = _find(lines, r"^Места: (\d+) из (\d+)")
    status = _find(lines, r"^Статус: (.+)$")
    image, draw = canvas(330 + 230 + 70 + 4 * 78 + 60)
    y = _title_block(image, title, f"Турнир · {host.group(1) if host else 'FACEOFF'}")
    y = _tiles(
        draw,
        y,
        [
            ("Старт", start.group(2) if start else "—", f"{start.group(1)} · МСК" if start else ""),
            (
                "Места",
                f"{places.group(1)}/{places.group(2)}" if places else "—",
                status.group(1) if status else "",
            ),
        ],
    )
    eyebrow(draw, (PAD, y + 26), "Призы")
    _prize_rows(draw, y + 64, lines)
    return encode(image)


def render_bracket(text: str) -> bytes:
    lines = _lines(text)
    title = lines[0].replace("Сетка · ", "")
    rounds: list[tuple[str, list[tuple[str, str, str, bool]]]] = []
    for line in lines[1:]:
        if _ROUND.match(line):
            rounds.append((line, []))
            continue
        if not rounds:
            continue
        done, bye, pending = _DONE.match(line), _BYE.match(line), _PENDING.match(line)
        if done:
            rounds[-1][1].append((done.group(1), done.group(3), done.group(2), True))
        elif bye:
            rounds[-1][1].append((bye.group(1), "", "проход", True))
        elif pending:
            live = bool(pending.group(3))
            rounds[-1][1].append(
                (pending.group(1), pending.group(2), "идёт" if live else "", False)
            )
    if not rounds or not rounds[0][1]:
        return render_list(text)
    gap_x, box_h, gap_y, col_min = 40, 108, 22, 300
    width = max(WIDTH, 2 * PAD + len(rounds) * col_min + (len(rounds) - 1) * gap_x)
    col_w = (width - 2 * PAD - (len(rounds) - 1) * gap_x) // len(rounds)
    first = len(rounds[0][1])
    top = 250
    height = top + first * (box_h + gap_y) + 60
    image = Image.new("RGB", (width, height), BG)
    draw = ImageDraw.Draw(image)
    eyebrow(draw, (PAD, 64), "Сетка турнира")
    label(
        draw,
        (PAD, 104),
        wrap(clean(title), 60, width - 2 * PAD - 160, weight="bold")[0],
        60,
        weight="bold",
    )
    mark(draw, width - PAD - 52, 120, 52)
    centers: list[list[float]] = []
    for r, (name, games) in enumerate(rounds):
        x = PAD + r * (col_w + gap_x)
        eyebrow(draw, (x, top - 44), name)
        mids = []
        for i, (a, b, score, finished) in enumerate(games):
            if r == 0:
                mid = top + i * (box_h + gap_y) + box_h / 2
            else:
                feed = centers[r - 1]
                mid = (
                    (feed[2 * i] + feed[2 * i + 1]) / 2
                    if 2 * i + 1 < len(feed)
                    else top + box_h / 2
                )
            mids.append(mid)
            y0 = mid - box_h / 2
            final = r == len(rounds) - 1
            draw.rounded_rectangle(
                (x, y0, x + col_w, y0 + box_h),
                16,
                fill=SURFACE,
                outline=GREEN if final and finished else LINE,
                width=2,
            )
            face = font(26, weight="medium")
            for row, name_ in enumerate((a, b)):
                yy = y0 + 18 + row * 46
                winner = finished and row == 0 and bool(b)
                text_ = name_ or ("—" if row else "")
                while text_ and face.getlength(text_) > col_w - 110:
                    text_ = text_[:-2] + "…" if len(text_) > 2 else ""
                draw.text(
                    (x + 20, yy),
                    text_,
                    font=face,
                    fill=INK if winner or not finished else SECONDARY,
                )
                if winner:
                    draw.ellipse((x + col_w - 30, yy + 10, x + col_w - 18, yy + 22), fill=GREEN)
            if score:
                draw.text(
                    (x + col_w - 40, y0 + box_h / 2),
                    score,
                    font=font(22, weight="semibold"),
                    fill=GREEN if score == "идёт" else SECONDARY,
                    anchor="rm",
                )
            if r > 0:  # connectors from the two feeding games
                px = x - gap_x
                for k in (2 * i, 2 * i + 1):
                    if k < len(centers[r - 1]):
                        fy = centers[r - 1][k]
                        draw.line((px, fy, px + gap_x / 2, fy), fill=LINE, width=2)
                        draw.line((px + gap_x / 2, fy, px + gap_x / 2, mid), fill=LINE, width=2)
                draw.line((px + gap_x / 2, mid, x, mid), fill=LINE, width=2)
        centers.append(mids)
    return encode(image)


def render_giveaway(text: str) -> bytes:
    lines = _lines(text)
    host = lines[0].replace("Розыгрыш · ", "")
    prize = _find(lines, r"^Приз: (.+)$")
    winners = _find(lines, r"^Победителей: (\d+)")
    ends = _find(lines, r"^Итоги: (\d\d\.\d\d) в (\d\d:\d\d)")
    entries = _find(lines, r"^Участников: (\d+)")
    image, draw = canvas(330 + 460 + 60)
    y = _title_block(image, prize.group(1) if prize else "Розыгрыш", f"Розыгрыш · {host}")
    _tiles(
        draw,
        y,
        [
            ("Победителей", winners.group(1) if winners else "1", "приз сразу в бот"),
            ("Участников", entries.group(1) if entries else "0", "пока идёт розыгрыш"),
            ("Итоги", ends.group(2) if ends else "—", f"{ends.group(1)} · МСК" if ends else ""),
        ],
    )
    return encode(image)


def render_notice(text: str) -> bytes:
    """A personal message from the creators section: title, a few lines, the creator mark."""
    lines = [ln for ln in _lines(text) if ln]
    title, body = lines[0], lines[1:5]
    rows = [r for ln in body for r in wrap(ln, 32, WIDTH - 2 * PAD)][:8]
    image, draw = canvas(330 + len(rows) * 46 + 60)
    y = _title_block(image, title, "FACEOFF · креаторы", 56)
    for i, row in enumerate(rows):
        label(draw, (PAD, y + i * 46), row, 32, INK if i == 0 else SECONDARY)
    return encode(image)


# --- posts for the creator's channel: the green field of the Creators collection ---------------


def _fact_rows(value: str) -> list[str]:
    """A fact of a post takes up to two lines (a long prize must not be cut)."""
    return wrap(value, 34, WIDTH - 2 * PAD - 300, weight="medium")[:2]


def _post(
    title: str, eyebrow_text: str, facts: list[tuple[str, str]], footer: str, names: list[str] = ()
) -> bytes:
    title_rows = wrap(clean(title), 76, WIDTH - 2 * PAD, weight="bold")[:3]
    fact_h = sum(48 + 44 * len(_fact_rows(v)) for _, v in facts)
    body = 210 + len(title_rows) * 88 + 40 + fact_h + len(names) * 92
    image = Image.new("RGB", (WIDTH, max(720, body + 60 + 96)), FIELD)
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, WIDTH, 14), fill=GREEN)
    mark(draw, PAD + 46, 110, 46)
    eyebrow(draw, (PAD + 120, 100), eyebrow_text, color=MINT)
    y = 210
    for i, row in enumerate(title_rows):
        label(draw, (PAD, y + i * 88), row, 76, "#ffffff", weight="bold")
    y += len(title_rows) * 88 + 40
    for key, value in facts:
        draw.line((PAD, y, WIDTH - PAD, y), fill="#1f5c3f", width=2)
        label(draw, (PAD, y + 26), key, 26, MINT, weight="semibold")
        value_rows = _fact_rows(value)
        for i, row in enumerate(value_rows):
            label(draw, (PAD + 300, y + 22 + i * 44), row, 34, "#ffffff", weight="medium")
        y += 48 + 44 * len(value_rows)
    for i, name in enumerate(names):
        draw.line((PAD, y, WIDTH - PAD, y), fill="#1f5c3f", width=2)
        number(draw, (PAD, y + 46), str(i + 1), 34, GREEN, "lm")
        label(
            draw,
            (PAD + 70, y + 24),
            wrap(name, 36, WIDTH - 2 * PAD - 70, weight="medium")[0],
            36,
            "#ffffff",
            weight="medium",
        )
        y += 92
    draw.rectangle((0, image.height - 96, WIDTH, image.height), fill=DEEP)
    eyebrow(draw, (PAD, image.height - 58), footer, color=GREEN)
    return encode(image, themed=False)


def render_post_tournament(text: str) -> bytes:
    lines = _lines(text)
    title = lines[0].replace("Турнир ", "", 1)
    facts = []
    for key in ("Старт", "Места", "Формат", "Главный приз"):
        found = _find(lines, rf"^{key}: (.+)$")
        if found:
            facts.append((key, found.group(1).split(":")[0] if key == "Формат" else found.group(1)))
    host = _find(lines, r"^Организатор: (\S+)")
    return _post(title, "Турнир креатора", facts, f"{host.group(1) if host else ''} · FACEOFF")


def render_post_tournament_result(text: str) -> bytes:
    lines = _lines(text)
    title = lines[0].replace("Итоги · ", "")
    facts = [
        (m.group(1), m.group(2))
        for m in (re.match(r"^(\d[–\d]* место): (.+)$", ln) for ln in lines)
        if m
    ]
    players = _find(lines, r"^Участников: (\d+)")
    if players:
        facts.append(("Участников", players.group(1)))
    host = _find(lines, r"^Организатор: (\S+)")
    return _post(title, "Итоги турнира", facts, f"{host.group(1) if host else ''} · FACEOFF")


def render_post_giveaway(text: str) -> bytes:
    lines = _lines(text)
    host = lines[0].replace("Розыгрыш от ", "")
    facts = []
    for key in ("Приз", "Победителей", "Итоги"):
        found = _find(lines, rf"^{key}: (.+)$")
        if found:
            facts.append((key, found.group(1)))
    return _post("Розыгрыш", f"от {host}", facts, f"{host} · FACEOFF")


def render_post_giveaway_result(text: str) -> bytes:
    lines = _lines(text)
    host = lines[0].replace("Итоги розыгрыша · ", "")
    prize = _find(lines, r"^Приз: (.+)$")
    names = (
        [ln[2:] for ln in lines[lines.index("Победители") + 1 :] if ln.startswith("• ")]
        if "Победители" in lines
        else []
    )
    facts = [("Приз", prize.group(1))] if prize else []
    return _post("Итоги розыгрыша", f"от {host}", facts, f"{host} · FACEOFF", names[:10])


def render_post_invite(text: str) -> bytes:
    lines = _lines(text)
    host = lines[0].replace(" в FACEOFF", "")
    facts = [
        ("Игра", "Карточки НХЛ и КХЛ"),
        ("Матч", "1 минута, живая тактика"),
        ("Команда", f"фанаты {host}"),
    ]
    return _post(f"{host} играет в FACEOFF", "Официальный креатор", facts, "FACEOFF · Telegram")


def render_announce() -> bytes:
    """The launch post of the creators section (bot/announce.py), in the Creators green."""
    facts = [
        ("Турниры", "сетка на 8–32, вход бесплатный, призы от игры"),
        ("Розыгрыши", "монеты и карты — приз сразу в бот"),
        ("Фанатам", "матчи приносят очки вашему креатору"),
        ("Каналу", "станьте креатором: меню → «Креаторы»"),
    ]
    return _post("Креаторы FACEOFF", "Новое в боте", facts, "FACEOFF · @nhlplay_bot")


SCREENS.update(
    {
        "creators": render_hub,
        "creator": render_creator,
        "creator_panel": render_panel,
        "tournament": render_tournament,
        "bracket": render_bracket,
        "giveaway": render_giveaway,
        "cr_notice": render_notice,
        "post_tournament": render_post_tournament,
        "post_t_result": render_post_tournament_result,
        "post_giveaway": render_post_giveaway,
        "post_g_result": render_post_giveaway_result,
        "post_invite": render_post_invite,
    }
)
