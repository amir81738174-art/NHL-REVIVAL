# Changelog

All notable user-visible changes are recorded here.

## Unreleased

## 0.1.0 — 2026-10-04 (MVP)

### Added

- Telegram bot (aiogram 3.31) with Russian interface: `/start`, side choice NHL/KHL, free starter
  line of 6 cards, lineup editing, collection, card upgrades and quick sell, packs.
- PvP matches of about 2 minutes: 4 segments, hidden simultaneous tactics, timeout fallback,
  one live board message per player; random queue and friend challenge links.
- Deterministic match simulator with penalties, power play, empty net, 3-on-3 overtime and
  shootout; CLI for single matches, statistics and replays.
- Coins, Elo rating, leaderboard, match history, launch event "First Line: NHL vs KHL" with
  personal tasks and side score, free standard pack after 3 finished matches.
- Admin commands: user info, give card/coins, set balance, stop/start matchmaking, cancel match,
  replay, broadcast, error journal.
- PostgreSQL schema with Alembic migration 0001, idempotent rewards and purchases, restart recovery.
- Card catalog: 192 NHL + 132 KHL Default cards and 30 First Line / TOTW / Prediction Pass cards.
- Dockerfile and Railway configuration; structured JSON logs without secrets.

### Security

- Secrets only in environment variables; tokens and DB passwords are masked in logs.
