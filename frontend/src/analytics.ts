// Optional, cookieless visitor analytics (Umami-compatible script).
// Enabled only when BOTH VITE_ANALYTICS_SRC and VITE_ANALYTICS_ID are set on the static site.
// Never pass user-entered text, results, or any personal data to this module.

export const ANALYTICS_SRC: string = import.meta.env.VITE_ANALYTICS_SRC ?? ''
export const ANALYTICS_ID: string = import.meta.env.VITE_ANALYTICS_ID ?? ''
export const ANALYTICS_ENABLED = Boolean(ANALYTICS_SRC && ANALYTICS_ID)
// Display name of the provider for the Privacy page, e.g. "Umami Cloud".
export const ANALYTICS_PROVIDER: string = import.meta.env.VITE_ANALYTICS_PROVIDER ?? 'Umami'

export function initAnalytics(): void {
  if (!ANALYTICS_ENABLED || document.querySelector('script[data-analytics]')) return
  const s = document.createElement('script')
  s.defer = true
  s.src = ANALYTICS_SRC
  s.setAttribute('data-analytics', '')
  s.setAttribute('data-website-id', ANALYTICS_ID)
  s.setAttribute('data-do-not-track', 'true') // respect the browser's Do Not Track setting
  const domains = import.meta.env.VITE_ANALYTICS_DOMAINS // e.g. "topperformer.onrender.com"; skips localhost
  if (domains) s.setAttribute('data-domains', domains)
  document.head.appendChild(s)
}

type Umami = { track: (name: string, data?: Record<string, string | number>) => void }

// Count an event by name only. Optional data must be coarse and non-identifying (e.g. role key).
export function trackEvent(name: string, data?: Record<string, string | number>): void {
  try {
    const u = (window as unknown as { umami?: Umami }).umami
    u?.track(name, data)
  } catch {
    /* analytics must never break the app */
  }
}
