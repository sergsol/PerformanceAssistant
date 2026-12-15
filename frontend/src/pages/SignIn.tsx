import { useCallback, useState, FormEvent } from 'react'
import { Navigate, useNavigate } from 'react-router-dom'
import Nav from '../components/Nav'
import GoogleButton from '../components/GoogleButton'
import { ACCOUNTS_ENABLED, requestMagicLink, signInWithGoogle } from '../api/auth'
import { useAuth } from '../context/AuthContext'
import { readDraft } from '../api/history'

export default function SignIn() {
  const { user, setSession } = useAuth()
  const navigate = useNavigate()
  const [email, setEmail] = useState('')
  const [state, setState] = useState<'idle' | 'sending' | 'sent'>('idle')
  const [error, setError] = useState('')

  const onGoogle = useCallback(async (idToken: string) => {
    setError('')
    try {
      setSession(await signInWithGoogle(idToken))
      navigate(readDraft() ? '/history' : '/')
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Sign-in failed')
    }
  }, [navigate, setSession])

  if (!ACCOUNTS_ENABLED || user) return <Navigate to="/" replace />

  async function submit(e: FormEvent) {
    e.preventDefault()
    setError('')
    setState('sending')
    try {
      await requestMagicLink(email)
      setState('sent')
    } catch (err) {
      setState('idle')
      setError(err instanceof Error ? err.message : 'Something went wrong')
    }
  }

  return (
    <>
      <Nav />
      <main className="max-w-md mx-auto px-4 py-10">
        <h1 className="text-xl font-semibold mb-2">Sign in</h1>
        <p className="text-sm text-slate-600 mb-6">
          An account is free and optional. No password: use Google or get a one-time link by email.
          Without an account, nothing about your assessment is stored.
        </p>
        <GoogleButton onCredential={onGoogle} />
        {state === 'sent' ? (
          <p className="mt-6 text-sm" role="status" data-testid="link-sent">
            If that address can receive mail, a sign-in link is on its way. It works once and expires in 15 minutes.
          </p>
        ) : (
          <form onSubmit={submit} className="mt-6 space-y-3">
            <label className="block text-sm" htmlFor="email">Email</label>
            <input id="email" type="email" required value={email} onChange={(e) => setEmail(e.target.value)}
              className="w-full border border-slate-300 rounded px-3 py-2" data-testid="email-input" />
            <button type="submit" disabled={state === 'sending'}
              className="bg-slate-900 text-white rounded px-4 py-2 text-sm disabled:opacity-50" data-testid="send-link">
              Email me a sign-in link
            </button>
          </form>
        )}
        {error && <p className="mt-4 text-sm text-red-700" role="alert">{error}</p>}
      </main>
    </>
  )
}
