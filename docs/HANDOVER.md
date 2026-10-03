# Handover

## Current state (2026-10-04)

MVP 0.1.0 is complete and runnable; not deployed yet. Ruff is clean, 48 tests pass on
PostgreSQL 16, including a 10 000-match balance test, a full bot scenario through aiogram with a
fake Telegram server, a restart in the middle of a match, and a real-time 2-minute match
(`scripts/e2e_local.py`, measured 121 s).

## Local setup and verification

See README. Tests need `TEST_DATABASE_URL` (a database the tests may wipe).

## Production

- Hosting: Railway (worker + PostgreSQL), steps in `docs/DEPLOY_RAILWAY.md`. Owner: Eric.
- Bot: a new bot created by Eric in @BotFather (token only in Railway variables).
- Monitoring: Railway logs (JSON), `/errors` command, `error_log` table.
- Recurring costs: Railway Hobby $5/month incl. $5 usage.

## Open work (week 2 and later)

1. Telegram Stars: `products`/`purchases` tables exist, `FEATURE_STARS_PAYMENTS=false`.
   Implement `send_invoice` with `currency="XTR"`, `pre_checkout_query`, `successful_payment`
   storing `telegram_payment_charge_id` in `purchases.provider_charge_id` (unique) and
   refunds via `refundStarPayment`.
2. Premium subscription: `subscriptions` table, `users.premium_until`, flag `FEATURE_PREMIUM`.
3. Prediction Pass: cards in catalog (`prediction_pass`), product row, flag `FEATURE_PREDICTION_PASS`.
4. TOTW: cards in catalog (`totw`), table `totw_weeks`, flag `FEATURE_TOTW`.
5. Card images: archives are 0.3–0.7 GB; host them in object storage and send by file_id.
6. Season rewards and an admin command to change event dates.

## Transfer inventory

Repository, `data/catalog.json` (derived from Hockey Card Studio exports, session S-0029 `assets/`),
documentation in `docs/`. Card image archives are stored outside Git.
