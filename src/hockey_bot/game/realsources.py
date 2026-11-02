"""Parsers for real NHL/KHL games. Pure functions: no network, no database.

NHL: the official public schedule API (api-web.nhle.com).
KHL: the schedule/results data embedded in the Flashscore league page. Flashscore may change
its markup or block requests at any time; an admin can then enter scores manually (/real_result).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import lru_cache
from typing import Any

from hockey_bot.paths import project_root

NHL_SCHEDULE_URL = "https://api-web.nhle.com/v1/schedule/{date}"
KHL_FLASHSCORE_URL = "https://www.flashscore.com/hockey/russia/khl/fixtures/"
HTTP_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; NHLRevivalBot/1.0)"}


@dataclass(frozen=True, slots=True)
class RealGame:
    league: str
    source: str
    external_id: str
    starts_at: datetime
    home_code: str
    away_code: str
    home_name: str
    away_name: str
    status: str  # scheduled | live | finished | cancelled
    home_score: int | None = None
    away_score: int | None = None
    winner: str | None = None  # home | away


@lru_cache(maxsize=1)
def clubs() -> dict[str, dict[str, dict[str, Any]]]:
    return json.loads((project_root() / "data/clubs.json").read_text(encoding="utf-8"))


def club_name(league: str, code: str, fallback: str) -> str:
    return clubs().get(league, {}).get(code, {}).get("ru") or fallback


def _winner(status: str, home: int | None, away: int | None, explicit: str | None = None):
    if status != "finished":
        return None
    if explicit in ("home", "away"):
        return explicit
    if home is None or away is None or home == away:
        return None
    return "home" if home > away else "away"


_NHL_STATES = {
    "FUT": "scheduled",
    "PRE": "scheduled",
    "LIVE": "live",
    "CRIT": "live",
    "FINAL": "finished",
    "OFF": "finished",
}


def parse_nhl_schedule(data: dict[str, Any]) -> list[RealGame]:
    games = []
    for day in data.get("gameWeek", []):
        for g in day.get("games", []):
            if g.get("gameType") not in (1, 2, 3):
                continue
            home, away = g["homeTeam"], g["awayTeam"]
            status = _NHL_STATES.get(g.get("gameState", ""), "scheduled")
            if g.get("gameScheduleState") in ("PPD", "CNCL"):
                status = "cancelled"
            hs, as_ = home.get("score"), away.get("score")
            games.append(
                RealGame(
                    league="NHL",
                    source="nhl",
                    external_id=str(g["id"]),
                    starts_at=datetime.fromisoformat(g["startTimeUTC"].replace("Z", "+00:00")),
                    home_code=home["abbrev"],
                    away_code=away["abbrev"],
                    home_name=club_name("NHL", home["abbrev"], home["abbrev"]),
                    away_name=club_name("NHL", away["abbrev"], away["abbrev"]),
                    status=status,
                    home_score=hs,
                    away_score=as_,
                    winner=_winner(status, hs, as_),
                )
            )
    return games


_FS_FEED = re.compile(r"initialFeeds\[[\"'](results|fixtures)[\"']\]\s*=\s*\{\s*data:\s*`([^`]*)`")
_FS_STATUS = {"1": "scheduled", "2": "live", "3": "finished"}


def parse_flashscore(html: str) -> list[RealGame]:
    games: dict[str, RealGame] = {}
    for _feed, data in _FS_FEED.findall(html):
        for chunk in data.split("~AA÷")[1:]:
            parts = chunk.split("¬")
            f = {"AA": parts[0]}
            f.update(p.split("÷", 1) for p in parts[1:] if "÷" in p)
            try:
                status = _FS_STATUS.get(f.get("AB", ""), "scheduled")
                if f.get("AC") in ("4", "5", "36"):  # postponed / cancelled / abandoned
                    status = "cancelled"
                hs = int(f["AG"]) if f.get("AG", "").isdigit() else None
                as_ = int(f["AH"]) if f.get("AH", "").isdigit() else None
                explicit = {"1": "home", "2": "away"}.get(f.get("AS", ""))
                home_code, away_code = f["WM"], f["WN"]
                games[f["AA"]] = RealGame(
                    league="KHL",
                    source="flashscore",
                    external_id=f["AA"],
                    starts_at=datetime.fromtimestamp(int(f["AD"]), UTC),
                    home_code=home_code,
                    away_code=away_code,
                    home_name=club_name("KHL", home_code, f.get("AE", home_code)),
                    away_name=club_name("KHL", away_code, f.get("AF", away_code)),
                    status=status,
                    home_score=hs,
                    away_score=as_,
                    winner=_winner(status, hs, as_, explicit),
                )
            except (KeyError, ValueError):
                continue  # one malformed row must not drop the whole feed
    return list(games.values())


@lru_cache(maxsize=1)
def _emoji_map() -> dict[str, str]:
    path = project_root() / "data/club_emoji.json"
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _ui_map() -> dict[str, str]:
    path = project_root() / "data/ui_emoji.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def register_ui_emoji(name: str, emoji_id: str) -> None:
    """Add an icon found at run time (bot/elite_emoji.py) next to the ones of data/ui_emoji.json."""
    _ui_map()[name] = emoji_id


def ui_emoji_id(name: str) -> str | None:
    """Interface icon (set created by scripts/build_ui_emoji.py, recoloured by Telegram)."""
    return _ui_map().get(name)


def tg_emoji(name: str, fallback: str) -> str:
    """HTML for a custom emoji in a text message; plain fallback when the set is missing."""
    emoji_id = ui_emoji_id(name)
    return f'<tg-emoji emoji-id="{emoji_id}">{fallback}</tg-emoji>' if emoji_id else fallback


def club_emoji_id(league: str, code: str) -> str | None:
    """Custom emoji id of a club logo (set created by scripts/build_club_emoji.py)."""
    return _emoji_map().get(f"{league}:{code}")
