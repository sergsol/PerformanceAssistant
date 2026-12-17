import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { PLANS } from '../data/legal'
import {
  BillingConfig, BillingStatus, PlanId, fetchBillingConfig, openCheckout,
} from '../api/billing'

export default function BuyPlus() {
  const { user, loading, request } = useAuth()
  const [config, setConfig] = useState<BillingConfig | null>(null)
  const [status, setStatus] = useState<BillingStatus | null>(null)
  const [accepted, setAccepted] = useState(false)
  const [busy, setBusy] = useState<PlanId | 'portal' | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    if (!user) return
    fetchBillingConfig().then(setConfig).catch(e => setError(e.message))
    request<BillingStatus>('/api/billing/status').then(setStatus).catch(() => undefined)
  }, [user, request])

  async function buy(plan: PlanId) {
    if (!config || !status) return
    setError('')
    setBusy(plan)
    try {
      await openCheckout(plan, config, { email: user!.email, userId: status.user_id })
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not open the payment form.')
    } finally {
      setBusy(null)
    }
  }

  async function manage() {
    setError('')
    setBusy('portal')
    try {
      const { url } = await request<{ url: string }>('/api/billing/portal', { method: 'POST' })
      window.location.href = url
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not open the billing portal.')
      setBusy(null)
    }
  }

  if (loading) return null
  if (!user) {
    return (
      <p className="text-sm text-slate-700 mb-4" data-testid="buy-signin">
        <Link className="underline" to="/signin">Sign in</Link> to buy Plus. Signing in is free.
      </p>
    )
  }

  const paidUntil = status?.paid_until ? new Date(status.paid_until).toLocaleDateString() : null
  return (
    <div className="bg-white border border-slate-200 rounded p-4 mb-4" data-testid="buy-plus">
      {status?.plan === 'paid' && (
        <p className="text-sm mb-3" data-testid="plus-active">
          Plus is active{paidUntil ? ` until ${paidUntil}` : ''}.{' '}
          {status.can_manage && (
            <button className="underline" onClick={() => void manage()} disabled={busy === 'portal'}
              data-testid="manage-billing">Manage or cancel</button>
          )}
        </p>
      )}
      <label className="flex items-start gap-2 text-sm text-slate-700 mb-3">
        <input type="checkbox" checked={accepted} onChange={e => setAccepted(e.target.checked)}
          data-testid="accept-terms" className="mt-1" />
        <span>
          I accept the <Link className="underline" to="/terms">Terms</Link> and the{' '}
          <Link className="underline" to="/refund">Refund policy</Link>. Plus starts immediately, and I
          understand I lose the 14-day right of withdrawal once it has started.
        </span>
      </label>
      <div className="flex flex-wrap gap-2">
        {PLANS.map(p => (
          <button key={p.id} onClick={() => void buy(p.id as PlanId)}
            disabled={!accepted || !config || !status || busy !== null}
            data-testid={`buy-${p.id}`}
            className="px-3 py-1.5 text-sm rounded bg-slate-900 text-white disabled:opacity-40">
            Buy {p.name} · {p.price}
          </button>
        ))}
      </div>
      {error && <p className="text-sm text-red-700 mt-2" role="alert" data-testid="buy-error">{error}</p>}
    </div>
  )
}
