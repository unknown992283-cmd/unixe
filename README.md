# UNIXE — Telegram Monetag Rewards & Bot Premium Platform

**Tagline: EARN POINTS. UNLOCK PREMIUM.**

UNIXE is a complete Telegram rewards platform: users watch Monetag ads inside a
Telegram Mini App to earn XP, unlock Premium/VIP tiers with XP, and request
withdrawals (bKash / Nagad / Bank transfer) that an admin approves manually —
all administered from Telegram. No separate admin website.

> **Status: built and verified locally (tests + builds green). NOT tested live
> against Monetag yet** — the Monetag SDK tag is wired in with the owner's real
> zone, but no real ad has been served and no real postback received. The
> "What you must provide" section below lists the remaining owner steps.

## Architecture

```
Telegram user
   │  /start, commands, admin dashboard
   ▼
Telegram Bot (aiogram, bot/) ──► PostgreSQL (shared SQLAlchemy models)
   │                                   ▲
   │  Mini App button                  │
   ▼                                   │
Telegram Mini App (React+TS, frontend/)
   │  Monetag SDK tag (zone 12395796)
   │  REST + JWT
   ▼
FastAPI backend (backend/) ──► PostgreSQL
   ▲
   │  server-to-server GET postback
Monetag (rewarded interstitial / popup)
```

| Piece | Stack | Location |
|---|---|---|
| Mini App frontend | React 18 + TypeScript + Vite + Tailwind v3, Telegram WebApp SDK | `frontend/` |
| Backend API | Python 3.12, FastAPI, SQLAlchemy 2.x, Alembic, Pydantic v2 | `backend/` |
| Telegram bot | Python, aiogram 3.x (polling default, webhook optional) | `bot/` |
| Database | PostgreSQL 16 (prod) / SQLite (dev & tests) | migrations in `backend/alembic/` |
| Tests | pytest + FastAPI TestClient | `tests/` |
| Deployment | Docker, docker-compose | `deployment/`, `docker-compose.yml` |

## Monetag integration — real, verified against official docs

