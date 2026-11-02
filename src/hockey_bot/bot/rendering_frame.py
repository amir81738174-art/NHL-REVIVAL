"""The FACEOFF frame of group chats: a photo in a white frame on black, the caption under it.

The layout follows the frame of the owner's template: a white window with a thin grey line inside,
«F A C E O F F» set vertically on a black notch cut into its left edge, the caption centred below.
The photo fills the window keeping its proportions (the overflow is cut at the edges evenly).
"""

from __future__ import annotations

from io import BytesIO

from PIL import Image, ImageDraw, ImageFont, ImageOps

from hockey_bot.bot.rendering import FONTS

W, H = 1228, 1281
FRAME = (82, 44, 1148, 1039)  # the white window
WINDOW = (88, 50, 1142, 1033)  # the photo inside it
LINE = (86, 48, 1143, 1034)  # the thin grey line around the photo
NOTCH = (58, 148, 90, 374)  # the black notch with the vertical word
CAPTION_TOP, CAPTION_BOTTOM = 1039, H - 14
TEXT_WIDTH = 1080
WHITE, GREY, BLACK = (255, 255, 255), (206, 206, 206), (0, 0, 0)
STICKER = 512


def _font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / name), size)


def _wrap(draw: ImageDraw.ImageDraw, text: str, font, width: int) -> list[str]:
    lines: list[str] = []
    for paragraph in text.splitlines():
        words, line = paragraph.split(), ""
        for word in words:
            probe = f"{line} {word}".strip()
            if draw.textlength(probe, font=font) <= width or not line:
                line = probe
            else:
                lines.append(line)
                line = word
        if line:
            lines.append(line)
    return lines


def _fit_long_word(draw, line: str, font, width: int) -> str:
    while line and draw.textlength(line, font=font) > width:
        line = line[:-2] + "…"
    return line


def _caption(image: Image.Image, text: str) -> None:
    """The headline (the first line of the text) big and bold, the rest smaller below it."""
    if not text:
        return
    draw = ImageDraw.Draw(image)
    head, _, rest = text.partition("\n")
    room = CAPTION_BOTTOM - CAPTION_TOP - 24
    for size in range(76, 31, -2):
        big = _font("InterDisplay-Bold.ttf", size)
        small = _font("Inter-Regular.ttf", max(26, round(size * 0.52)))
        top = _wrap(draw, head, big, TEXT_WIDTH)
        bottom = _wrap(draw, rest, small, TEXT_WIDTH) if rest else []
        gap = round(size * 0.22)
        height = len(top) * round(size * 1.12) + (gap + len(bottom) * round(small.size * 1.3))
        if len(top) <= 2 and len(bottom) <= 2 and height <= room:
            break
    top, bottom = top[:2], bottom[:2]
    y = CAPTION_TOP + 12 + (room - height) // 2
    for line in top:
        line = _fit_long_word(draw, line, big, TEXT_WIDTH)
        draw.text((W // 2, y), line, font=big, fill=WHITE, anchor="ma")
        y += round(size * 1.12)
    y += gap
    for line in bottom:
        line = _fit_long_word(draw, line, small, TEXT_WIDTH)
        draw.text((W // 2, y), line, font=small, fill=(214, 214, 214), anchor="ma")
        y += round(small.size * 1.3)


def _word(image: Image.Image) -> None:
    """«F A C E O F F» bottom-to-top on the black notch."""
    draw = ImageDraw.Draw(image)
    draw.rectangle(NOTCH, fill=BLACK)
    font = _font("Inter-Medium.ttf", 26)
    word = " ".join("FACEOFF")
    w = round(draw.textlength(word, font=font)) + 8
    strip = Image.new("RGBA", (w, 40), (0, 0, 0, 0))
    ImageDraw.Draw(strip).text((4, 20), word, font=font, fill=WHITE, anchor="lm")
    strip = strip.rotate(90, expand=True)
    x0, y0, x1, y1 = NOTCH
    image.paste(strip, ((x0 + x1 - strip.width) // 2 + 1, (y0 + y1 - strip.height) // 2), strip)


def render(photo: bytes, text: str) -> bytes:
    """The frame as a PNG: the photo fills the window in proportion, the text below."""
    image = Image.new("RGB", (W, H), BLACK)
    draw = ImageDraw.Draw(image)
    draw.rectangle(FRAME, fill=WHITE)
    with Image.open(BytesIO(photo)) as src:
        src = ImageOps.exif_transpose(src).convert("RGBA")
        flat = Image.new("RGBA", src.size, (255, 255, 255, 255))  # transparency on white
        flat.alpha_composite(src)
        src = flat.convert("RGB")
        size = (WINDOW[2] - WINDOW[0], WINDOW[3] - WINDOW[1])
        image.paste(ImageOps.fit(src, size, Image.LANCZOS, centering=(0.5, 0.42)), WINDOW[:2])
    draw.rectangle(LINE, outline=GREY, width=1)
    _word(image)
    _caption(image, text)
    out = BytesIO()
    image.save(out, "PNG", optimize=True)
    return out.getvalue()


def sticker(picture: bytes) -> bytes:
    """A frame as a static sticker: PNG, the longer side 512 px."""
    with Image.open(BytesIO(picture)) as src:
        image = src.convert("RGBA")
    image.thumbnail((STICKER, STICKER), Image.LANCZOS)
    if max(image.size) != STICKER:  # a small picture is scaled up to the sticker size
        k = STICKER / max(image.size)
        image = image.resize((round(image.width * k), round(image.height * k)), Image.LANCZOS)
    out = BytesIO()
    image.save(out, "PNG", optimize=True)
    return out.getvalue()
