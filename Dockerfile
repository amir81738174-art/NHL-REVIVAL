ARG PYTHON_IMAGE=python:3.12-slim
FROM ${PYTHON_IMAGE} AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    APP_ROOT=/app

WORKDIR /app

# Dependencies first for better layer caching
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install .

COPY alembic.ini ./
COPY migrations ./migrations
COPY data ./data

RUN useradd --create-home --uid 10001 bot && chown -R bot /app
USER bot

# Railway runs `python -m hockey_bot.tools.predeploy` (migrations + catalog) before start.
CMD ["python", "-m", "hockey_bot"]
