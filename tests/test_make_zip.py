"""/make_zip: every FACEOFF MAKE work in one ZIP with a contact sheet, split when too big."""

from __future__ import annotations

import io
import zipfile
from types import SimpleNamespace

from PIL import Image

from hockey_bot.bot import make_zip


def picture(color, size=(400, 300), fmt="JPEG") -> bytes:
    out = io.BytesIO()
    Image.new("RGB", size, color).save(out, fmt)
    return out.getvalue()


class FakeBot:
    def __init__(self, files):
        self.files = files  # file_id -> (path, bytes) or None (a failed download)

    async def get_file(self, file_id):
        if self.files[file_id] is None:
            raise RuntimeError("file is too big")
        return SimpleNamespace(file_path=self.files[file_id][0])

    async def download_file(self, path):
        data = next(d for p, d in self.files.values() if p == path)
        return io.BytesIO(data)


async def test_all_works_in_one_zip():
    bot = FakeBot(
        {
            "a": ("photos/file_1.jpg", picture((200, 30, 30))),
            "b": ("documents/file_2.png", picture((30, 200, 30), fmt="PNG")),
            "c": None,
        }
    )
    works = [(7, "Аня Иванова", "a"), (12, "Bob/../x", "b"), (13, "Вова", "c")]
    parts, packed, failed = await make_zip.build(bot, works)
    assert (len(parts), packed, failed) == (1, 2, 1)
    names = zipfile.ZipFile(io.BytesIO(parts[0])).namelist()
    assert names == ["_all.jpg", "0007_Аня_Иванова.jpg", "0012_Bob_x.png"]
    sheet = Image.open(io.BytesIO(zipfile.ZipFile(io.BytesIO(parts[0])).read("_all.jpg")))
    assert sheet.width == make_zip.COLUMNS * make_zip.TILE


def test_a_big_set_is_split(monkeypatch):
    monkeypatch.setattr(make_zip, "PART_LIMIT", 1000)
    files = [(f"{i}.jpg", b"x" * 600) for i in range(5)]
    parts = make_zip.pack(files, None)
    assert len(parts) == 5
    assert sum(len(zipfile.ZipFile(io.BytesIO(p)).namelist()) for p in parts) == 5
