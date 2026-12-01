import { useEffect, useState } from 'react'
import { api, type MeResponse, type ReferralInfo, type Transaction } from '../lib/api'
import { openTelegramLink } from '../lib/telegram'

interface Props {
  me: MeResponse
  demo: boolean
}

export default function Profile({ me, demo }: Props) {
  const [referral, setReferral] = useState<ReferralInfo | null>(null)
  const [transactions, setTransactions] = useState<Transaction[]>([])
  const [loading, setLoading] = useState(true)
  const [copied, setCopied] = useState('')
  const [applyCode, setApplyCode] = useState('')
  const [applyMsg, setApplyMsg] = useState('')

  useEffect(() => {
    Promise.allSettled([api.getReferral(), api.getBalanceHistory(50)]).then(
      ([refRes, txRes]) => {
        if (refRes.status === 'fulfilled') setReferral(refRes.value)
        if (txRes.status === 'fulfilled')
          setTransactions(txRes.value.transactions)
        setLoading(false)
      },
    )
  }, [])

  async function copyText(text: string, label: string): Promise<void> {
    try {
      await navigator.clipboard.writeText(text)
      setCopied(`${label} copied!`)
    } catch {
      setCopied('Copy failed — long-press to copy manually.')
    }
    window.setTimeout(() => setCopied(''), 2500)
  }

  async function handleApplyReferral(e: React.FormEvent): Promise<void> {
    e.preventDefault()
    setApplyMsg('')
    const code = applyCode.trim()
    if (!code) return
    try {
      await api.applyReferral(code)
      setApplyMsg('✅ Referral code applied!')
      setApplyCode('')
    } catch (err) {
      setApplyMsg(
        err instanceof Error ? `Could not apply: ${err.message}` : 'Could not apply code.',
      )
    }
  }

  const code = referral?.code ?? me.referral_code
  const link = referral?.link ?? ''

  return (
    <div className="space-y-4 animate-fade-up">
      <div>
        <h1 className="text-2xl font-black text-white">Profile</h1>
        <p className="mt-1 text-sm text-slate-400">Your account & referrals.</p>
      </div>

      <div className="glass flex items-center gap-4 rounded-3xl p-5 shadow-glass">
        {me.user.photo_url ? (
          <img
            src={me.user.photo_url}
            alt={me.user.first_name}
            className="h-16 w-16 rounded-full object-cover ring-2 ring-cyan-400/60"
          />
        ) : (
          <div className="flex h-16 w-16 items-center justify-center rounded-full bg-gradient-to-br from-cyan-500 to-blue-600 text-2xl font-black text-white">
            {(me.user.first_name || '?').charAt(0).toUpperCase()}
          </div>
        )}
        <div className="min-w-0">
          <p className="truncate text-lg font-extrabold text-white">
            {me.user.first_name}
          </p>
          <p className="truncate text-sm text-slate-400">
            {me.user.username ? `@${me.user.username}` : `ID: ${me.user.telegram_id}`}
          </p>
          <p className="mt-1">
            <span className="rounded-full bg-cyan-500/20 px-3 py-1 text-xs font-bold text-cyan-300">
              {me.premium.tier}
              {me.premium.badge ? ` · ${me.premium.badge}` : ''}
            </span>
            {demo && (
              <span className="ml-2 rounded-full bg-amber-500/20 px-3 py-1 text-xs font-bold text-amber-300">
                DEMO
              </span>
            )}
          </p>
        </div>
      </div>

      <div className="glass rounded-3xl p-5 shadow-glass">
        <h2 className="font-bold text-white">🎁 Refer & earn</h2>
        <p className="mt-1 text-sm text-slate-400">
          Share your code — earn XP when friends join.
        </p>
        <div className="mt-3 flex items-center gap-2">
          <code className="flex-1 truncate rounded-2xl bg-navy-800 px-4 py-3 font-mono text-sm font-bold text-cyan-300">
            {code || '—'}
          </code>
          <button
            type="button"
            onClick={() => void copyText(code, 'Code')}
            className="rounded-2xl bg-cyan-500/20 px-4 py-3 text-sm font-bold text-cyan-300"
          >
            Copy
          </button>
        </div>
        {link && (
          <div className="mt-2 flex items-center gap-2">
            <button
              type="button"
              onClick={() => openTelegramLink(link)}
              className="btn-primary flex-1 rounded-2xl px-4 py-3 text-sm font-bold text-white"
            >
              Share invite link
            </button>
            <button
              type="button"
              onClick={() => void copyText(link, 'Link')}
              className="rounded-2xl bg-white/10 px-4 py-3 text-sm font-bold text-white"
            >
              Copy link
            </button>
          </div>
        )}
        {copied && <p className="mt-2 text-sm text-emerald-300">{copied}</p>}
        <p className="mt-3 text-sm text-slate-400">
          Referred: <strong className="text-white">{referral?.referred_count ?? 0}</strong>
          {' · '}Earned from referrals:{' '}
          <strong className="text-white">
            {(referral?.earned_xp ?? 0).toLocaleString()} XP
          </strong>
        </p>

        <form onSubmit={handleApplyReferral} className="mt-4 flex gap-2">
          <input
            type="text"
            value={applyCode}
            onChange={(e) => setApplyCode(e.target.value)}
            placeholder="Have a referral code? Enter it"
            autoComplete="off"
            className="min-w-0 flex-1 rounded-2xl border border-white/10 bg-navy-800 px-4 py-3 text-sm text-white placeholder:text-slate-500"
          />
          <button
            type="submit"
            className="rounded-2xl bg-white/10 px-4 py-3 text-sm font-bold text-white"
          >
            Apply
          </button>
        </form>
        {applyMsg && <p className="mt-2 text-sm text-slate-300">{applyMsg}</p>}
      </div>

      <div className="glass grid grid-cols-3 gap-2 rounded-3xl p-4 text-center shadow-glass">
        <div>
          <p className="font-bold text-white">{me.balance.total_xp.toLocaleString()}</p>
          <p className="text-[11px] text-slate-400">Total XP</p>
        </div>
        <div>
          <p className="font-bold text-white">{me.balance.lifetime_earned.toLocaleString()}</p>
          <p className="text-[11px] text-slate-400">Lifetime earned</p>
        </div>
        <div>
          <p className="font-bold text-white">{me.balance.xp_spent.toLocaleString()}</p>
          <p className="text-[11px] text-slate-400">XP spent</p>
        </div>
      </div>

      <div>
        <h2 className="mb-2 text-lg font-bold text-white">Transaction history</h2>
        {loading && <p className="text-sm text-slate-400">Loading…</p>}
        {!loading && transactions.length === 0 && (
          <p className="rounded-3xl bg-white/5 px-4 py-4 text-sm text-slate-400">
            No transactions yet.
          </p>
        )}
        <ul className="space-y-2">
          {transactions.map((tx) => (
            <li
              key={String(tx.id)}
              className="glass flex items-center justify-between rounded-2xl px-4 py-3"
            >
              <div>
                <p className="text-sm font-semibold text-white">{tx.reason}</p>
                <p className="text-xs text-slate-400">
                  {tx.type} · {new Date(tx.created_at).toLocaleString()}
                </p>
              </div>
              <p
                className={`text-sm font-bold ${tx.amount >= 0 ? 'text-emerald-300' : 'text-rose-300'}`}
              >
                {tx.amount >= 0 ? '+' : ''}
                {tx.amount.toLocaleString()} XP
              </p>
            </li>
          ))}
        </ul>
      </div>
    </div>
  )
}
