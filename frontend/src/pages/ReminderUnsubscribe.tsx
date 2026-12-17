import { useState } from 'react'
import { Link } from 'react-router-dom'
import Nav from '../components/Nav'
import { unsubscribe } from '../api/reminders'

// The token sits in the URL fragment (not sent to servers or Referer). Turning reminders off needs
// a button press so a mail scanner that opens the link cannot do it.
export default function ReminderUnsubscribe() {
  const token = new URLSearchParams(window.location.hash.replace(/^#/, '')).get('t')
  const [done, setDone] = useState(false)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function confirm() {
    if (!token) return
    setBusy(true)
    setError('')
    try { await unsubscribe(token); setDone(true) }
    catch (e) { setError(e instanceof Error ? e.message : 'Something went wrong'); setBusy(false) }
  }

  return (
    <>
      <Nav />
      <main className="max-w-md mx-auto px-4 py-10 space-y-4">
        <h1 className="text-xl font-semibold">Email reminders</h1>
        {done ? (
          <p data-testid="unsubscribed" className="text-sm">
            Reminders are off. You can turn them on again on the <Link className="underline" to="/growth">growth page</Link>.
          </p>
        ) : token ? (
          <button onClick={() => void confirm()} disabled={busy} data-testid="unsubscribe-confirm"
            className="bg-slate-900 text-white rounded px-4 py-2 text-sm disabled:opacity-50">
            Turn off reminders
          </button>
        ) : (
          <p className="text-sm">This link is incomplete. Turn reminders off on the <Link className="underline" to="/growth">growth page</Link>.</p>
        )}
        {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
      </main>
    </>
  )
}