Source: [Monetag SDK docs](https://docs.monetag.com/docs/sdk-reference/)
and [postback docs](https://docs.monetag.com/docs/postbacks/).

**Already wired in (owner's real tag, in `frontend/index.html`):**

```html
<script src='//libtl.com/sdk.js' data-zone='12395796' data-sdk='show_12395796'></script>
```

- Zone ID **`12395796`** is the default in `.env.example` and
  `frontend/.env.example`. A zone ID is public (it ships in the SDK tag), not a
  secret.
- Frontend adapter (`frontend/src/lib/monetag.ts`) calls the global
  `window.show_12395796({ ymid, requestVar: 'earn' })`, guarded — if the SDK
  hasn't loaded it falls back to a clearly-labelled DEMO mode with no fake XP.
- A reward is recognised only when the SDK result has
  `reward_event_type === 'valued'`. The promise also resolves on early close —
  that is never rewarded.
- **XP is credited only by the server-side postback, never by the frontend.**
  The frontend polls `GET /api/ads/status/{ymid}` until the backend reports
  `credited`.

**Postback endpoint:** `GET /api/monetag/postback` — validates a secret query
parameter (constant-time compare, 403 on bad secret), enforces one reward per
`ymid` (idempotency key `ymid:event_type` — the impression and click of one ad
show share a ymid, and Monetag retries repeat it), credits XP only for
`valued` impressions, ignores `non_valued` events and clicks, and answers 2xx
for duplicates/unknown ymid (Monetag retries non-2xx for ~38h).

**Still to do in the Monetag dashboard (owner action):** in zone settings →
postback URL, paste (replacing `<api-domain>` and the secret):

```
https://<api-domain>/api/monetag/postback?secret=<MONETAG_POSTBACK_SECRET>&ymid={ymid}&event_type={event_type}&reward_event_type={reward_event_type}&zone_id={zone_id}&sub_zone_id={sub_zone_id}&request_var={request_var}&telegram_id={telegram_id}&estimated_price={estimated_price}
```

Until that is configured, ads may show but **no XP can ever be credited** — by
design.

## Project structure

```
unixe/
├── .env.example            # all env vars, placeholders only (zone ID is real)
├── docker-compose.yml      # api + bot + postgres
├── pytest.ini
├── README.md               # this file
├── frontend/               # React Mini App (see frontend/README.md)
│   ├── index.html          # Telegram SDK + Monetag SDK tag
│   └── src/
│       ├── lib/            # api.ts (typed client), telegram.ts, monetag.ts
│       ├── pages/          # Home, Earn, Premium, Withdraw, Profile
│       └── components/     # BalanceCard, AdButton, TierCard, TabBar
├── backend/
│   ├── app/
│   │   ├── main.py         # FastAPI app, CORS, rate limits
│   │   ├── config.py       # pydantic-settings (env-driven)
│   │   ├── database.py     # engine/session, init_db + settings seeding
│   │   ├── models.py       # all 11 tables
│   │   ├── security.py     # Telegram initData HMAC validation + JWT
│   │   ├── monetag.py      # postback processing (idempotency, valued-only)
│   │   ├── rate_limit.py   # in-memory sliding window (Redis optional)
│   │   └── routers/        # auth, ads, premium, referral, withdraw, admin,
│   │                       # monetag_route
│   ├── alembic/            # migrations (initial: all 11 tables)
│   └── requirements.txt
├── bot/
│   ├── main.py             # polling default, webhook if WEBHOOK_URL set
│   ├── db.py               # shares backend SQLAlchemy models
│   ├── keyboards.py
│   └── handlers/           # user.py, admin.py (inline dashboard + confirmations)
├── tests/                  # pytest: initData, postback, withdrawal, premium
├── deployment/
│   ├── Dockerfile.api
│   ├── Dockerfile.bot
│   └── DEPLOY.md           # free-tier deployment guide
└── migrations/README.md    # points to backend/alembic/
```

## Database — 11 tables

`users`, `balances`, `ad_sessions`, `monetag_postbacks`, `reward_transactions`,
`premium_subscriptions`, `referrals`, `withdrawal_requests`, `admin_audit_logs`,
`system_settings`, `banned_users`. Unique Telegram user IDs, unique Monetag
event keys, atomic balance updates inside transactions, indexes and foreign
keys. See `backend/app/models.py` and the initial Alembic migration.

## XP economy (configurable, `system_settings`)

| Setting | Default |
|---|---|
| `reward_xp_per_ad` (per valued ad) | 10 XP |
| `daily_earn_limit` (credited ads/day) | 20 |
| `min_withdrawal_xp` | 1000 XP |
| `premium_cost` | 5000 XP |
| `vip_cost` | 15000 XP |
| `premium_duration_days` / `vip_duration_days` | 30 |
| `referral_reward_xp` | 50 XP |

The API exposes total / available / lifetime XP, XP spent, and full history.
No fixed relationship between Monetag revenue and XP value is assumed.

## API (26 endpoints, `/api`)

Auth: `POST /api/auth/verify` (`{initData}` → JWT, 24h). All other calls use
`Authorization: Bearer <token>`. Interactive docs at `/docs` when running.

- **User:** `GET /api/me`, `GET /api/balance/history`
- **Ads:** `POST /api/ads/session`, `GET /api/ads/status/{ymid}`,
  `GET /api/ads/history`
- **Premium:** `GET /api/premium/plans`, `POST /api/premium/unlock`
- **Referral:** `GET /api/referral`, `POST /api/referral/apply`
- **Withdraw:** `POST /api/withdraw`, `GET /api/withdraw/history`
- **Monetag:** `GET /api/monetag/postback` (secret query param, no Bearer)
- **Admin** (Bearer + `ADMIN_IDS` allowlist): `GET /api/admin/overview`,
  `GET /api/admin/users`, `GET /api/admin/users/{telegram_id}`,
  `POST /api/admin/users/{id}/ban|unban`,
  `GET /api/admin/withdrawals`, `POST .../approve|mark-paid|reject`,
  `GET/PUT /api/admin/settings`, `POST /api/admin/announcements`,
  `GET /api/admin/audit-logs`

## Telegram bot commands

**User:** `/start` (register + open Mini App) `/balance` `/earn` `/premium`
`/referral` `/withdraw` `/history` `/help`

**Admin** (verified against server-side `ADMIN_IDS`, never usernames):
`/admin` (inline-keyboard dashboard: overview, users, XP issued, Monetag
stats, premium stats, pending/completed withdrawals, reward config, premium
config, announcements, audit logs) `/stats` `/users` `/user <id>` `/pending`
`/approve <id> [reference]` `/reject <id> <reason>` `/ban <id>` `/unban <id>`
`/setreward <xp>` `/setpremium <tier> <xp>` `/announcement`

Sensitive admin actions require inline confirmation and are audit-logged.

## Withdrawal workflow

`PENDING` → admin `APPROVED` (+ payment reference) → `PAID`, or `REJECTED`
(+ reason, reserved XP refunded). Balance is reserved at request time. The
form never asks for PINs, OTPs, or passwords.

## Security

- Telegram `initData` HMAC-SHA256 signature validation + 24h `auth_date`
  expiry (`backend/app/security.py`).
- Admin allowlist by Telegram user ID, checked server-side on every admin
  route and bot command/callback.
- Rate limiting (60/min `/api`, 10/min auth, 120/min postback; in-memory
  fallback, `REDIS_URL` optional).
- ORM-only DB access (no raw SQL with user input), Pydantic validation
  everywhere, audit logging, duplicate-reward prevention, banned-user checks.
- Frontend-supplied XP/balance values are never trusted.

## Setup

### Backend + bot

```bash
cd unixe
cp .env.example .env        # fill in BOT_TOKEN, JWT_SECRET, ADMIN_IDS, ...
python3 -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements.txt
pip install -r bot/requirements.txt
# apply migrations (needs DATABASE_URL; SQLite works for local dev)
alembic -c backend/alembic.ini upgrade head
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
python -m bot.main           # polling (default)
```

### Frontend

```bash
cd frontend
cp .env.example .env        # VITE_API_URL, VITE_MONETAG_ZONE_ID=12395796
npm install
npm run dev                 # local preview
npm run build               # production build -> dist/
```

### Docker

```bash
docker compose up --build   # api + bot + postgres
```

## Testing (verified green)

```bash
python -m pytest -q
# 33 passed (initData valid/tampered/expired; postback valued-once,
# retry-no-double-credit, non_valued/click no credit, bad secret 403,
# unknown ymid 200, daily limit; withdrawal balance/min/reserve/
# approve/reject-refund/double-approve/PIN-field rejection;
# premium deduct/insufficient/double-unlock/expiry)
```

Also verified: `alembic upgrade head` on a temp SQLite DB creates all 11
tables; live uvicorn smoke check (`/api/health` 200, postback 403 without a
valid secret); `npm run build` (`tsc --noEmit && vite build`) exits 0.

## Deployment

See [`deployment/DEPLOY.md`](deployment/DEPLOY.md) — free-tier guide (Render /
Railway + free Postgres e.g. Neon / Supabase, webhook vs polling, health
check, backups, and honest free-tier limits: Render free sleeps, Railway
trial credits run out, no 24/7 claim on free hosting).

## What you must provide (owner actions)

1. **Telegram bot** — create via [@BotFather](https://t.me/BotFather), put the
   token in `BOT_TOKEN`, set the Mini App URL (Menu Button → Web App) to your
   hosted frontend URL, and set `MINI_APP_URL` + `BOT_USERNAME`.
2. **Monetag** — zone `12395796` and the SDK tag are already wired in. In the
   Monetag dashboard zone settings: enable the reward postback and paste the
   postback URL from the Monetag section above, with a secret you generate
   (`openssl rand -hex 24`) stored as `MONETAG_POSTBACK_SECRET`.
3. **Admins** — your Telegram user ID(s) in `ADMIN_IDS` (comma-separated).
4. **Secrets** — generate `JWT_SECRET`; never commit a real `.env`.
5. **Hosting** — deploy per `deployment/DEPLOY.md` (API needs public HTTPS so
   Monetag can reach the postback URL and Telegram can load the Mini App).

## Known limitations (honest)

- Monetag has **not** been tested live: no real ad served, no real postback
  received. The postback logic is implemented exactly per the official docs
  and covered by tests with simulated postbacks.
- Rate limiting is in-memory per process (fine for a single instance; use
  Redis for multi-instance).
- Announcements are recorded as audit-log entries and broadcast by the bot;
  API-driven approvals should be followed by a bot notification (see
  `deployment/DEPLOY.md`).
- The Mini App shows a clearly-labelled DEMO preview (no real XP) when opened
  outside Telegram or when the Monetag SDK is blocked.
