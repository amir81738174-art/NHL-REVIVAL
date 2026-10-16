"""Admin covers: the day report (/stats). Same monochrome system as bot/rendering.py."""

from __future__ import annotations

from hockey_bot.bot.rendering import (
    PAD,
    SCREENS,
    SECONDARY,
    WIDTH,
    _find,
    _lines,
    canvas,
    encode,
    eyebrow,
    hairline,
    header,
    label,
    number,
    wrap,
)


def render_stats(text: str) -> bytes:
    lines = _lines(text)
    since = _find(lines, r"^с (.+)$")
    players = _find(lines, r"^Игроков: ([\d ]+) · новых: ([\d ]+)")
    active = _find(lines, r"^Заходили: ([\d ]+) · играли: ([\d ]+)")
    matches = _find(lines, r"^Матчей: ([\d ]+)")
    coins = _find(lines, r"^Монет выдано: ([\d ]+) · потрачено: ([\d ]+)")
    tiles = [
        (
            "Новые игроки",
            players.group(2) if players else "0",
            f"всего {players.group(1)}" if players else "",
        ),
        ("Заходили", active.group(1) if active else "0", "открыли бота"),
        ("Играли", active.group(2) if active else "0", "закончили матч"),
        ("Матчи", matches.group(1) if matches else "0", "завершено"),
        ("Монет выдано", coins.group(1) if coins else "0", "игрокам"),
        ("Монет потрачено", coins.group(2) if coins else "0", "в магазине и улучшениях"),
    ]
    rest = [ln for ln in lines if ln.startswith(("Креаторов:", "Турниры:", "Розыгрыши:"))]
    image, draw = canvas(260 + 3 * 230 + 40 + len(rest) * 48 + 60)
    y = header(image, lines[0], "Админ" + (f" · с {since.group(1)}" if since else ""))
    col_w = (WIDTH - 2 * PAD) // 2
    for i, (title, value, note) in enumerate(tiles):
        col, row = i % 2, i // 2
        x, top = PAD + col * col_w, y + row * 230
        if col == 0:
            hairline(draw, top)
        eyebrow(draw, (x, top + 36), title)
        number(draw, (x, top + 80), value.replace(" ", ""), 64)
        label(draw, (x, top + 170), note, 24, SECONDARY)
    y += 3 * 230
    hairline(draw, y)
    for i, line in enumerate(rest):
        label(draw, (PAD, y + 30 + i * 48), wrap(line, 28, WIDTH - 2 * PAD)[0], 28, SECONDARY)
    return encode(image, themed=False)


SCREENS["admin_stats"] = render_stats
