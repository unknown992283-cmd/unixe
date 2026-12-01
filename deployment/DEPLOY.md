# UNIXE — Deployment Guide (free tier)

## What you are deploying

| Piece | What it is |
|---|---|
| API | FastAPI backend (`backend/`), serves `/api/*` including the Monetag postback |
| Bot | aiogram Telegram bot (`bot/`), long polling by default |
| DB | PostgreSQL 16 (production) / SQLite (local dev & tests) |

## 0. Monetag — already configured zone

Your real Monetag zone ID is **`12395796`** (already the default in
`.env.example` and `backend/app/config.py`). Your frontend SDK tag is:

```html
<script src='//libtl.com/sdk.js' data-zone='12395796' data-sdk='show_12395796'></script>
```

A zone ID is **not a secret** — it is public in that SDK tag, so shipping it
as the default value is safe.

What you **still must do in the Monetag dashboard** (zone settings → postback):

1. Invent a long random secret, e.g. `openssl rand -hex 24`, and put it in
   your `.env` / host env as `MONETAG_POSTBACK_SECRET`. Never put it in the
   frontend or share it.
2. In the zone's postback URL field, paste exactly this (replace
   `<api-domain>` with your real API domain and `<MONETAG_POSTBACK_SECRET>`
   with the secret from step 1):

```
https://<api-domain>/api/monetag/postback?secret=<MONETAG_POSTBACK_SECRET>&ymid={ymid}&event_type={event_type}&reward_event_type={reward_event_type}&zone_id={zone_id}&sub_zone_id={sub_zone_id}&request_var={request_var}&telegram_id={telegram_id}&estimated_price={estimated_price}
```

3. Save. Monetag will now call your backend server-to-server on every ad
   impression/click.

**How rewards work (do not change this):** the frontend `show_12395796`
call is only the *trigger* — it never proves a reward. Only the server-side
postback credits XP, only for `reward_event_type=valued` impressions, one
reward per `ymid`, with retries deduplicated. See `backend/app/monetag.py`.

## 1. Environment variables

Copy `.env.example` to `.env` and fill in every empty value:

| Var | Notes |
|---|---|
| `BOT_TOKEN` | From @BotFather |
| `BOT_USERNAME` | Bot username without `@` (used for referral links) |
| `MINI_APP_URL` | Public URL of the frontend Mini App |
| `DATABASE_URL` | `sqlite:///./unixe.db` locally; Postgres URL in production |
| `JWT_SECRET` | Long random string (≥32 chars) |
| `ADMIN_IDS` | Your Telegram user id, comma-separated if several |
| `MONETAG_ZONE_ID` | **Already set: `12395796`** |
| `MONETAG_POSTBACK_SECRET` | Your secret from step 1 above |
| `API_HOST` / `API_PORT` | `0.0.0.0` / `8000` |
| `WEBHOOK_URL` | Optional — leave empty for polling |
| `REDIS_URL` | Optional — leave empty for the in-memory rate limiter |
| `CORS_ORIGINS` | Telegram WebApp origin + local dev origins |

## 2. Free-tier hosting options (honest notes)

### Render (free tier)
- **API:** Web Service, free tier, Python, start command
  `uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT`.
- **Bot:** Background Worker, free tier, start command `python -m bot.main`.
- **DB:** Render free Postgres (90-day expiry on the free instance — check
  current terms) or an external free Postgres (below).
- ⚠️ **Render free web services sleep after ~15 minutes of inactivity.**
  The first request after sleep takes ~30–60s to wake. The Monetag
  postback will still be retried by Monetag for ~38h on non-2xx, but a
  sleeping API means delayed XP credit. This is **not 24/7 uptime** — do
  not promise it. A paid instance ($7/mo) removes sleeping.

### Railway
- Trial credits, then pay-as-you-go. No sleeping, but the free trial runs
  out — set a spend alert. Deploy the repo with the Dockerfiles in
  `deployment/` (one service for API, one for bot, plus a Postgres plugin).

### Free Postgres options
- **Neon** — free tier, generous, sleeps after inactivity (a few seconds to
  wake on first query; fine for this workload).
