# Rules for AI agents and developers

1. Before changing code, read both README files, `docs/ARCHITECTURE.md`, `CHANGELOG.md`, and the current Git diff.
2. Do not commit secrets, personal data, generated files, virtual environments, uploads, backups or card image archives.
3. Keep `main` runnable. Work in a task branch and do not mix unrelated changes.
4. Reuse the existing architecture. Do not add a framework, dependency, service, or architectural layer without explaining the need.
5. Put business logic in `game/` services or the `sim/` simulator, never in Telegram handlers (`bot/`).
6. `sim/` must stay pure: no Telegram, no database, no network. Any change of balance constants or
   simulation order must bump `ENGINE_VERSION` in `sim/engine.py` (old matches must stay replayable
   by the version they were played with — keep the old code path or document the break).
7. Every reward, purchase or balance change must be idempotent: use `change_coins`, `grant_once`,
   `grant_pack` with a unique `source_key`, inside a transaction. Never update `users.coins` directly.
8. Every callback must re-check on the server: owner of the object, current match stage, repeated press.
9. Schema changes only through a new Alembic migration in `migrations/versions/`.
10. Do not modify the original card exports (session S-0029 `assets/`). Regenerate `data/catalog.json`
    with `python -m hockey_bot.catalog.build` instead.
11. User-facing texts are Russian; code, identifiers and logs are English. Logs contain internal ids only.
11a. Emoji in bot messages (screens, posts, notifications) are premium only: `texts.icon(name, fallback)`
    / `realsources.tg_emoji` with a name from `data/ui_emoji.json`. No plain emoji in new texts; the
    plain one is only the fallback inside the tag. Inline button labels cannot hold custom emoji.
12. Add or update tests for changed behavior. Run `ruff check .`, `ruff format --check .`, and `pytest`
    (with `TEST_DATABASE_URL` pointing to a disposable database) before handoff.
13. Update `docs/ARCHITECTURE.md` for architectural changes and `CHANGELOG.md` for user-visible changes.
14. Do not create copies such as `final`, `backup`, `v2`, or separate patch-note files. Use Git history and this changelog.
15. Do not delete, rewrite history, force-push, migrate production data, or deploy without explicit owner approval.
16. At handoff, report changed files, checks run, remaining risks, and the single next step.
