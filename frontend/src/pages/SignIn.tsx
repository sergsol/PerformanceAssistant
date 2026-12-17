import { useCallback, useState, FormEvent } from 'react'
import { Navigate, useNavigate, Link } from 'react-router-dom'
import Nav from '../components/Nav'
import GoogleButton from '../components/GoogleButton'
import { ACCOUNTS_ENABLED, requestMagicLink, signInWithGoogle } from '../api/auth'
import { useAuth } from '../context/AuthContext'
import { readDraft } from '../api/history'

const BENEFITS = [
  { title: 'Your assessments, over time', text: 'Save results and see how your band moves from one cycle to the next.' },
  { title: 'A growth plan that follows you', text: 'Pick a target role, track the gaps, keep goals you have adopted.' },
  { title: 'Achievements and context', text: 'Log wins as they happen and add company context for sharper feedback.' },
]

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
    <div className="min-h-[calc(100vh-4rem)] bg-slate-50">
      <Nav />
      <main className="max-w-5xl mx-auto px-3 sm:px-4 py-6 sm:py-14">
        <div className="grid grid-cols-1 lg:grid-cols-5 rounded-2xl overflow-hidden border border-slate-200 bg-white shadow-sm">
          <aside className="lg:col-span-2 min-w-0 bg-slate-900 text-white p-6 sm:p-10 flex flex-col">
            <p className="text-xs uppercase tracking-widest text-slate-400">Perform Compass</p>
            <h2 className="mt-3 text-2xl font-semibold leading-snug">Keep your performance story in one place.</h2>
            <ul className="mt-8 space-y-5 text-sm">
              {BENEFITS.map((b) => (
                <li key={b.title} className="flex gap-3">
                  <span aria-hidden className="mt-0.5 h-5 w-5 shrink-0 rounded-full bg-emerald-400/20 text-emerald-300 text-xs flex items-center justify-center">✓</span>
                  <span>
                    <span className="block font-medium">{b.title}</span>
                    <span className="block text-slate-300">{b.text}</span>
                  </span>
                </li>
              ))}
            </ul>
            <p className="mt-auto pt-8 text-xs text-slate-400">
              Free to join. The assessment itself still works without an account and stores nothing.
            </p>
          </aside>

          <section className="lg:col-span-3 min-w-0 p-6 sm:p-12 flex flex-col justify-center">
            <div className="w-full max-w-sm mx-auto">
              <h1 className="text-2xl font-semibold text-slate-900">Sign in or create an account</h1>
              <p className="mt-2 text-sm text-slate-600">No password to remember. New here? An account is created automatically.</p>

              <div className="mt-8">
                <GoogleButton onCredential={onGoogle} />
              </div>

              <div className="my-6 flex items-center gap-3 text-xs uppercase tracking-wide text-slate-600" role="separator">
                <span className="h-px flex-1 bg-slate-200" />or with email<span className="h-px flex-1 bg-slate-200" />
              </div>

              {state === 'sent' ? (
                <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-900" role="status" data-testid="link-sent">
                  <p className="font-medium">Check your inbox</p>
                  <p className="mt-1">
                    If that address can receive mail, a sign-in link is on its way. It works once and expires in 15 minutes.
                    Nothing there? Look in spam.
                  </p>
                  <button type="button" onClick={() => setState('idle')} className="mt-3 text-emerald-900 underline">
                    Use a different email
                  </button>
                </div>
              ) : (
                <form onSubmit={submit} className="space-y-3">
                  <label className="block text-sm font-medium text-slate-700" htmlFor="email">Email address</label>
                  <input id="email" type="email" required autoComplete="email" placeholder="you@company.com"
                    value={email} onChange={(e) => setEmail(e.target.value)}
                    className="w-full border border-slate-300 rounded-lg px-3 py-2.5 text-base bg-white focus:outline-none focus:ring-2 focus:ring-slate-900 focus:border-slate-900"
                    data-testid="email-input" />
                  <button type="submit" disabled={state === 'sending'}
                    className="w-full bg-slate-900 hover:bg-slate-800 text-white rounded-lg px-4 py-2.5 text-sm font-medium disabled:opacity-50"
                    data-testid="send-link">
                    {state === 'sending' ? 'Sending…' : 'Email me a sign-in link'}
                  </button>
                </form>
              )}

              {error && <p className="mt-4 text-sm text-red-700" role="alert">{error}</p>}

              <p className="mt-8 text-xs text-slate-500">
                By continuing you agree to how we handle data described in the{' '}
                <Link to="/privacy" className="underline">privacy notice</Link>.
              </p>
            </div>
          </section>
        </div>
      </main>
    </div>
  )
}
