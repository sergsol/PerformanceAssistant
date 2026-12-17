import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import Nav from '../components/Nav'
import { useAuth } from '../context/AuthContext'
import { refreshSession } from '../api/auth'
import { BillingStatus } from '../api/billing'

const POLL_MS = 2000
const MAX_TRIES = 30

// Paddle sends the buyer here after paying. Access arrives by webhook, so wait for it.
export default function BillingReturn() {
  const { user, loading, request, setSession } = useAuth()
  const [state, setState] = useState<'waiting' | 'paid' | 'late'>('waiting')
  const tries = useRef(0)

  useEffect(() => {
    if (loading || !user) return
    let stop = false
    const tick = async () => {
      if (stop) return
      try {
        const s = await request<BillingStatus>('/api/billing/status')
        if (s.plan === 'paid') {
          try { setSession(await refreshSession()) } catch { /* the next page load will refresh */ }
          setState('paid')
          return
        }
      } catch { /* try again */ }
      tries.current += 1
      if (tries.current >= MAX_TRIES) { setState('late'); return }
      setTimeout(() => void tick(), POLL_MS)
    }
    void tick()
    return () => { stop = true }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [loading, user?.email])

  return (
    <div className="min-h-screen bg-slate-50">
      <Nav />
      <main className="max-w-3xl mx-auto px-4 py-6" data-testid="billing-return">
        <h1 className="text-2xl font-medium mb-3">Thank you</h1>
        {!loading && !user ? (
          <p className="text-sm text-slate-700">
            <Link className="underline" to="/signin">Sign in</Link> to see your plan.
          </p>
        ) : state === 'waiting' ? (
          <p className="text-sm text-slate-700" data-testid="return-waiting">Confirming your payment…</p>
        ) : state === 'paid' ? (
          <p className="text-sm text-slate-700" data-testid="return-paid">
            Plus is active. <Link className="underline" to="/history">Open your history</Link> or{' '}
            <Link className="underline" to="/">run an assessment</Link>.
          </p>
        ) : (
          <p className="text-sm text-slate-700" data-testid="return-late">
            Your payment is taking longer than usual to confirm. Nothing is lost: reload this page in a
            minute, or write to hello@performcompass.com and we will sort it out.
          </p>
        )}
      </main>
    </div>
  )
}
