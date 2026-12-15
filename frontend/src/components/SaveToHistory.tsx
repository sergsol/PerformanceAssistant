import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ACCOUNTS_ENABLED } from '../api/auth'
import { saveToHistory, storeDraft } from '../api/history'
import { useAuth } from '../context/AuthContext'
import type { AssessResult } from '../types'

// Shown under a result. Saving is always an explicit click; the server never saves on its own.
export default function SaveToHistory({ result, role }: { result: AssessResult; role: string }) {
  const { user, isPaid, request } = useAuth()
  const navigate = useNavigate()
  const [state, setState] = useState<'idle' | 'saving' | 'saved'>('idle')
  const [error, setError] = useState('')

  if (!ACCOUNTS_ENABLED) return null

  async function save() {
    setState('saving'); setError('')
    try {
      await saveToHistory(request, result, role)
      setState('saved')
    } catch (e) {
      setState('idle')
      setError(e instanceof Error ? e.message : 'Could not save')
    }
  }

  function signInToSave() {
    storeDraft(result, role) // kept in this browser for up to an hour while you sign in
    navigate('/signin')
  }

  return (
    <div className="mt-4 print:hidden text-sm" data-testid="save-history">
      {!user && (
        <button type="button" onClick={signInToSave} data-testid="save-signin"
          className="border border-slate-300 bg-white rounded-lg px-4 py-2">
          Sign in to save this result to your history
        </button>
      )}
      {user && !isPaid && (
        <p data-testid="history-upgrade" className="text-slate-600">
          Saving results and tracking progress over time is part of the paid plan, which is not open yet.
        </p>
      )}
      {user && isPaid && state !== 'saved' && (
        <button type="button" onClick={() => void save()} disabled={state === 'saving'} data-testid="save-button"
          className="bg-slate-900 text-white rounded-lg px-4 py-2 disabled:opacity-60">
          {state === 'saving' ? 'Saving…' : 'Save to history'}
        </button>
      )}
      {state === 'saved' && (
        <p className="text-emerald-700" role="status" data-testid="saved-note">
          Saved. <Link className="underline" to="/history">Open your history</Link>
        </p>
      )}
      {error && <p className="mt-2 text-red-700" role="alert">{error}</p>}
    </div>
  )
}
