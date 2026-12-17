import { useCallback, useEffect, useState, FormEvent } from 'react'
import { Link, Navigate, useSearchParams } from 'react-router-dom'
import Nav from '../components/Nav'
import { ACCOUNTS_ENABLED } from '../api/auth'
import {
  Achievement, AchievementInput, addEntry, consent, deleteEntry, getDimensions, getState,
  listEntries, PROMPT_QUESTIONS, REWRITES, updateEntry,
} from '../api/achievements'
import { useAuth } from '../context/AuthContext'
import { useSelection } from '../context/SelectionContext'

const EMPTY: AchievementInput = {
  text: '', dimension: null, impact_what: null, impact_before: null, impact_after: null,
}
const input = 'w-full border border-slate-300 rounded-lg px-3 py-2 text-base bg-white'

export default function Achievements() {
  const { user, loading: authLoading, isPaid, request } = useAuth()
  const { selection } = useSelection()
  const [params] = useSearchParams()
  const [consented, setConsented] = useState<boolean | null>(null)
  const [rows, setRows] = useState<Achievement[]>([])
  const [dims, setDims] = useState<string[]>([])
  const [form, setForm] = useState<AchievementInput>({ ...EMPTY, dimension: params.get('dimension') })
  const [editing, setEditing] = useState<string | null>(null)
  const [hint, setHint] = useState(false)
  const [error, setError] = useState('')

  const load = useCallback(async () => {
    try {
      const st = await getState(request)
      setConsented(st.consented)
      if (st.consented) setRows(await listEntries(request))
    } catch (e) { setError(e instanceof Error ? e.message : 'Could not load') }
  }, [request])

  useEffect(() => { if (user && isPaid) void load() }, [user, isPaid, load])
  useEffect(() => {
    if (selection) void getDimensions(selection.scorecardKey).then(setDims)
  }, [selection])

  if (!ACCOUNTS_ENABLED) return <Navigate to="/" replace />
  if (authLoading) return null
  if (!user) return <Navigate to="/signin" replace />

  const set = (k: keyof AchievementInput, v: string) => setForm({ ...form, [k]: v || null })

  async function accept() {
    try { await consent(request); setConsented(true); await load() }
    catch (e) { setError(e instanceof Error ? e.message : 'Could not save your choice') }
  }

  async function save(e: FormEvent) {
    e.preventDefault(); setError(''); setHint(false)
    const noImpact = !form.impact_what && !form.impact_before && !form.impact_after
    try {
      if (editing) await updateEntry(request, editing, form)
      else await addEntry(request, form)
      setForm(EMPTY); setEditing(null); setHint(noImpact)
      await load()
    } catch (err) { setError(err instanceof Error ? err.message : 'Could not save') }
  }

  function edit(a: Achievement) {
    setEditing(a.id); setHint(false)
    setForm({
      text: a.text, dimension: a.dimension, impact_what: a.impact_what,
      impact_before: a.impact_before, impact_after: a.impact_after, occurred_on: a.occurred_on,
    })
  }

  async function remove(id: string) {
    try { await deleteEntry(request, id); if (editing === id) { setEditing(null); setForm(EMPTY) }; await load() }
    catch (err) { setError(err instanceof Error ? err.message : 'Could not delete') }
  }

  return (
    <div className="min-h-[calc(100vh-4rem)] bg-slate-50">
      <Nav />
      <main className="max-w-2xl mx-auto px-4 py-6">
        <h1 className="text-xl font-medium mb-1">Your achievements</h1>
        {!isPaid && (
          <div data-testid="achievements-upgrade" className="bg-white border border-slate-200 rounded-lg p-4 text-sm text-slate-700">
            The achievements log is part of the paid plan. <Link to="/" className="underline">Back to start</Link>
          </div>
        )}
        {isPaid && consented === false && (
          <div data-testid="achievements-consent" className="bg-white border border-slate-200 rounded-lg p-4 text-sm text-slate-700 space-y-3">
            <p>
              Write down what you did and what changed because of it, as it happens, so your next
              self-assessment is complete. What you write here is stored with your account until you
              delete it or ask us to erase your data. It is never sent to the AI model unless you
              insert it into a self-assessment and submit it. Please do not enter confidential
              company information.
            </p>
            <button onClick={() => void accept()} data-testid="achievements-accept"
              className="bg-slate-900 text-white rounded-lg px-5 py-2 text-sm">
              I understand, start my log
            </button>
          </div>
        )}
        {isPaid && consented && (
          <>
            <p className="text-sm text-slate-600 mb-4">
              Focus on the result, not the activity: what changed, by how much, and for whom.
            </p>
            <form onSubmit={save} className="space-y-3 mb-6" data-testid="achievement-form">
              <label className="block text-sm">What did you do?
                <textarea className={input} rows={3} maxLength={1000} required value={form.text}
                  data-testid="achievement-text" onChange={(e) => setForm({ ...form, text: e.target.value })}
                  placeholder="e.g. Cut checkout regression from 2 days to 3 hours by automating the top 40 risk cases" />
              </label>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <label className="block text-sm sm:col-span-3">What changed? (optional)
                  <input className={input} maxLength={300} value={form.impact_what ?? ''}
                    data-testid="achievement-impact" onChange={(e) => set('impact_what', e.target.value)}
                    placeholder="e.g. regression run time, escaped defects, release cycle" />
                </label>
                <label className="block text-sm">Before
                  <input className={input} maxLength={100} value={form.impact_before ?? ''}
                    onChange={(e) => set('impact_before', e.target.value)} placeholder="2 days" />
                </label>
                <label className="block text-sm">After
                  <input className={input} maxLength={100} value={form.impact_after ?? ''}
                    onChange={(e) => set('impact_after', e.target.value)} placeholder="3 hours" />
                </label>
                <label className="block text-sm">Area (optional)
                  {dims.length > 0 ? (
                    <select className={input} value={form.dimension ?? ''} data-testid="achievement-dimension"
                      onChange={(e) => set('dimension', e.target.value)}>
                      <option value="">Not set</option>
                      {Array.from(new Set([...dims, ...(form.dimension ? [form.dimension] : [])])).map((d) => (
                        <option key={d} value={d}>{d}</option>
                      ))}
                    </select>
                  ) : (
                    <input className={input} maxLength={120} value={form.dimension ?? ''}
                      onChange={(e) => set('dimension', e.target.value)} />
                  )}
                </label>
              </div>
              <div className="flex gap-2">
                <button className="bg-slate-900 text-white rounded-lg px-5 py-2 text-sm" data-testid="achievement-save">
                  {editing ? 'Update entry' : 'Add entry'}
                </button>
                {editing && (
                  <button type="button" className="border border-slate-300 bg-white rounded-lg px-4 py-2 text-sm"
                    onClick={() => { setEditing(null); setForm(EMPTY) }}>Cancel</button>
                )}
              </div>
              {hint && (
                <div data-testid="impact-hint" className="rounded-lg border border-amber-300 bg-amber-50 text-amber-900 p-3 text-sm">
                  <p className="font-medium">Saved. Next time, try turning the activity into an outcome:</p>
                  <ul className="list-disc ml-5 mt-1 space-y-1">
                    {REWRITES.map((r) => (
                      <li key={r.activity}><span className="line-through">{r.activity}</span> → {r.outcome}</li>
                    ))}
                  </ul>
                </div>
              )}
            </form>
            <details className="mb-6 text-sm text-slate-700">
              <summary className="cursor-pointer">Questions that help</summary>
              <ul className="list-disc ml-5 mt-1">{PROMPT_QUESTIONS.map((q) => <li key={q}>{q}</li>)}</ul>
            </details>
            {rows.length === 0 ? (
              <p data-testid="achievements-empty" className="text-sm text-slate-600">No entries yet.</p>
            ) : (
              <ul data-testid="achievements-list" className="space-y-3">
                {rows.map((a) => (
                  <li key={a.id} className="bg-white border border-slate-200 rounded-lg p-3 text-sm" data-testid="achievement-item">
                    <div className="flex justify-between gap-2 text-xs text-slate-500">
                      <span>{a.occurred_on}{a.dimension ? ` · ${a.dimension}` : ''}</span>
                      <span>{a.has_impact ? 'States an impact' : 'No impact stated'}</span>
                    </div>
                    <p className="mt-1">{a.text}</p>
                    {a.has_impact && (
                      <p className="mt-1 text-slate-600">
                        {[a.impact_what, a.impact_before && a.impact_after ? `${a.impact_before} → ${a.impact_after}` : a.impact_before || a.impact_after].filter(Boolean).join(': ')}
                      </p>
                    )}
                    <div className="mt-2 flex gap-3 text-xs">
                      <button className="underline" onClick={() => edit(a)}>Edit</button>
                      <button className="underline text-red-700" data-testid="achievement-delete" onClick={() => void remove(a.id)}>Delete</button>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </>
        )}
        {error && <p className="mt-4 text-sm text-red-600">{error}</p>}
      </main>
    </div>
  )
}
