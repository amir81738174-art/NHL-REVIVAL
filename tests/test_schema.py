"""Migrations and ORM models describe the same schema."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

pytestmark = pytest.mark.db


def test_models_match_migrations(migrated_db):
    # `alembic check` fails when autogenerate would emit any operation, so a model that drifts
    # from the migrations (a missing or renamed index, column or constraint) is caught here.
    env = {**os.environ, "DATABASE_URL": migrated_db}
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "check"],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
