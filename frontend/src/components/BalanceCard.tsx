import type { Balance } from '../lib/api'

interface Props {
  balance: Balance
  demo?: boolean
}

export default function BalanceCard({ balance, demo = false }: Props) {
  return (
    <div className="glass rounded-3xl p-5 shadow-glass animate-fade-up">
      <div className="flex items-center justify-between">
        <p className="text-xs font-semibold uppercase tracking-widest text-slate-400">
          Available XP
        </p>
        {demo && (
          <span className="rounded-full bg-amber-500/20 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide text-amber-300">
            Demo data
          </span>
        )}
      </div>
      <p className="mt-1 text-4xl font-black tracking-tight text-white">
        {balance.available_xp.toLocaleString()}
        <span className="ml-2 text-base font-semibold text-cyan-400">XP</span>
      </p>
      <div className="mt-4 grid grid-cols-3 gap-2 text-center">
        <div className="rounded-2xl bg-white/5 px-2 py-3">
          <p className="text-sm font-bold text-white">
            {balance.total_xp.toLocaleString()}
          </p>
          <p className="mt-0.5 text-[10px] uppercase tracking-wide text-slate-400">
            Total XP
          </p>
        </div>
        <div className="rounded-2xl bg-white/5 px-2 py-3">
          <p className="text-sm font-bold text-white">
            {balance.lifetime_earned.toLocaleString()}
          </p>
          <p className="mt-0.5 text-[10px] uppercase tracking-wide text-slate-400">
            Lifetime earned
          </p>
        </div>
        <div className="rounded-2xl bg-white/5 px-2 py-3">
          <p className="text-sm font-bold text-white">
            {balance.xp_spent.toLocaleString()}
          </p>
          <p className="mt-0.5 text-[10px] uppercase tracking-wide text-slate-400">
            XP spent
          </p>
        </div>
      </div>
    </div>
  )
}
