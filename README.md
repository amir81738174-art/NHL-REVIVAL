# NHL REVIVAL — hockey card PvP bot for Telegram

A text-only Telegram bot: collect real NHL and KHL cards, build a line of six, and play live
two-minute PvP matches where both coaches secretly pick a tactic before each segment.

[Русская версия](README.ru.md)

## Status

MVP deployed on Railway (@nhlplay_bot). Works and is covered by tests:

- `/start`, profile, choosing a side (NHL or KHL), free starter line of 6 cards and 300 coins
- lineup and slot replacement via inline buttons, collection, card upgrades (+1…+5), quick sell
- random opponent queue and friend challenge by deep link
- PvP match of about 2 minutes: 4 segments × ~30 s; hidden simultaneous tactics
  (pressure / balance / defense); timeout keeps the previous tactic (balance in segment 1)
- simulation: card stats, positions, line strength and chemistry, fatigue, tactics,
  seeded randomness, penalties, power play / penalty kill, empty net, 3-on-3 OT, shootout
- one board message per player, edited in place
- coins, Elo rating, event points, launch event "First Line: NHL vs KHL" with personal tasks
  and a shared side score, free standard pack after the first 3 finished matches
- profile, leaderboard, last matches
- admin: give card / coins, set balance, user info, stop matchmaking, cancel a stuck match,
  broadcast, replay a match from its seed, error journal
- restart recovery (all timers in PostgreSQL), double-press protection, idempotent rewards

Not included on purpose: Mini App, payments (tables and flags are prepared).

## Requirements

- Python 3.12+
- PostgreSQL 14+ (16 recommended)

## Setup

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
Copy-Item .env.example .env   # fill BOT_TOKEN, DATABASE_URL, ADMIN_IDS
```

## Run

```powershell
alembic upgrade head                 # database schema
python -m hockey_bot.tools.sync      # card catalog + reference data (idempotent)
python -m hockey_bot                 # the bot (long polling)
```

Simulator without Telegram and without a database:

```powershell
python -m hockey_bot.sim match --seed 42 --tactics PB,BD,DP,PP
python -m hockey_bot.sim stats -n 10000
python -m hockey_bot.sim replay match_15.json   # file from the /replay admin command
```

## Hockey Card Studio

The standalone browser editor lives in [`card-studio/`](card-studio/). Open
`card-studio/dist/index.html` in Chrome or Edge; it works locally without a backend or API keys.
It includes 11 NHL/KHL card collections, player presets, PNG export and ZIP export.

## Quality checks

```powershell
ruff check .
ruff format --check .
$env:TEST_DATABASE_URL="postgresql://user:pass@localhost/hockey_test"   # disposable DB!
pytest                       # 62 tests incl. 10 000-match balance test and full bot scenario
python scripts/e2e_local.py  # real-time 2-minute match through the real handlers
```

Database tests are skipped when `TEST_DATABASE_URL` is not set. They wipe that database.

## Configuration

All settings are environment variables; see `.env.example`.

| Variable | Required | Meaning |
|---|---|---|
| `BOT_TOKEN` | yes | token from @BotFather |
| `DATABASE_URL` | yes | PostgreSQL URL (`postgresql://…` is converted to asyncpg automatically) |
| `ADMIN_IDS` | yes | comma-separated Telegram user ids allowed to use admin commands |
| `APP_ENV`, `LOG_LEVEL` | no | `production`, `INFO` |
| `MATCH_SEGMENT_SECONDS` | no | segment slot length, default 30 |
| `MATCH_DECISION_SECONDS` | no | time to choose a tactic, default 15 |
| `MATCH_PLAYBACK_TICK_SECONDS` | no | how often the board is edited during a segment, default 5 |
| `MATCHMAKING_TIMEOUT_SECONDS` | no | queue wait, default 90 |
| `DAILY_REWARDED_MATCHES`, `SAME_OPPONENT_DAILY_REWARDED` | no | anti-farming limits, 0 (no cap) / 3 |
| `FEATURE_*` | no | prepared features, all `false` at launch |

## Architecture

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). Layers: `sim/` (pure simulator),
`game/` (services and match runner), `db/` (models) + `migrations/`, `bot/` (Telegram).

## Deployment

Railway, one worker service + PostgreSQL. Step by step: [docs/DEPLOY_RAILWAY.md](docs/DEPLOY_RAILWAY.md).

## Known limitations

- Single bot process is assumed for the in-memory anti-spam throttle (the match logic itself
  is safe for several processes thanks to row locks).
- Card images require prepared local assets; see docs/ARCHITECTURE.md.
- Event dates are set on first deploy (14 days); change them in the `game_events` table.
- Ratings in the card data are demo values from the source spreadsheet.
