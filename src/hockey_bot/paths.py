"""Location of non-Python project files (data/, alembic.ini).

In a source checkout this is the repository root. In Docker the package is installed into
site-packages, so the root is given by APP_ROOT (set to /app in the Dockerfile).
"""

from __future__ import annotations

import os
from pathlib import Path


def project_root() -> Path:
    env = os.getenv("APP_ROOT")
    if env:
        return Path(env)
    return Path(__file__).resolve().parents[2]


def catalog_path() -> Path:
    return project_root() / "data" / "catalog.json"
