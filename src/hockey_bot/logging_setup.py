"""Structured JSON logs without secrets and personal data.

* Bot tokens and database passwords are masked in every message.
* Log only internal ids (user_id, match_id). Never log names, usernames or message text.
"""

from __future__ import annotations

import json
import logging
import re
import sys
from datetime import UTC, datetime

_TOKEN_RE = re.compile(r"\b\d{6,12}:[A-Za-z0-9_-]{30,}\b")
_URL_PASSWORD_RE = re.compile(r"(\w+://[^:/\s]+:)([^@\s]+)(@)")
_BOT_URL_RE = re.compile(r"(/bot)[^/\s]+(/)")
_EXTRA_FIELDS = (
    "user_id",
    "match_id",
    "kind",
    "update_type",
    "handler",
    "duration_ms",
    "count",
    "screen",
    "cached",
    "render_ms",
    "send_ms",
    "stack",
)


def redact(text: str) -> str:
    text = _TOKEN_RE.sub("[REDACTED_TOKEN]", text)
    text = _URL_PASSWORD_RE.sub(r"\1***\3", text)
    return _BOT_URL_RE.sub(r"\1***\2", text)


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "msg": redact(record.getMessage()),
        }
        for key in _EXTRA_FIELDS:
            if hasattr(record, key):
                payload[key] = getattr(record, key)
        if record.exc_info:
            payload["exc"] = redact(self.formatException(record.exc_info))
        return json.dumps(payload, ensure_ascii=False)


def setup_logging(level: str = "INFO") -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(level.upper())
    for logger in logging.Logger.manager.loggerDict.values():
        if isinstance(logger, logging.Logger) and logger.name.startswith("hockey_bot"):
            logger.disabled = False
    # aiogram logs full updates at DEBUG; keep third-party loggers quiet
    for name in ("aiogram.event", "sqlalchemy.engine", "asyncio"):
        logging.getLogger(name).setLevel(logging.WARNING)
