/**
 * Telegram WebApp helpers.
 * The Telegram script is loaded in index.html:
 *   <script src="https://telegram.org/js/telegram-web-app.js"></script>
 */

export interface TelegramWebAppUser {
  id: number
  first_name: string
  last_name?: string
  username?: string
  photo_url?: string
}

interface TelegramThemeParams {
  bg_color?: string
  text_color?: string
  hint_color?: string
  link_color?: string
  button_color?: string
  button_text_color?: string
  secondary_bg_color?: string
}

interface TelegramWebApp {
  ready: () => void
  expand: () => void
  close: () => void
  initData: string
  initDataUnsafe?: {
    user?: TelegramWebAppUser
    start_param?: string
  }
  themeParams?: TelegramThemeParams
  colorScheme?: 'light' | 'dark'
  HapticFeedback?: {
    impactOccurred: (style: 'light' | 'medium' | 'heavy') => void
    notificationOccurred: (type: 'error' | 'success' | 'warning') => void
    selectionChanged: () => void
  }
  openTelegramLink?: (url: string) => void
  showAlert?: (message: string) => void
}

declare global {
  interface Window {
    Telegram?: { WebApp?: TelegramWebApp }
  }
}

export function getWebApp(): TelegramWebApp | null {
  if (typeof window === 'undefined') return null
  return window.Telegram?.WebApp ?? null
}

/** True when running inside Telegram (initData present). */
export function isTelegram(): boolean {
  const wa = getWebApp()
  return Boolean(wa && wa.initData)
}

export function getInitData(): string {
  return getWebApp()?.initData ?? ''
}

export function getTelegramUser(): TelegramWebAppUser | null {
  return getWebApp()?.initDataUnsafe?.user ?? null
}

export function getStartParam(): string | null {
  return getWebApp()?.initDataUnsafe?.start_param ?? null
}

/** Call once on mount: ready() + expand() so the SDK can send telegram_id. */
export function initTelegram(): void {
  const wa = getWebApp()
  if (!wa) return
  try {
    wa.ready()
    wa.expand()
  } catch {
    // Telegram API unavailable — preview mode continues without it.
  }
}

/** Apply Telegram theme params to the document (dark premium UI is default). */
export function applyThemeParams(): void {
  const wa = getWebApp()
  const params = wa?.themeParams
  if (!params) return
  const root = document.documentElement
  if (params.bg_color) root.style.setProperty('--tg-bg', params.bg_color)
  if (params.text_color) root.style.setProperty('--tg-text', params.text_color)
  if (params.button_color)
    root.style.setProperty('--tg-button', params.button_color)
}

export function hapticSuccess(): void {
  try {
    getWebApp()?.HapticFeedback?.notificationOccurred('success')
  } catch {
    // ignore
  }
}

export function hapticError(): void {
  try {
    getWebApp()?.HapticFeedback?.notificationOccurred('error')
  } catch {
    // ignore
  }
}

export function openTelegramLink(url: string): void {
  const wa = getWebApp()
  if (wa?.openTelegramLink) wa.openTelegramLink(url)
  else window.open(url, '_blank', 'noopener')
}
