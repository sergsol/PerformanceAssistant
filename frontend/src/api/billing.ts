import { API_BASE } from './client'
import { ACCOUNTS_ENABLED } from './auth'

// The Buy buttons only exist when the static site is built with VITE_BILLING=true.
export const BILLING_ENABLED = ACCOUNTS_ENABLED && import.meta.env.VITE_BILLING === 'true'

export type PlanId = 'monthly' | 'yearly' | 'pass'

export interface BillingConfig {
  environment: string
  client_token: string
  prices: Record<PlanId, string>
}

export interface BillingStatus {
  user_id: string
  plan: string
  kind: string | null
  status: string | null
  paid_until: string | null
  can_manage: boolean
}

export async function fetchBillingConfig(): Promise<BillingConfig> {
  const res = await fetch(`${API_BASE}/api/billing/config`)
  if (!res.ok) throw new Error('Billing is not available right now.')
  return res.json()
}

interface PaddleJs {
  Environment: { set: (env: string) => void }
  Initialize: (opts: { token: string }) => void
  Checkout: { open: (opts: Record<string, unknown>) => void }
}
declare global {
  interface Window { Paddle?: PaddleJs }
}

const PADDLE_SRC = 'https://cdn.paddle.com/paddle/v2/paddle.js'
let loading: Promise<PaddleJs> | null = null

// Loaded only when someone presses Buy, so no other page talks to Paddle.
export function loadPaddle(): Promise<PaddleJs> {
  if (window.Paddle) return Promise.resolve(window.Paddle)
  loading ??= new Promise<PaddleJs>((resolve, reject) => {
    const tag = document.createElement('script')
    tag.src = PADDLE_SRC
    tag.onload = () => (window.Paddle ? resolve(window.Paddle) : reject(new Error('Paddle failed to load')))
    tag.onerror = () => { loading = null; reject(new Error('Could not load the payment form. Please try again.')) }
    document.head.appendChild(tag)
  })
  return loading
}

let initialised = false

export async function openCheckout(
  plan: PlanId,
  config: BillingConfig,
  buyer: { email: string; userId: string },
): Promise<void> {
  const priceId = config.prices[plan]
  if (!priceId || !config.client_token) throw new Error('This option is not available yet.')
  const paddle = await loadPaddle()
  if (!initialised) {
    if (config.environment === 'sandbox') paddle.Environment.set('sandbox')
    paddle.Initialize({ token: config.client_token })
    initialised = true
  }
  paddle.Checkout.open({
    items: [{ priceId, quantity: 1 }],
    customer: { email: buyer.email },
    customData: { user_id: buyer.userId },
    settings: {
      displayMode: 'overlay',
      successUrl: `${window.location.origin}/billing/return`,
      allowLogout: false,
    },
  })
}
