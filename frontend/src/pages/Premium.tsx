import { useEffect, useState } from 'react'
import TierCard from '../components/TierCard'
import { api, ApiError, type MeResponse, type PlanTier } from '../lib/api'
import { hapticError, hapticSuccess } from '../lib/telegram'

interface Props {
  me: MeResponse
  onUnlocked: () => void
}

const FALLBACK_PLANS: PlanTier[] = [
  {
    tier: 'FREE',
    name: 'Free',
    xp_cost: 0,
    duration_days: 0,
    benefits: ['Watch ads to earn XP', 'Basic rewards', 'Community access'],
    active: true,
  },
  {
    tier: 'PREMIUM',
    name: 'Premium',
    xp_cost: 1000,
    duration_days: 30,
    benefits: ['2× XP from ads', 'No daily ad limit', 'Premium badge', 'Priority support'],
    active: false,
  },
  {
    tier: 'VIP',
    name: 'VIP',
    xp_cost: 5000,
    duration_days: 30,
    benefits: ['3× XP from ads', 'Exclusive rewards', 'VIP badge', 'Early access to features'],
    active: false,
  },
]

export default function Premium({ me, onUnlocked }: Props) {
  const [plans, setPlans] = useState<PlanTier[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [unlocking, setUnlocking] = useState(false)
  const [notice, setNotice] = useState('')

  useEffect(() => {
    api
      .getPlans()
      .then((res) => setPlans(res.tiers))
      .catch((err: unknown) => {
        console.warn('[UNIXE] plans fetch failed, using fallback', err)
        setPlans(FALLBACK_PLANS)
        setError('Could not load live plans — showing default plans.')
      })
      .finally(() => setLoading(false))
  }, [])

  async function handleUnlock(tier: 'PREMIUM' | 'VIP'): Promise<void> {
    setUnlocking(true)
    setNotice('')
    try {
      await api.unlockPremium(tier)
      hapticSuccess()
      setNotice(`🎉 ${tier} unlocked! Enjoy your benefits.`)
      onUnlocked()
    } catch (err) {
      hapticError()
      setNotice(
        err instanceof ApiError
          ? `Could not unlock: ${err.message}`
          : 'Could not unlock. Please try again.',
      )
    } finally {
      setUnlocking(false)
    }
  }

  return (
    <div className="space-y-4 animate-fade-up">
      <div>
        <h1 className="text-2xl font-black text-white">Premium</h1>
        <p className="mt-1 text-sm text-slate-400">
          Unlock tiers with your XP — no payment needed.
        </p>
      </div>

      <div className="glass rounded-3xl px-5 py-4 shadow-glass">
        <p className="text-xs uppercase tracking-widest text-slate-400">
          Your balance
        </p>
        <p className="text-2xl font-black text-white">
          {me.balance.available_xp.toLocaleString()}{' '}
          <span className="text-base text-cyan-400">XP</span>
          <span className="ml-3 rounded-full bg-cyan-500/20 px-3 py-1 align-middle text-xs font-bold text-cyan-300">
            {me.premium.tier}
          </span>
        </p>
      </div>

      {notice && (
        <p
          className="rounded-2xl bg-white/5 px-4 py-3 text-sm text-slate-200"
          role="status"
        >
          {notice}
        </p>
      )}
      {error && <p className="text-sm text-amber-300">{error}</p>}
      {loading && <p className="text-sm text-slate-400">Loading plans…</p>}

      {plans.map((plan) => (
        <TierCard
          key={plan.tier}
          plan={plan}
          currentTier={me.premium.tier}
          availableXp={me.balance.available_xp}
          unlocking={unlocking}
          onUnlock={handleUnlock}
        />
      ))}
    </div>
  )
}
