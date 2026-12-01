/**
 * Monetag ad adapter — script-tag integration (user-provided tag).
 *
 * index.html loads the exact tag:
 *   <script src='//libtl.com/sdk.js' data-zone='12395796'
 *           data-sdk='show_12395796'></script>
 *
 * That tag exposes the global `window.show_12395796()`. This adapter calls
 * ONLY that global. The `monetag-tg-sdk` npm package is intentionally NOT
 * used — one SDK per zone; loading both would double-load the SDK.
 *
 * Reward contract (per official Monetag docs):
 * - The show call returns a Promise resolving with
 *   `{ reward_event_type: 'valued' | 'non_valued', ... }` for rewarded
 *   formats on zones with a reward postback, otherwise `undefined`.
 * - A reward is recognised ONLY when `result?.reward_event_type === 'valued'`.
 * - The promise also resolves on early close — never credit for that.
 * - XP comes ONLY from the server postback (backend polls
 *   GET /api/ads/status/{ymid}); the frontend never credits XP itself.
 *
 * If the SDK global is absent (script blocked / not loaded yet), the caller
 * gets `isDemo: true` and must show the clearly-labelled DEMO fallback —
 * never fake XP.
 */

export const MONETAG_ZONE_ID =
  import.meta.env.VITE_MONETAG_ZONE_ID || '12395796'

export type RewardEventType = 'valued' | 'non_valued'

export interface MonetagAdResult {
  reward_event_type?: RewardEventType
  event_type?: string
  estimated_price?: number
  sub_zone_id?: string
  zone_id?: string
  request_var?: string
  variable2?: string
  telegram_id?: string
}

export interface ShowAdOptions {
  /** Unique server-provided ymid for this ad show. [A-Za-z0-9._-] only. */
  ymid: string
  /** Placement tracking, e.g. 'earn'. */
  requestVar?: string
}

export interface ShowAdOutcome {
  /** Resolved Monetag result, or undefined when the ad closed unrewarded. */
  result: MonetagAdResult | undefined
  /** True when the SDK was unavailable and the caller should use DEMO mode. */
  isDemo: boolean
  /** True only when result?.reward_event_type === 'valued'. */
  isValued: boolean
}

type ShowFn = (
  options?: { ymid?: string; requestVar?: string },
) => Promise<MonetagAdResult | undefined>

declare global {
  interface Window {
    show_12395796?: ShowFn
  }
}

/** True when the Monetag script tag has loaded and exposed its global. */
export function isMonetagReady(): boolean {
  return typeof window !== 'undefined' && typeof window.show_12395796 === 'function'
}

/**
 * Show a rewarded ad via the script-tag global.
 * Never throws for a missing SDK — returns `{ isDemo: true }` instead so the
 * caller can render the DEMO fallback. Ad failures (empty feed, timeout,
 * verification failure) are surfaced as a rejected promise from the SDK and
 * re-thrown for the caller to handle as "no reward".
 */
export async function showRewardedAd(
  options: ShowAdOptions,
): Promise<ShowAdOutcome> {
  if (!isMonetagReady()) {
    console.warn(
      '[Monetag] window.show_12395796 is not available — SDK script not loaded or blocked. Falling back to DEMO mode.',
    )
    return { result: undefined, isDemo: true, isValued: false }
  }

  const result = await window.show_12395796!({
    ymid: options.ymid,
    requestVar: options.requestVar ?? 'earn',
  })

  return {
    result,
    isDemo: false,
    isValued: result?.reward_event_type === 'valued',
  }
}
