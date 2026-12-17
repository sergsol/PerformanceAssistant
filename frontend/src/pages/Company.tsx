import { useEffect, useState, FormEvent } from 'react'
import { Link, Navigate } from 'react-router-dom'
import Nav from '../components/Nav'
import { ACCOUNTS_ENABLED } from '../api/auth'
import { clearCompany, CompanyProfile, getCompany, saveCompany, SIZE_BANDS, STAGES } from '../api/company'
import { useAuth } from '../context/AuthContext'

const EMPTY: CompanyProfile = {
  size_band: null, stage: null, team_structure: null, evaluation: null, description: null,
}
const field = 'w-full border border-slate-300 rounded-lg px-3 py-2 text-base bg-white'

export default function Company() {
  const { user, loading: authLoading, isPaid, request } = useAuth()
  const [form, setForm] = useState<CompanyProfile>(EMPTY)
  const [loaded, setLoaded] = useState(false)
  const [status, setStatus] = useState('')
  const [error, setError] = useState('')

  useEffect(() => {
    if (!user || !isPaid) return
    getCompany(request).then((p) => { setForm(p); setLoaded(true) }).catch((e) => setError(e instanceof Error ? e.message : 'Could not load'))
  }, [user, isPaid, request])

  if (!ACCOUNTS_ENABLED) return <Navigate to="/" replace />
  if (authLoading) return null
  if (!user) return <Navigate to="/signin" replace />

  const set = (k: keyof CompanyProfile, v: string) => setForm({ ...form, [k]: v || null })

  async function save(e: FormEvent) {
    e.preventDefault(); setStatus(''); setError('')
    try { setForm(await saveCompany(request, form)); setStatus('Saved') }
    catch (err) { setError(err instanceof Error ? err.message : 'Could not save') }
  }
  async function clear() {
    setStatus(''); setError('')
    try { await clearCompany(request); setForm(EMPTY); setStatus('Cleared') }
    catch (err) { setError(err instanceof Error ? err.message : 'Could not clear') }
  }

  return (
    <div className="min-h-[calc(100vh-4rem)] bg-slate-50">
      <Nav />
      <main className="max-w-2xl mx-auto px-4 py-6">
        <h1 className="text-xl font-medium mb-1">Your company</h1>
        {!isPaid ? (
          <div data-testid="company-upgrade" className="bg-white border border-slate-200 rounded-lg p-4 text-sm text-slate-700">
            The company profile is part of the paid plan. <Link to="/" className="underline">Back to start</Link>
          </div>
        ) : (
          <form onSubmit={save} className="space-y-3" data-testid="company-form">
            {/* Locked until the saved profile has loaded, so a late response cannot overwrite edits. */}
            <fieldset disabled={!loaded} className="space-y-3 border-0 p-0 m-0 min-w-0">
            <p className="text-sm text-slate-600">
              Tell us about your company so your assessment is judged against realistic expectations. It is sent
              to the AI model with your assessments, never shared otherwise, and you can edit or clear it any time.
              Please do not enter confidential information.
            </p>
            <label className="block text-sm">Company size (people)
              <select className={field} value={form.size_band ?? ''} data-testid="company-size"
                onChange={(e) => set('size_band', e.target.value)}>
                <option value="">Not set</option>
                {SIZE_BANDS.map((s) => <option key={s} value={s}>{s}</option>)}
              </select>
            </label>
            <label className="block text-sm">Type / stage
              <select className={field} value={form.stage ?? ''} data-testid="company-stage"
                onChange={(e) => set('stage', e.target.value)}>
                <option value="">Not set</option>
                {STAGES.map((s) => <option key={s} value={s}>{s}</option>)}
              </select>
            </label>
            <label className="block text-sm">Team structure
              <input className={field} maxLength={300} value={form.team_structure ?? ''} data-testid="company-team"
                onChange={(e) => set('team_structure', e.target.value)} placeholder="e.g. two squads, no dedicated QA team" />
            </label>
            <label className="block text-sm">How performance is judged there
              <textarea className={field} rows={3} maxLength={500} value={form.evaluation ?? ''} data-testid="company-eval"
                onChange={(e) => set('evaluation', e.target.value)} placeholder="e.g. quarterly goals, impact over output" />
            </label>
            <label className="block text-sm">Anything else about the company
              <textarea className={field} rows={4} maxLength={2000} value={form.description ?? ''} data-testid="company-desc"
                onChange={(e) => set('description', e.target.value)} />
            </label>
            <div className="flex gap-2 items-center">
              <button className="bg-slate-900 text-white rounded-lg px-5 py-2 text-sm" data-testid="company-save">Save</button>
              <button type="button" onClick={() => void clear()} data-testid="company-clear"
                className="border border-slate-300 bg-white rounded-lg px-4 py-2 text-sm">Clear profile</button>
              {status && <span data-testid="company-status" className="text-sm text-emerald-700">{status}</span>}
            </div>
            </fieldset>
            {error && <p className="text-sm text-red-600">{error}</p>}
          </form>
        )}
      </main>
    </div>
  )
}
