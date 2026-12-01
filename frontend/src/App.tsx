import { useCallback, useEffect, useState } from 'react'
import TabBar, { type TabId } from './components/TabBar'
import Home from './pages/Home'
import Earn from './pages/Earn'
import Premium from './pages/Premium'
import Withdraw from './pages/Withdraw'
import Profile from './pages/Profile'
import {
  api,
  ApiError,
  clearToken,
  setToken,
  type MeResponse,
} from './lib/api'
import {
  applyThemeParams,
  getInitData,
  initTelegram,
  isTelegram,
} from './lib/telegram'

/** Clearly-labelled preview data — used ONLY outside Telegram. Never real. */
const DEMO_ME: MeResponse = {
  user: { telegram_id: 0, first_name: 'Demo User', username: 'demo' },
  balance: {
    total_xp: 1250,
    available_xp: 850,
    lifetime_earned: 1250,
    xp_spent: 400,
  },
  premium: { tier: 'FREE', expires_at: null, badge: null },
  referral_code: 'DEMO123',
}

export default function App() {
  const [tab, setTab] = useState<TabId>('home')
  const [me, setMe] = useState<MeResponse | null>(null)
  const [demo, setDemo] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const refreshMe = useCallback(async () => {
    try {
      const data = await api.getMe()
      setMe(data)
    } catch (err) {
      console.warn('[UNIXE] /api/me failed', err)
      if (err instanceof ApiError && err.status === 401) {
        clearToken()
        setError('Session expired — please reopen the app from Telegram.')
      }
    }
  }, [])

  useEffect(() => {
    initTelegram()
    applyThemeParams()

    const initData = getInitData()
    if (!initData || !isTelegram()) {
      // Plain browser: preview mode with data clearly labelled DEMO.
      setDemo(true)
      setMe(DEMO_ME)
      setLoading(false)
      return
    }

    api
      .verifyAuth(initData)
      .then((res) => {
        setToken(res.token)
        return api.getMe()
      })
      .then((data) => setMe(data))
      .catch((err: unknown) => {
        console.error('[UNIXE] auth failed', err)
        setError(
          err instanceof ApiError
            ? `Could not sign in: ${err.message}`
            : 'Could not sign in. Check that the backend is running.',
        )
      })
      .finally(() => setLoading(false))
  }, [])

  return (
    <div className="app-bg min-h-full">
      <div className="mx-auto flex min-h-full w-full max-w-lg flex-col px-4 pb-28 pt-5">
        <header className="mb-5 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <span className="flex h-9 w-9 items-center justify-center rounded-2xl bg-gradient-to-br from-cyan-400 to-blue-600 text-lg font-black text-white shadow-glow">
              U
            </span>
            <span className="text-xl font-black tracking-tight text-white">
              UNIXE
            </span>
          </div>
          {demo && (
            <span className="rounded-full bg-amber-500/20 px-3 py-1 text-[11px] font-bold uppercase tracking-wide text-amber-300">
              Preview · Demo
            </span>
          )}
        </header>

        {demo && (
          <div className="mb-4 rounded-2xl border border-amber-500/40 bg-amber-500/10 px-4 py-3 text-sm text-amber-200">
            <strong>Open this app inside Telegram to use it.</strong> You are
            seeing a preview — all balances and data shown here are DEMO
            sample data, not real.
          </div>
        )}

        {loading && (
          <div className="flex flex-1 items-center justify-center py-20">
            <div className="text-center">
              <span className="mx-auto block h-8 w-8 animate-spin rounded-full border-2 border-cyan-400 border-t-transparent" />
              <p className="mt-3 text-sm text-slate-400">Loading UNIXE…</p>
            </div>
          </div>
        )}

        {error && !loading && (
          <div className="rounded-3xl border border-rose-500/40 bg-rose-500/10 px-4 py-4 text-sm text-rose-200">
            {error}
            <button
              type="button"
              onClick={() => window.location.reload()}
              className="mt-3 block rounded-2xl bg-rose-500/20 px-4 py-2 font-bold text-rose-100"
            >
              Retry
            </button>
          </div>
        )}

        {!loading && !error && me && (
          <main className="flex-1">
            {tab === 'home' && (
              <Home me={me} demo={demo} onNavigate={setTab} />
            )}
            {tab === 'earn' && (
              <Earn availableXp={me.balance.available_xp} onCredited={refreshMe} />
            )}
            {tab === 'premium' && (
              <Premium me={me} onUnlocked={refreshMe} />
            )}
            {tab === 'withdraw' && (
              <Withdraw me={me} onRequested={refreshMe} />
            )}
            {tab === 'profile' && <Profile me={me} demo={demo} />}
          </main>
        )}

        <footer className="mt-8 text-center text-[11px] text-slate-500">
          UNIXE · Earn XP · Unlock Premium
        </footer>
      </div>

      <TabBar active={tab} onChange={setTab} />
    </div>
  )
}
