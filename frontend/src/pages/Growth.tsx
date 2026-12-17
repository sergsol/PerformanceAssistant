import { useCallback, useEffect, useState } from 'react'
import { Link, Navigate } from 'react-router-dom'
import Nav from '../components/Nav'
import { ACCOUNTS_ENABLED } from '../api/auth'
import {
  addGoal, deleteGoal, DimensionView, getGrowth, GrowthView, setGoalStatus, setTarget, suggestSteps,
} from '../api/growth'
import { useAuth } from '../context/AuthContext'
import { ROLE_GROUPS } from '../data/roles'
import RemindersCard from '../components/RemindersCard'

const BAND: Record<string, string> = {
  Below: 'bg-red-100 text-red-800',
  Meets: 'bg-emerald-100 text-emerald-800',
  Exceeds: 'bg-indigo-100 text-indigo-800',
}

function DimensionCard({ d, period, onChange, onError }: {
  d: DimensionView; period: 'month' | 'quarter'; onChange: () => Promise<void>; onError: (m: string) => void
}) {
  const { request } = useAuth()
  const [picked, setPicked] = useState<Set<string>>(new Set(d.entries.map((e) => e.id)))
  const [steps, setSteps] = useState<string[] | null>(null)
  const [busy, setBusy] = useState(false)

  const fail = (e: unknown) => onError(e instanceof Error ? e.message : 'Something went wrong')

  async function suggest() {
    setBusy(true)
    try { setSteps((await suggestSteps(request, d.name, [...picked])).steps) }
    catch (e) { fail(e) } finally { setBusy(false) }
  }
  async function adopt(text: string) {
    try { await addGoal(request, d.name, text, period); setSteps((s) => (s ? s.filter((x) => x !== text) : s)); await onChange() }
    catch (e) { fail(e) }
  }

  return (
    <section className="bg-white border border-slate-200 rounded-lg p-4 text-sm space-y-2" data-testid="growth-dimension">
      <div className="flex items-center justify-between gap-2">
        <h2 className="font-medium text-base">{d.name}</h2>
        <span className={`rounded px-2 py-0.5 text-xs ${d.current_band ? BAND[d.current_band] : 'bg-slate-100 text-slate-600'}`}>
          {d.current_band ? `Now: ${d.current_band}` : 'No saved result for this area'}
        </span>
      </div>
      <p className="text-slate-700"><span className="font-medium">Expected at the target level:</span> {d.target_expectation}</p>

      {d.evidence_missing ? (
        <p data-testid="evidence-missing" className="text-amber-800 bg-amber-50 border border-amber-200 rounded px-2 py-1">
          No entries in the last 90 days.{' '}
          <Link className="underline" to={`/achievements?dimension=${encodeURIComponent(d.name)}`}>Add an entry for this area</Link>
        </p>
      ) : (
        <div>
          <p className="text-slate-600">
            {d.entries_90d} {d.entries_90d === 1 ? 'entry' : 'entries'} in the last 90 days
            {d.entries_without_impact_90d > 0 && (
              <span data-testid="impact-missing" className="text-amber-800">
                {' '}· {d.entries_without_impact_90d} without a stated impact
              </span>
            )}
          </p>
          <ul className="mt-1 space-y-1">
            {d.entries.map((e) => (
              <li key={e.id}>
                <label className="flex gap-2 items-start">
                  <input type="checkbox" checked={picked.has(e.id)} data-testid="growth-pick"
                    onChange={(ev) => { const n = new Set(picked); if (ev.target.checked) n.add(e.id); else n.delete(e.id); setPicked(n) }} />
                  <span>{e.occurred_on}: {e.text}</span>
                </label>
              </li>
            ))}
          </ul>
        </div>
      )}

      {d.goals.length > 0 && (
        <ul className="space-y-1" data-testid="growth-goals">
          {d.goals.map((g) => (
            <li key={g.id} className="flex items-start gap-2 border border-slate-200 rounded px-2 py-1" data-testid="growth-goal">
              <input type="checkbox" checked={g.status === 'done'} data-testid="goal-done"
                onChange={(ev) => void setGoalStatus(request, g.id, ev.target.checked ? 'done' : 'open').then(onChange).catch(fail)} />
              <span className={g.status === 'done' ? 'line-through text-slate-500' : ''}>{g.text}</span>
              <span className="ml-auto text-xs text-slate-500 whitespace-nowrap" data-testid="goal-progress">
                {g.progress_entries} since adopted{g.due_on ? ` · due ${g.due_on}` : ''}
              </span>
              <button className="text-xs underline text-red-700" data-testid="goal-delete"
                onClick={() => void deleteGoal(request, g.id).then(onChange).catch(fail)}>Remove</button>
            </li>
          ))}
        </ul>
      )}

      <div>
        <button onClick={() => void suggest()} disabled={busy} data-testid="suggest-button"
          className="border border-slate-300 rounded-lg px-3 py-1 disabled:opacity-60">
          {busy ? 'Thinking…' : 'Suggest next steps'}
        </button>
        <p className="text-xs text-slate-500 mt-1">
          Pressing this sends the expectation, your latest result for this area and the ticked entries to the AI model.
        </p>
      </div>
      {steps && (
        <ul className="space-y-1" data-testid="suggestions">
          {steps.map((s) => (
            <li key={s} className="flex gap-2 items-start bg-slate-50 rounded px-2 py-1">
              <span>{s}</span>
              <button className="ml-auto underline whitespace-nowrap" data-testid="adopt"
                onClick={() => void adopt(s)}>Adopt as goal</button>
              <button className="underline text-slate-500" onClick={() => setSteps(steps.filter((x) => x !== s))}>Discard</button>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

export default function Growth() {
  const { user, loading: authLoading, isPaid, request } = useAuth()
  const [view, setView] = useState<GrowthView | null>(null)
  const [error, setError] = useState('')
  const [period, setPeriod] = useState<'month' | 'quarter'>('month')

  const load = useCallback(async () => {
    try { setView(await getGrowth(request)) }
    catch (e) { setError(e instanceof Error ? e.message : 'Could not load') }
  }, [request])

  useEffect(() => { if (user && isPaid) void load() }, [user, isPaid, load])

  if (!ACCOUNTS_ENABLED) return <Navigate to="/" replace />
  if (authLoading) return null
  if (!user) return <Navigate to="/signin" replace />

  async function chooseTarget(key: string) {
    setError('')
    try { setView(await setTarget(request, key || null)) }
    catch (e) { setError(e instanceof Error ? e.message : 'Could not save') }
  }

  return (
    <div className="min-h-[calc(100vh-4rem)] bg-slate-50">
      <Nav />
      <main className="max-w-3xl mx-auto px-4 py-6 space-y-4">
        <h1 className="text-xl font-medium">Your growth plan</h1>
        {!isPaid && (
          <div data-testid="growth-upgrade" className="bg-white border border-slate-200 rounded-lg p-4 text-sm text-slate-700">
            The growth plan is part of the paid plan. <Link to="/" className="underline">Back to start</Link>
          </div>
        )}
        {isPaid && view && (
          <>
            <label className="block text-sm">Where do you want to get to?
              <select value={view.target_role ?? ''} data-testid="growth-target"
                onChange={(e) => void chooseTarget(e.target.value)}
                className="w-full border border-slate-300 rounded-lg px-3 py-2 text-base bg-white">
                <option value="">Choose a target role and level</option>
                {ROLE_GROUPS.map((g) => (
                  <optgroup key={g.id} label={g.label}>
                    {g.levels.map((l) => <option key={l.key} value={l.key}>{l.title}</option>)}
                  </optgroup>
                ))}
              </select>
            </label>
            <p className="text-xs text-slate-500">
              Changing the target removes your adopted goals, because they belong to one level. Only the target and your goals are stored here.
            </p>
            <RemindersCard />
            {view.target_role && !view.assessment_date && (
              <p data-testid="growth-no-assessment" className="text-sm text-amber-800 bg-amber-50 border border-amber-200 rounded px-3 py-2">
                No saved result yet, so “now” is unknown. Run an assessment and save it to history to see your current level per area.
              </p>
            )}
            {view.target_role && !view.consented && (
              <p data-testid="growth-no-consent" className="text-sm text-slate-700 bg-white border border-slate-200 rounded px-3 py-2">
                Start your <Link to="/achievements" className="underline">achievements log</Link> to see evidence per area.
              </p>
            )}
            {view.target_role && (
              <label className="block text-sm">New goals are for
                <select value={period} data-testid="goal-period"
                  onChange={(e) => setPeriod(e.target.value as 'month' | 'quarter')}
                  className="ml-2 border border-slate-300 rounded px-2 py-1 bg-white">
                  <option value="month">this month</option>
                  <option value="quarter">this quarter</option>
                </select>
              </label>
            )}
            {view.dimensions.map((d) => (
              <DimensionCard key={d.name + view.target_role} d={d} period={period} onChange={load} onError={setError} />
            ))}
          </>
        )}
        {error && <p className="text-sm text-red-600">{error}</p>}
      </main>
    </div>
  )
}
