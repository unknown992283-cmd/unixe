import { useEffect, useState } from 'react'
import {
  api,
  ApiError,
  type MeResponse,
  type WithdrawMethod,
  type WithdrawRequest,
} from '../lib/api'
import { hapticError, hapticSuccess } from '../lib/telegram'

interface Props {
  me: MeResponse
  onRequested: () => void
}

const METHODS: WithdrawMethod[] = ['bKash', 'Nagad', 'Bank transfer']

export default function Withdraw({ me, onRequested }: Props) {
  const [method, setMethod] = useState<WithdrawMethod>('bKash')
  const [amount, setAmount] = useState('')
  const [accountNumber, setAccountNumber] = useState('')
  const [accountName, setAccountName] = useState('')
  const [bankName, setBankName] = useState('')
  const [branch, setBranch] = useState('')
  const [history, setHistory] = useState<WithdrawRequest[]>([])
  const [loadingHistory, setLoadingHistory] = useState(true)
  const [submitting, setSubmitting] = useState(false)
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')

  useEffect(() => {
    api
      .getWithdrawHistory()
      .then((res) => setHistory(res.requests))
      .catch(() => setHistory([]))
      .finally(() => setLoadingHistory(false))
  }, [])

  async function handleSubmit(e: React.FormEvent): Promise<void> {
    e.preventDefault()
    setNotice('')
    setError('')
    const amountNum = Number(amount)
    if (!Number.isFinite(amountNum) || amountNum <= 0) {
      setError('Enter a valid amount greater than 0.')
      return
    }
    if (amountNum > me.balance.available_xp) {
      setError('Amount exceeds your available XP balance.')
      return
    }
    if (!accountNumber.trim()) {
      setError('Account number is required.')
      return
    }
    if (method === 'Bank transfer' && !bankName.trim()) {
      setError('Bank name is required for bank transfers.')
      return
    }
    setSubmitting(true)
    try {
      const res = await api.createWithdraw({
        method,
        amount: amountNum,
        details: {
          account_number: accountNumber.trim(),
          account_name: accountName.trim() || undefined,
          bank_name: bankName.trim() || undefined,
          branch: branch.trim() || undefined,
        },
      })
      hapticSuccess()
      setNotice(
        `✅ Withdrawal request submitted (ID: ${res.request_id}). Status: ${res.status}. An admin will review it manually.`,
      )
      setAmount('')
      setAccountNumber('')
      setAccountName('')
      setBankName('')
      setBranch('')
      const updated = await api.getWithdrawHistory()
      setHistory(updated.requests)
      onRequested()
    } catch (err) {
      hapticError()
      setError(
        err instanceof ApiError
          ? err.message
          : 'Could not submit the withdrawal request.',
      )
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="space-y-4 animate-fade-up">
      <div>
        <h1 className="text-2xl font-black text-white">Withdraw</h1>
        <p className="mt-1 text-sm text-slate-400">
          Request a withdrawal — approved manually by an admin.
        </p>
      </div>

      <div className="glass rounded-3xl px-5 py-4 shadow-glass">
        <p className="text-xs uppercase tracking-widest text-slate-400">
          Available to withdraw
        </p>
        <p className="text-2xl font-black text-white">
          {me.balance.available_xp.toLocaleString()}{' '}
          <span className="text-base text-cyan-400">XP</span>
        </p>
        <p className="mt-1 text-xs text-slate-400">
          Minimum withdrawal threshold is set by the admin — requests below it
          may be rejected.
        </p>
      </div>

      <form
        onSubmit={handleSubmit}
        className="glass space-y-3 rounded-3xl p-5 shadow-glass"
      >
        <div className="rounded-2xl border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-200">
          ⚠️ <strong>Security:</strong> UNIXE will NEVER ask for your PIN,
          OTP, or password. Never share them with anyone — including anyone
          claiming to be an admin.
        </div>

        <label className="block">
          <span className="text-sm font-semibold text-slate-200">Method</span>
          <select
            value={method}
            onChange={(e) => setMethod(e.target.value as WithdrawMethod)}
            className="mt-1 w-full rounded-2xl border border-white/10 bg-navy-800 px-4 py-3 text-white"
          >
            {METHODS.map((m) => (
              <option key={m} value={m}>
                {m}
              </option>
            ))}
          </select>
        </label>

        <label className="block">
          <span className="text-sm font-semibold text-slate-200">
            Amount (XP)
          </span>
          <input
            type="number"
            min={1}
            inputMode="numeric"
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
            placeholder="e.g. 500"
            className="mt-1 w-full rounded-2xl border border-white/10 bg-navy-800 px-4 py-3 text-white placeholder:text-slate-500"
          />
        </label>

        <label className="block">
          <span className="text-sm font-semibold text-slate-200">
            Account number
          </span>
          <input
            type="text"
            value={accountNumber}
            onChange={(e) => setAccountNumber(e.target.value)}
            placeholder="bKash / Nagad number or bank account no."
            autoComplete="off"
            className="mt-1 w-full rounded-2xl border border-white/10 bg-navy-800 px-4 py-3 text-white placeholder:text-slate-500"
          />
        </label>

        <label className="block">
          <span className="text-sm font-semibold text-slate-200">
            Account name <span className="text-slate-500">(optional)</span>
          </span>
          <input
            type="text"
            value={accountName}
            onChange={(e) => setAccountName(e.target.value)}
            placeholder="Name on the account"
            autoComplete="off"
            className="mt-1 w-full rounded-2xl border border-white/10 bg-navy-800 px-4 py-3 text-white placeholder:text-slate-500"
          />
        </label>

        {method === 'Bank transfer' && (
          <>
            <label className="block">
              <span className="text-sm font-semibold text-slate-200">
                Bank name
              </span>
              <input
                type="text"
                value={bankName}
                onChange={(e) => setBankName(e.target.value)}
                placeholder="e.g. Dutch-Bangla Bank"
                autoComplete="off"
                className="mt-1 w-full rounded-2xl border border-white/10 bg-navy-800 px-4 py-3 text-white placeholder:text-slate-500"
              />
            </label>
            <label className="block">
              <span className="text-sm font-semibold text-slate-200">
                Branch <span className="text-slate-500">(optional)</span>
              </span>
              <input
                type="text"
                value={branch}
                onChange={(e) => setBranch(e.target.value)}
                placeholder="Branch name"
                autoComplete="off"
                className="mt-1 w-full rounded-2xl border border-white/10 bg-navy-800 px-4 py-3 text-white placeholder:text-slate-500"
              />
            </label>
          </>
        )}

        {error && <p className="text-sm text-rose-300">{error}</p>}
        {notice && <p className="text-sm text-emerald-300">{notice}</p>}

        <button
          type="submit"
          disabled={submitting}
          className="btn-primary w-full rounded-2xl px-4 py-3 font-bold text-white"
        >
          {submitting ? 'Submitting…' : 'Submit withdrawal request'}
        </button>
      </form>

      <div>
        <h2 className="mb-2 text-lg font-bold text-white">Request history</h2>
        {loadingHistory && <p className="text-sm text-slate-400">Loading…</p>}
        {!loadingHistory && history.length === 0 && (
          <p className="rounded-3xl bg-white/5 px-4 py-4 text-sm text-slate-400">
            No withdrawal requests yet.
          </p>
        )}
        <ul className="space-y-2">
          {history.map((req) => (
            <li
              key={String(req.id)}
              className="glass flex items-center justify-between rounded-2xl px-4 py-3"
            >
              <div>
                <p className="text-sm font-semibold text-white">
                  {req.method} · {req.amount.toLocaleString()} XP
                </p>
                <p className="text-xs text-slate-400">
                  {new Date(req.created_at).toLocaleString()}
                  {req.payment_reference
                    ? ` · Ref: ${req.payment_reference}`
                    : ''}
                </p>
              </div>
              <span className="rounded-full bg-white/10 px-3 py-1 text-xs font-bold text-slate-200">
                {req.status}
              </span>
            </li>
          ))}
        </ul>
      </div>
    </div>
  )
}
