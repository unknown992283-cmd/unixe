import BalanceCard from '../components/BalanceCard'
import type { MeResponse } from '../lib/api'
import type { TabId } from '../components/TabBar'

interface Props {
  me: MeResponse
  demo: boolean
  onNavigate: (tab: TabId) => void
}

export default function Home({ me, demo, onNavigate }: Props) {
  const firstName = me.user.first_name || 'there'
  const tier = me.premium.tier

  return (
    <div className="space-y-4 animate-fade-up">
      <div>
        <h1 className="text-2xl font-black text-white">
          Hi, {firstName} <span aria-hidden>👋</span>
        </h1>
        <p className="mt-1 text-sm text-slate-400">
          Watch ads, earn XP, unlock Premium.
        </p>
      </div>

      <BalanceCard balance={me.balance} demo={demo} />

      <div className="glass flex items-center justify-between rounded-3xl px-5 py-4 shadow-glass">
        <div className="flex items-center gap-3">
          <span className="text-2xl" aria-hidden>
            {tier === 'VIP' ? '👑' : tier === 'PREMIUM' ? '💎' : '🆓'}
          </span>
          <div>
            <p className="text-sm font-bold text-white">{tier} plan</p>
            <p className="text-xs text-slate-400">
              {me.premium.expires_at
                ? `Expires ${new Date(me.premium.expires_at).toLocaleDateString()}`
                : me.premium.badge ?? 'Free forever'}
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={() => onNavigate('premium')}
          className="rounded-full bg-cyan-500/20 px-4 py-2 text-xs font-bold text-cyan-300"
        >
          {tier === 'FREE' ? 'Upgrade →' : 'View plans →'}
        </button>
      </div>

      <div className="grid grid-cols-2 gap-3">
        <button
          type="button"
          onClick={() => onNavigate('earn')}
          className="glass rounded-3xl p-4 text-left shadow-glass transition hover:bg-white/10"
        >
          <span className="text-2xl" aria-hidden>
            🎬
          </span>
          <p className="mt-2 font-bold text-white">Watch Ad</p>
          <p className="text-xs text-slate-400">Earn 10 XP per valued ad</p>
        </button>
        <button
          type="button"
          onClick={() => onNavigate('withdraw')}
          className="glass rounded-3xl p-4 text-left shadow-glass transition hover:bg-white/10"
        >
          <span className="text-2xl" aria-hidden>
            💸
          </span>
          <p className="mt-2 font-bold text-white">Withdraw</p>
          <p className="text-xs text-slate-400">bKash · Nagad · Bank</p>
        </button>
        <button
          type="button"
          onClick={() => onNavigate('premium')}
          className="glass rounded-3xl p-4 text-left shadow-glass transition hover:bg-white/10"
        >
          <span className="text-2xl" aria-hidden>
            👑
          </span>
          <p className="mt-2 font-bold text-white">Go Premium</p>
          <p className="text-xs text-slate-400">Unlock with your XP</p>
        </button>
        <button
          type="button"
          onClick={() => onNavigate('profile')}
          className="glass rounded-3xl p-4 text-left shadow-glass transition hover:bg-white/10"
        >
          <span className="text-2xl" aria-hidden>
            🎁
          </span>
          <p className="mt-2 font-bold text-white">Invite friends</p>
          <p className="text-xs text-slate-400">
            Code: {me.referral_code || '—'}
          </p>
        </button>
      </div>

      <div className="glass rounded-3xl p-4 text-sm text-slate-300 shadow-glass">
        <p className="font-bold text-white">💡 How it works</p>
        <ol className="mt-2 list-decimal space-y-1 pl-5 text-slate-400">
          <li>Watch a rewarded ad in the Earn tab.</li>
          <li>Only valued ads earn XP — verified by our server.</li>
          <li>Spend XP on Premium / VIP, or withdraw it.</li>
        </ol>
      </div>
    </div>
  )
}
