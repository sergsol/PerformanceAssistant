import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import Nav from '../components/Nav'
import { verifyMagicLink } from '../api/auth'
import { useAuth } from '../context/AuthContext'
import { readDraft } from '../api/history'

// The token sits in the URL fragment, so it never reaches server logs or Referer headers.
// Signing in needs a button press: mail scanners that open the link must not use it up.
export default function AuthConfirm() {
  const { setSession } = useAuth()
  const navigate = useNavigate()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const token = new URLSearchParams(window.location.hash.replace(/^#/, '')).get('token')

  async function confirm() {
    if (!token) return
    setBusy(true)
    setError('')
    try {
      setSession(await verifyMagicLink(token))
      window.history.replaceState(null, '', '/auth/confirm')
      navigate(readDraft() ? '/history' : '/')
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Sign-in failed')
      setBusy(false)
    }
  }

  return (
    <>
      <Nav />
      <main className="max-w-md mx-auto px-4 py-10">
        <h1 className="text-xl font-semibold mb-4">Confirm sign-in</h1>
        {token ? (
          <button onClick={confirm} disabled={busy} data-testid="confirm-signin"
            className="bg-slate-900 text-white rounded px-4 py-2 text-sm disabled:opacity-50">
            Sign in
          </button>
        ) : (
          <p className="text-sm">This link is incomplete. <Link className="underline" to="/signin">Request a new one</Link>.</p>
        )}
        {error && (
          <p className="mt-4 text-sm text-red-700" role="alert">
            {error} <Link className="underline" to="/signin">Request a new link</Link>.
          </p>
        )}
      </main>
    </>
  )
}
