import { useEffect, useState } from 'react'
import AdButton from '../components/AdButton'
import { api, type AdHistoryItem } from '../lib/api'

interface Props {
  availableXp: number
  onCredited: () => void
}

function statusLabel(status: AdHistoryItem['status']): string {
  switch (status) {
    case 'credited':
      return '✅ Credited'
    case 'valued':
      return '⏳ Valued — verifying'
    case 'non_valued':
      return '❌ Not valued'
    default:
      return '⏳ Pending'
  }
}

export default function Earn({ availableXp, onCredited }: Props) {
  const [history, setHistory] = useState<AdHistoryItem[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  async function loadHistory(): Promise<void> {
    try {
      const res = await api.getAdHistory(50)
      setHistory(res.sessions)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load ad history.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void loadHistory()
  }, [])

  const valuedToday = history.filter(
    (s) =>
      s.status === 'credited' &&
      new Date(s.created_at).toDateString() === new Date().toDateString(),
  ).length
  const earnedToday = history
    .filter(
      (s) =>
        s.status === 'credited' &&
        new Date(s.created_at).toDateString() === new Date().toDateString(),
    )
    .reduce((sum, s) => sum + s.xp_credited, 0)

  return (
    <div className="space-y-4 animate-fade-up">
      <div>
        <h1 className="text-2xl font-black text-white">Earn XP</h1>
        <p className="mt-1 text-sm text-slate-400">
          Watch rewarded ads and earn XP.
        </p>
      </div>

      <div className="glass rounded-3xl p-5 text-center shadow-glass">
        <p className="text-xs font-semibold uppercase tracking-widest text-slate-400">
          Reward per valued ad
        </p>
        <p className="mt-1 text-3xl font-black text-gradient">10 XP</p>
        <p className="mt-1 text-xs text-slate-400">
          Default config — configurable by admin. Only valued ads earn XP;
          early closes and failed ads earn nothing.
        </p>
      </div>

      <AdButton
        onCredited={() => {
          onCredited()
          void loadHistory()
        }}
      />

      <div className="grid grid-cols-2 gap-3">
        <div className="glass rounded-3xl p-4 text-center shadow-glass">
          <p className="text-xl font-black text-white">{valuedToday}</p>
          <p className="text-xs text-slate-400">Valued ads today</p>
        </div>
        <div className="glass rounded-3xl p-4 text-center shadow-glass">
          <p className="text-xl font-black text-white">
            {earnedToday.toLocaleString()} XP
          </p>
          <p className="text-xs text-slate-400">Earned today</p>
        </div>
      </div>

      <p className="text-sm text-slate-400">
        Available balance:{' '}
        <span className="font-bold text-white">
          {availableXp.toLocaleString()} XP
        </span>
      </p>

      <div>
        <h2 className="mb-2 text-lg font-bold text-white">Ad history</h2>
        {loading && <p className="text-sm text-slate-400">Loading…</p>}
        {error && <p className="text-sm text-rose-300">{error}</p>}
        {!loading && !error && history.length === 0 && (
          <p className="rounded-3xl bg-white/5 px-4 py-4 text-sm text-slate-400">
            No ads watched yet. Watch your first ad above!
          </p>
        )}
        <ul className="space-y-2">
          {history.map((item) => (
            <li
              key={item.ymid}
              className="glass flex items-center justify-between rounded-2xl px-4 py-3"
            >
              <div>
                <p className="text-sm font-semibold text-white">
                  {item.placement || 'earn'} · {statusLabel(item.status)}
                </p>
                <p className="text-xs text-slate-400">
                  {new Date(item.created_at).toLocaleString()}
                </p>
              </div>
              <p className="text-sm font-bold text-cyan-300">
                +{item.xp_credited} XP
              </p>
            </li>
          ))}
        </ul>
      </div>
    </div>
  )
}
