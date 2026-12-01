/**
 * Typed fetch client for the UNIXE backend.
 * Base URL from VITE_API_URL (default http://localhost:8000).
 * Auth token is stored in localStorage after POST /api/auth/verify.
 * Balance / XP always comes from the server — never from localStorage.
 */

export const API_URL =
  import.meta.env.VITE_API_URL?.replace(/\/$/, '') || 'http://localhost:8000'

const TOKEN_KEY = 'unixe_token'

export function getToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_KEY)
  } catch {
    return null
  }
}

export function setToken(token: string): void {
  try {
    localStorage.setItem(TOKEN_KEY, token)
  } catch {
    // Storage unavailable (private mode etc.) — calls will just be unauthenticated.
  }
}

export function clearToken(): void {
  try {
    localStorage.removeItem(TOKEN_KEY)
  } catch {
    // ignore
  }
}

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

async function request<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const token = getToken()
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string> | undefined),
  }
  if (token) headers['Authorization'] = `Bearer ${token}`

  let res: Response
  try {
    res = await fetch(`${API_URL}${path}`, { ...options, headers })
  } catch (err) {
    throw new ApiError(0, `Network error: could not reach ${API_URL}`)
  }

  let data: unknown = null
  const text = await res.text()
  if (text) {
    try {
      data = JSON.parse(text) as unknown
    } catch {
      data = text
    }
  }

  if (!res.ok) {
    const message =
      typeof data === 'object' && data !== null && 'detail' in data
        ? String((data as { detail: unknown }).detail)
        : typeof data === 'object' && data !== null && 'message' in data
          ? String((data as { message: unknown }).message)
          : `Request failed (${res.status})`
    throw new ApiError(res.status, message)
  }
  return data as T
}

// ---------------------------------------------------------------------------
// Types (match the backend contract exactly)
// ---------------------------------------------------------------------------

export interface TelegramUser {
  telegram_id: number
  first_name: string
  username?: string | null
  photo_url?: string | null
}

export interface Balance {
  total_xp: number
  available_xp: number
  lifetime_earned: number
  xp_spent: number
}

export type Tier = 'FREE' | 'PREMIUM' | 'VIP'

export interface PremiumInfo {
  tier: Tier
  expires_at: string | null
  badge: string | null
}

export interface MeResponse {
  user: TelegramUser
  balance: Balance
  premium: PremiumInfo
  referral_code: string
}

export interface Transaction {
  id: string | number
  type: string
  amount: number
  reason: string
  created_at: string
}

export interface AdSession {
  session_id: string
  ymid: string
}

export type AdStatusValue = 'pending' | 'valued' | 'non_valued' | 'credited'

export interface AdStatus {
  ymid: string
  status: AdStatusValue
  xp_credited: number
}

export interface AdHistoryItem {
  ymid: string
  placement: string | null
  status: AdStatusValue
  xp_credited: number
  created_at: string
}

export interface PlanTier {
  tier: Tier
  name: string
  xp_cost: number
  duration_days: number
  benefits: string[]
  active: boolean
}

export interface ReferralInfo {
  code: string
  link: string
  referred_count: number
  earned_xp: number
}

export interface WithdrawRequest {
  id: string | number
  method: string
  amount: number
  status: string
  payment_reference?: string | null
  created_at: string
}

export type WithdrawMethod = 'bKash' | 'Nagad' | 'Bank transfer'

// ---------------------------------------------------------------------------
// Endpoints
// ---------------------------------------------------------------------------

export const api = {
  health: () => request<{ status: string }>('/api/health'),

  verifyAuth: (initData: string) =>
    request<{ token: string; user: TelegramUser }>('/api/auth/verify', {
      method: 'POST',
      body: JSON.stringify({ initData }),
    }),

  getMe: () => request<MeResponse>('/api/me'),

  getBalanceHistory: (limit = 50) =>
    request<{ transactions: Transaction[] }>(
      `/api/balance/history?limit=${limit}`,
    ),

  createAdSession: (placement = 'earn') =>
    request<AdSession>('/api/ads/session', {
      method: 'POST',
      body: JSON.stringify({ placement }),
    }),

  getAdStatus: (ymid: string) =>
    request<AdStatus>(`/api/ads/status/${encodeURIComponent(ymid)}`),

  getAdHistory: (limit = 50) =>
    request<{ sessions: AdHistoryItem[] }>(`/api/ads/history?limit=${limit}`),

  getPlans: () => request<{ tiers: PlanTier[] }>('/api/premium/plans'),

  unlockPremium: (tier: 'PREMIUM' | 'VIP') =>
    request<{ premium: PremiumInfo }>('/api/premium/unlock', {
      method: 'POST',
      body: JSON.stringify({ tier }),
    }),

  getReferral: () => request<ReferralInfo>('/api/referral'),

  applyReferral: (code: string) =>
    request<{ ok: boolean }>('/api/referral/apply', {
      method: 'POST',
      body: JSON.stringify({ code }),
    }),

  createWithdraw: (payload: {
    method: WithdrawMethod
    amount: number
    details: {
      account_number: string
      account_name?: string
      bank_name?: string
      branch?: string
    }
  }) =>
    request<{ request_id: string | number; status: string }>('/api/withdraw', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getWithdrawHistory: () =>
    request<{ requests: WithdrawRequest[] }>('/api/withdraw/history'),
}
