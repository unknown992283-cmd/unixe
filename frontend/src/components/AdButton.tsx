import { useEffect, useRef, useState } from 'react'
import { api, ApiError } from '../lib/api'
import { isMonetagReady, showRewardedAd } from '../lib/monetag'
import { hapticError, hapticSuccess } from '../lib/telegram'

export type AdPhase =
  | 'idle'
  | 'creating'
  | 'showing'
  | 'verifying'
  | 'demo'
  | 'success'
  | 'failed'

interface Props {
  /** Called after the server confirms XP was credited, so balances refresh. */
  onCredited: () => void
}

const POLL_INTERVAL_MS = 2000
const POLL_MAX_ATTEMPTS = 15 // ~30 seconds

export default function AdButton({ onCredited }: Props) {
  const [phase, setPhase] = useState<AdPhase>('idle')
  const [message, setMessage] = useState<string>('')
  const [demoCountdown, setDemoCountdown] = useState(5)
  const [demoMode, setDemoMode] = useState(!isMonetagReady())
  const pollTimer = useRef<number | null>(null)

  useEffect(() => {
    // Re-check once the Monetag script tag has had time to load.
    const t = window.setTimeout(() => setDemoMode(!isMonetagReady()), 2500)
    return () => window.clearTimeout(t)
  }, [])

  useEffect(() => {
    return () => {
      if (pollTimer.current) window.clearTimeout(pollTimer.current)
    }
  }, [])

  // DEMO countdown (5s modal, no fake XP ever).
  useEffect(() => {
    if (phase !== 'demo') return
    if (demoCountdown <= 0) {
      setPhase('idle')
      setMessage('DEMO ad finished — no XP was credited (demo mode).')
      setDemoCountdown(5)
      return
    }
    const t = window.setTimeout(
      () => setDemoCountdown((c) => c - 1),
      1000,
    )
    return () => window.clearTimeout(t)
  }, [phase, demoCountdown])

  async function pollForCredit(ymid: string): Promise<void> {
    for (let attempt = 0; attempt < POLL_MAX_ATTEMPTS; attempt++) {
      try {
        const status = await api.getAdStatus(ymid)
        if (status.status === 'credited') {
          setPhase('success')
          setMessage(
            `Reward verified! +${status.xp_credited} XP credited to your balance.`,
          )
          hapticSuccess()
          onCredited()
          return
        }
        if (status.status === 'non_valued') {
          setPhase('failed')
          setMessage('No reward — the ad was not valued.')
          return
        }
      } catch (err) {
        // Keep polling through transient errors; give up only at the deadline.
        console.warn('[UNIXE] ad status poll failed', err)
      }
      await new Promise((resolve) => setTimeout(resolve, POLL_INTERVAL_MS))
    }
    setPhase('failed')
    setMessage(
      'Verification timed out — the reward could not be confirmed. No XP was credited. Please try again later.',
    )
  }

  async function handleWatchAd(): Promise<void> {
    if (phase === 'creating' || phase === 'showing' || phase === 'verifying')
      return
    setMessage('')
    setPhase('creating')
    try {
      // 1) Server-issued session + unique ymid.
      const session = await api.createAdSession('earn')

      // 2) Show the ad via the Monetag script-tag global.
      setPhase('showing')
      const outcome = await showRewardedAd({
        ymid: session.ymid,
        requestVar: 'earn',
      })

      // SDK absent/blocked -> clearly-labelled DEMO fallback, no fake XP.
      if (outcome.isDemo) {
        setDemoMode(true)
        setPhase('demo')
        setDemoCountdown(5)
        return
      }

      // 3) Reward ONLY when valued; otherwise no credit, ever.
      if (!outcome.isValued) {
        setPhase('failed')
        setMessage(
          'No reward — ad was not valued / failed. Nothing was credited.',
        )
        hapticError()
        return
      }

      // 4) Valued: wait for the server postback to credit XP.
      setPhase('verifying')
      setMessage('Verifying reward…')
      await pollForCredit(session.ymid)
    } catch (err) {
      const msg =
        err instanceof ApiError
          ? err.message
          : 'Ad failed to load (empty feed / timeout / verification failed). No reward was credited.'
      setPhase('failed')
      setMessage(`No reward — ${msg}`)
      hapticError()
    }
  }

  const busy =
    phase === 'creating' || phase === 'showing' || phase === 'verifying'

  return (
    <div className="w-full">
      {demoMode && (
        <div className="mb-3 rounded-2xl border border-amber-500/40 bg-amber-500/10 px-4 py-3 text-sm text-amber-200">
          <strong>DEMO</strong> — Monetag SDK not loaded in this browser.
          Add the Monetag tag to earn real XP. Demo ads never credit XP.
        </div>
      )}

      <button
        type="button"
        onClick={handleWatchAd}
        disabled={busy}
        className="btn-primary w-full rounded-3xl px-6 py-4 text-lg font-extrabold text-white shadow-glow"
      >
        {phase === 'creating' && '⏳ Preparing ad…'}
        {phase === 'showing' && '▶️ Ad playing…'}
        {phase === 'verifying' && '🔍 Verifying reward…'}
        {phase === 'demo' && `🎬 DEMO ad… ${demoCountdown}s`}
        {(phase === 'idle' || phase === 'success' || phase === 'failed') &&
          '▶️ Watch Ad — Earn XP'}
      </button>

      {phase === 'verifying' && (
        <div className="mt-3 flex items-center justify-center gap-2 text-sm text-cyan-300">
          <span className="h-3 w-3 animate-spin rounded-full border-2 border-cyan-400 border-t-transparent" />
          Waiting for the server to confirm your reward…
        </div>
      )}

      {message && phase !== 'verifying' && (
        <p
          className={`mt-3 rounded-2xl px-4 py-3 text-center text-sm font-medium ${
            phase === 'success'
              ? 'bg-emerald-500/15 text-emerald-300'
              : phase === 'failed'
                ? 'bg-rose-500/15 text-rose-300'
                : 'bg-white/5 text-slate-300'
          }`}
          role="status"
        >
          {message}
        </p>
      )}

      {phase === 'demo' && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 p-6"
          role="dialog"
          aria-label="Demo ad"
        >
          <div className="glass-strong w-full max-w-sm rounded-3xl p-6 text-center shadow-glass">
            <span className="rounded-full bg-amber-500/20 px-3 py-1 text-xs font-bold uppercase tracking-wide text-amber-300">
              Demo ad
            </span>
            <p className="mt-4 text-2xl font-black text-white">
              {demoCountdown}s
            </p>
            <p className="mt-2 text-sm text-slate-300">
              This is a simulated ad because the Monetag SDK is not loaded.
            </p>
            <p className="mt-3 rounded-2xl bg-amber-500/10 px-3 py-2 text-xs text-amber-200">
              DEMO — Monetag not configured. Add the Monetag tag / zone ID to
              earn real XP. No XP will be credited from this demo.
            </p>
          </div>
        </div>
      )}
    </div>
  )
}
