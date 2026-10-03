"""Error journal in the database (in addition to structured logs). Messages are redacted."""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hockey_bot.db.models import ErrorLog
from hockey_bot.logging_setup import redact

log = logging.getLogger(__name__)


async def record_error(
    session_factory: async_sessionmaker[AsyncSession],
    where: str,
    exc: BaseException,
    context: dict[str, Any] | None = None,
) -> None:
    try:
        async with session_factory() as session, session.begin():
            session.add(
                ErrorLog(
                    where=where[:64],
                    error_type=type(exc).__name__[:120],
                    message=redact(str(exc))[:2000],
                    context=context or {},
                )
            )
    except Exception:  # never let the error journal break the bot
        log.warning("could not write error_log", exc_info=True)
