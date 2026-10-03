"""`python -m hockey_bot.tools.predeploy` — run before every deploy (Railway pre-deploy).

1. Apply database migrations (alembic upgrade head).
2. Load the card catalog and reference data (idempotent).
"""

from __future__ import annotations

from alembic import command
from alembic.config import Config

from hockey_bot.paths import project_root
from hockey_bot.tools import sync


def upgrade_database() -> None:
    """Apply Alembic migrations (idempotent). Safe to run on every start."""
    config = Config(str(project_root() / "alembic.ini"))
    command.upgrade(config, "head")


def main() -> None:
    upgrade_database()
    sync.main()


if __name__ == "__main__":
    main()
