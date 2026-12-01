# UNIXE — Telegram Mini App (Frontend)

Premium dark Telegram Mini App: users watch Monetag ads to earn XP, unlock
Premium / VIP tiers with XP, and request withdrawals (bKash / Nagad / Bank)
approved manually by admins.

## Tech

- Vite + React 18 + TypeScript + Tailwind CSS v3
- Telegram WebApp SDK (`telegram-web-app.js`)
- Monetag via the script tag supplied by the user (see below) — **no npm SDK**

## Setup

```bash
cd frontend
npm install
cp .env.example .env   # then edit values if needed
npm run dev            # http://localhost:5173
npm run build          # production build (runs tsc --noEmit first)
npm run preview        # serve the production build
```

## Environment variables

| Variable | Default | Notes |
| --- | --- | --- |
| `VITE_API_URL` | `http://localhost:8000` | Backend API base URL (no trailing slash). |
| `VITE_MONETAG_ZONE_ID` | `12395796` | Monetag zone ID. **Not a secret** — it is already in the public script tag in `index.html`. |

## Monetag — real tag already wired in ✅

The user's real Monetag SDK tag is already in `index.html`, alongside the
Telegram WebApp script:

```html
<script src='//libtl.com/sdk.js' data-zone='12395796' data-sdk='show_12395796'></script>
```

The ad adapter (`src/lib/monetag.ts`) calls **only** the global exposed by
that tag: `window.show_12395796({ ymid, requestVar: 'earn' })`. It guards the
call with `typeof window.show_12395796 === 'function'`; if the SDK is absent
(blocked / not loaded yet) it falls back to a clearly-labelled DEMO mode and
never crashes. The `monetag-tg-sdk` npm package is intentionally **not**
installed — one SDK per zone; loading both the script tag and the npm handler
would double-load the SDK.

### Ad / reward flow (exact)

1. Earn tab → **Watch Ad**: `POST /api/ads/session` → server-issued unique
   `ymid` (chars `[A-Za-z0-9._-]`).
2. Call `window.show_12395796({ ymid, requestVar: 'earn' })`.
3. A reward is recognised **only** when the resolved result has
   `reward_event_type === 'valued'`. Early close / `non_valued` / `undefined` /
   errors (empty feed, timeout, failed verification) earn **nothing**.
4. When valued, the UI shows "Verifying reward…" and polls
   `GET /api/ads/status/{ymid}` every 2s for up to ~30s until the status
   becomes `credited`. **XP comes only from the server postback — the
   frontend never credits XP itself and never writes a balance to
   localStorage.** Balance always comes from `GET /api/me`.

### ⚠️ Still required in the Monetag dashboard (owner action)

The tag alone does not pay out. In the Monetag publisher dashboard, configure
the **reward postback** for zone `12395796`:

- **Postback URL:** `<your-backend-public-URL>/api/monetag/postback`
  (the backend endpoint that receives Monetag's reward callback)
- **Postback secret / token:** set the same secret the backend expects, so
  the backend can verify the callback is genuinely from Monetag.
- Enable the reward postback on the zone, and make sure the zone is a
  rewarded format. Until the postback is configured and verified, ads may
  show but no XP will ever be credited (by design — the frontend cannot
  credit XP on its own).

## Demo mode

- If the Monetag SDK global is absent, ads run in clearly-labelled **DEMO**
  mode: a modal with a 5-second countdown and the banner
  "DEMO — Monetag not configured…". Demo mode **never** shows fake XP credited.
- If the app is opened in a plain browser (no Telegram `initData`), it renders
  in preview mode with a notice "Open this app inside Telegram to use it"
  and all data labelled DEMO — sample data is never presented as real.

## Backend API contract

Implemented in `src/lib/api.ts` (typed fetch client, `Authorization: Bearer`
token from `localStorage` after `POST /api/auth/verify`):

- `GET /api/me`, `GET /api/balance/history`, `POST /api/ads/session`,
  `GET /api/ads/status/{ymid}`, `GET /api/ads/history`,
  `GET /api/premium/plans`, `POST /api/premium/unlock`,
  `GET /api/referral`, `POST /api/referral/apply`,
  `POST /api/withdraw`, `GET /api/withdraw/history`, `GET /api/health`

Reward info is shown as static text: "Reward per valued ad: 10 XP
(configurable by admin)" — no extra endpoint was invented.

## Security notes

- No hardcoded secrets, tokens, or API keys anywhere in this frontend.
- The withdraw form **never** asks for a PIN / OTP / password and shows a
  warning to that effect.
- The zone ID `12395796` is a public publisher identifier, not a secret.

## Structure

```
index.html                  Telegram + Monetag script tags
src/main.tsx                Entry point
src/index.css               Tailwind + glassmorphism / theme styles
src/App.tsx                 Tabs, Telegram init, auth, preview (DEMO) mode
src/lib/api.ts              Typed backend client + contract types
src/lib/telegram.ts         WebApp helpers (ready/expand/theme/haptics)
src/lib/monetag.ts          Ad adapter: window.show_12395796 + DEMO fallback
src/components/             BalanceCard, TabBar, AdButton, TierCard
src/pages/                  Home, Earn, Premium, Withdraw, Profile
```

## Tabs

1. **Home** — welcome, XP balance, earning summary, premium badge, quick actions
2. **Earn** — Watch Ad button, reward info, daily progress, ad history
3. **Premium** — FREE / PREMIUM / VIP tier cards with XP costs, unlock button
4. **Withdraw** — available balance, method select, request form, history
5. **Profile** — Telegram profile, referral code + copy/share, account status,
   transaction history