- **Supabase** — free tier, 500 MB DB, pauses after 1 week of inactivity.
- **Render** — free Postgres as above.
- Pick one, paste its connection string as `DATABASE_URL`
  (`postgresql+psycopg2://user:pass@host:5432/db`).

### Polling vs webhook
- **Polling (default):** the bot process must be always running. On a
  sleeping free tier the bot goes quiet until the host wakes it.
- **Webhook:** set `WEBHOOK_URL=https://<api-domain>` and the bot serves
  Telegram updates over HTTP. Better on hosts that wake on request, but
  needs a public HTTPS endpoint and the bot must stay reachable.
- For a free-tier start, polling on Railway (or a paid Render worker) is
  the simplest reliable option.

## 3. BotFather steps

1. `/newbot` in @BotFather → copy the token into `BOT_TOKEN`.
2. `/setmenubutton` → set the Mini App URL (`MINI_APP_URL`) so users open
   the app from the bot.
3. `/setcommands` (optional) — the bot sets commands itself on startup.
4. Send your own Telegram user id to @userinfobot and put it in `ADMIN_IDS`.

## 4. Deploy with Docker (local / VPS)

```bash
cp .env.example .env   # fill in real values, incl. POSTGRES_PASSWORD
docker compose up -d --build
docker compose logs -f api bot
curl http://localhost:8000/api/health   # {"status": "ok"}
```

Migrations run automatically on API start (`alembic upgrade head`).
To run them manually:

```bash
docker compose exec api alembic -c backend/alembic.ini upgrade head
```

## 5. Health checks & smoke tests

- `GET /api/health` → `{"status": "ok"}`
- `GET /api/monetag/postback?secret=wrong` → `403`
- `GET /api/monetag/postback` (no secret) → `403`
- Run the test suite: `pytest -q` (33 tests, in-memory SQLite)
- Check the bot starts: `python -m bot.main` (needs `BOT_TOKEN`)

## 6. Withdrawal flow (manual approval)

1. User requests a withdrawal in the Mini App → XP is **reserved**
   (available XP drops immediately, status `PENDING`).
2. Admin approves in the bot (`/approve <id> [reference]`) or via
   `POST /api/admin/withdrawals/{id}/approve` → status `APPROVED`.
   The bot notifies the user.
3. Admin pays out manually (bKash/Nagad/bank), then marks it
   `/api/admin/withdrawals/{id}/mark-paid` → status `PAID`.
4. Reject (`/reject <id> <reason>`) → status `REJECTED` and the reserved
   XP is **refunded** automatically.

**Notifications:** the backend and bot are separate processes. Withdrawal
status messages are sent by the *bot* (admin commands / callbacks). If you
approve via the API directly, follow it with a bot notification — see
`bot/handlers/admin.py: notify_user`.

## 7. Announcements

Announcements are **not a separate table**: `POST /api/admin/announcements`
records an `admin_audit_logs` entry (`action=announcement`) and the bot's
`/announcement` command broadcasts it to all users (rate-limited sends,
~20 msg/s). API-created announcements must be broadcast via the bot.

## 8. Backup / export

```bash
# Postgres dump (run from the host that can reach the DB)
pg_dump "$DATABASE_URL" -Fc -f unixe-backup.dump
# Restore
pg_restore -d "$DATABASE_URL" unixe-backup.dump
```

Schedule a daily `pg_dump` (cron on your host, or your provider's backup
feature). Keep at least one off-site copy. The users/balances/withdrawals
tables are the critical ones.

## 9. Uptime honesty

- Free tiers sleep, pause, or expire. Do **not** claim 24/7 availability
  on them.
- Monetag retries failed postbacks for ~38 hours, which covers short
  outages — but a sleeping API still delays rewards, and a sleeping bot
  misses admin commands until it wakes.
- If uptime matters, the cheapest reliable step is a paid always-on
  instance for the API + bot (Render $7/mo each, or one small VPS running
  the docker-compose stack).

## 10. Rate limiting

In-memory sliding-window limiter (60 req/min per IP on `/api`, 10/min on
auth, 120/min on the Monetag postback so retries are never 429'd).
`REDIS_URL` is accepted for a future Redis-backed limiter; it is **not
required** — the in-memory fallback is the working default.
