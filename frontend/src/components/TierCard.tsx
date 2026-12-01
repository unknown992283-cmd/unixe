import type { PlanTier, Tier } from '../lib/api'

interface Props {
  plan: PlanTier
  currentTier: Tier
  availableXp: number
  unlocking: boolean
  onUnlock: (tier: 'PREMIUM' | 'VIP') => void
}

const TIER_STYLE: Record<Tier, { badge: string; ring: string; icon: string }> = {
  FREE: {
    badge: 'bg-slate-500/20 text-slate-300',
    ring: 'border-white/10',
    icon: '🆓',
  },
  PREMIUM: {
    badge: 'bg-cyan-500/20 text-cyan-300',
    ring: 'border-cyan-400/40',
    icon: '💎',
  },
  VIP: {
    badge: 'bg-amber-500/20 text-amber-300',
    ring: 'border-amber-400/50',
    icon: '👑',
  },
}

export default function TierCard({
  plan,
  currentTier,
  availableXp,
  unlocking,
  onUnlock,
}: Props) {
  const isCurrent = plan.tier === currentTier
  const style = TIER_STYLE[plan.tier]
  const canAfford = availableXp >= plan.xp_cost
  const isFree = plan.tier === 'FREE'

  return (
    <div
      className={`glass rounded-3xl p-5 shadow-glass animate-fade-up ${style.ring} border`}
    >
      <div className="flex items-start justify-between">
        <div>
          <span className="text-2xl" aria-hidden>
            {style.icon}
          </span>
          <h3 className="mt-1 text-xl font-extrabold text-white">
            {plan.name}
          </h3>
          <p className="text-xs text-slate-400">
            {plan.duration_days === 0
              ? 'Forever'
              : `${plan.duration_days} days`}
          </p>
        </div>
        <span
          className={`rounded-full px-3 py-1 text-xs font-bold ${style.badge}`}
        >
          {isCurrent ? '✓ Active' : plan.tier}
        </span>
      </div>

      <p className="mt-3 text-2xl font-black text-white">
        {plan.xp_cost.toLocaleString()}
        <span className="ml-1 text-sm font-semibold text-cyan-400">XP</span>
      </p>

      <ul className="mt-3 space-y-1.5">
        {plan.benefits.map((benefit) => (
          <li key={benefit} className="flex items-start gap-2 text-sm text-slate-300">
            <span className="text-cyan-400" aria-hidden>
              ✓
            </span>
            {benefit}
          </li>
        ))}
      </ul>

      {!isFree && (
        <button
          type="button"
          disabled={isCurrent || unlocking || !canAfford}
          onClick={() => onUnlock(plan.tier as 'PREMIUM' | 'VIP')}
          className="btn-primary mt-4 w-full rounded-2xl px-4 py-3 text-sm font-bold text-white"
        >
          {isCurrent
            ? 'Current plan'
            : unlocking
              ? 'Unlocking…'
              : canAfford
                ? `Unlock ${plan.name}`
                : `Need ${(plan.xp_cost - availableXp).toLocaleString()} more XP`}
        </button>
      )}
      {isFree && isCurrent && (
        <p className="mt-4 rounded-2xl bg-white/5 px-4 py-3 text-center text-sm text-slate-300">
          You are on the Free plan.
        </p>
      )}
    </div>
  )
}
