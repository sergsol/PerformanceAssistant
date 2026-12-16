import { useEffect, useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { ACCOUNTS_ENABLED } from '../api/auth'
import { dismissPrompt, getState, PROMPT_QUESTIONS } from '../api/achievements'
import { useAuth } from '../context/AuthContext'

/** Asks an opted-in paid user, at most once per 30 days, what they did recently. */
export default function AchievementsPrompt() {
  const { user, isPaid, request } = useAuth()
  const { pathname } = useLocation()
  const [due, setDue] = useState(false)

  useEffect(() => {
    if (!ACCOUNTS_ENABLED || !user || !isPaid) { setDue(false); return }
    let live = true
    getState(request).then((s) => { if (live) setDue(s.prompt_due) }).catch(() => {})
    return () => { live = false }
  }, [user, isPaid, request])

  if (!due || pathname === '/achievements') return null

  async function dismiss() {
    setDue(false)
    try { await dismissPrompt(request) } catch { /* shown again next visit */ }
  }

  return (
    <div role="dialog" aria-label="What did you do recently?" data-testid="achievements-prompt"
      className="fixed bottom-4 right-4 left-4 sm:left-auto sm:w-96 z-50 bg-white border border-slate-300 rounded-xl shadow-lg p-4 text-sm print:hidden">
      <p className="font-medium">What did you do recently?</p>
      <p className="text-slate-600 mt-1">A minute now saves you from forgetting it at review time. Think about:</p>
      <ul className="list-disc ml-5 mt-1 text-slate-700">{PROMPT_QUESTIONS.map((q) => <li key={q}>{q}</li>)}</ul>
      <p className="text-slate-600 mt-2">Example: “Cut regression from 2 days to 3 hours by automating the top 40 risk cases.”</p>
      <div className="mt-3 flex gap-3">
        <Link to="/achievements" onClick={() => setDue(false)} data-testid="prompt-add"
          className="bg-slate-900 text-white rounded-lg px-4 py-2">Add an entry</Link>
        <button onClick={() => void dismiss()} data-testid="prompt-dismiss"
          className="border border-slate-300 rounded-lg px-4 py-2">Not now</button>
      </div>
    </div>
  )
}
