import { useState, FormEvent } from 'react'
import { Link } from 'react-router-dom'
import Nav from '../components/Nav'

// Endpoint of an external form service (e.g. Formspree) that emails the owner.
// Set VITE_FEEDBACK_URL on the static site. If unset, we fall back to a GitHub issue.
export const FEEDBACK_URL: string = import.meta.env.VITE_FEEDBACK_URL ?? ''
export const FEEDBACK_EMAIL: string = import.meta.env.VITE_FEEDBACK_EMAIL ?? ''
const ISSUES = 'https://github.com/sergsol/PerformanceAssistant/issues/new?labels=feedback&title=Feedback'

export default function Feedback() {
  const [message, setMessage] = useState('')
  const [email, setEmail] = useState('')
  const [state, setState] = useState<'idle' | 'sending' | 'sent' | 'error'>('idle')

  async function submit(e: FormEvent) {
    e.preventDefault()
    setState('sending')
    try {
      const res = await fetch(FEEDBACK_URL, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
        body: JSON.stringify({ message, email: email || undefined }),
      })
      setState(res.ok ? 'sent' : 'error')
    } catch {
      setState('error')
    }
  }

  return (
    <div className="min-h-[calc(100vh-4rem)] bg-slate-50">
      <Nav />
      <main className="max-w-3xl mx-auto px-4 py-6" data-testid="feedback-page">
        <h1 className="text-2xl font-medium mb-1">Send feedback</h1>
        <p className="text-sm text-slate-600 mb-4">
          Ideas, bugs, or anything that felt off? Your message goes straight to the author.
        </p>
        {!FEEDBACK_URL && FEEDBACK_EMAIL ? (
          <p className="text-sm text-slate-700">
            Write to{' '}
            <a data-testid="feedback-mailto" className="underline"
              href={`mailto:${FEEDBACK_EMAIL}?subject=${encodeURIComponent('Performance Assistant feedback')}`}>
              {FEEDBACK_EMAIL}
            </a>
            . Your email app opens; nothing goes through this app.
          </p>
        ) : !FEEDBACK_URL ? (
          <p className="text-sm text-slate-700">
            Please <a className="underline" href={ISSUES} target="_blank" rel="noreferrer">leave feedback on GitHub</a>.
          </p>
        ) : state === 'sent' ? (
          <p role="status" className="text-sm text-emerald-800 bg-emerald-50 border border-emerald-200 rounded-lg px-3 py-2">
            Thank you! Your message was sent.
          </p>
        ) : (
          <form onSubmit={submit} className="space-y-3">
            <textarea name="message" value={message} onChange={e => setMessage(e.target.value)} rows={6} required maxLength={4000}
              placeholder="Your feedback"
              className="w-full border border-slate-300 rounded-lg px-3 py-3 text-base bg-white" />
            <input name="email" type="email" value={email} onChange={e => setEmail(e.target.value)}
              placeholder="Your email (optional, only if you want a reply)"
              className="w-full border border-slate-300 rounded-lg px-3 py-2 text-base bg-white" />
            <button disabled={state === 'sending' || !message.trim()}
              className="bg-slate-900 text-white rounded-lg px-6 py-3 text-base font-medium disabled:opacity-60">
              {state === 'sending' ? 'Sending…' : 'Send feedback'}
            </button>
            {state === 'error' && <p role="alert" className="text-sm text-red-600">Could not send. Please try again.</p>}
            <p className="text-xs text-slate-500">
              Don’t include confidential information. Your assessment text is never attached.{' '}
              <Link to="/privacy" className="underline">Privacy &amp; GDPR</Link>
            </p>
          </form>
        )}
      </main>
    </div>
  )
}
