import { useEffect, useState } from 'react'
import { getReminders, ReminderSettings, saveReminders } from '../api/reminders'
import { useAuth } from '../context/AuthContext'

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

// Hidden when the server does not offer reminders (flag off): the first request then fails.
export default function RemindersCard() {
  const { request } = useAuth()
  const [state, setState] = useState<ReminderSettings | null>(null)
  const [cadence, setCadence] = useState<'monthly' | 'quarterly'>('monthly')
  const [months, setMonths] = useState<Set<number>>(new Set())
  const [error, setError] = useState('')
  const [saved, setSaved] = useState(false)

  useEffect(() => {
    getReminders(request).then((s) => {
      setState(s)
      if (s.cadence) setCadence(s.cadence)
      setMonths(new Set(s.review_months ?? []))
    }).catch(() => setState(null))
  }, [request])

  if (!state) return null

  async function save(enabled: boolean) {
    setError('')
    setSaved(false)
    try {
      const next = await saveReminders(request, {
        enabled, cadence, review_months: months.size ? [...months].sort((a, b) => a - b) : null,
      })
      setState(next)
      setSaved(true)
    } catch (e) { setError(e instanceof Error ? e.message : 'Could not save') }
  }

  return (
    <section className="bg-white border border-slate-200 rounded-lg p-4 text-sm space-y-3" data-testid="reminders-card">
      <h2 className="font-medium text-base">Email reminders</h2>
      <p className="text-slate-700">
        Get a short email when it is time to set goals, to record what you did this month, and before
        review season. Emails contain only counts and a link, never the text of your goals or entries.
        Off until you turn it on.
      </p>
      <label className="block">Goals are set every
        <select value={cadence} data-testid="reminders-cadence"
          onChange={(e) => setCadence(e.target.value as 'monthly' | 'quarterly')}
          className="ml-2 border border-slate-300 rounded px-2 py-1 bg-white">
          <option value="monthly">month</option>
          <option value="quarterly">quarter</option>
        </select>
      </label>
      <fieldset>
        <legend className="mb-1">When does your company run performance reviews?</legend>
        <div className="flex flex-wrap gap-2">
          {MONTHS.map((m, i) => (
            <label key={m} className="flex items-center gap-1">
              <input type="checkbox" checked={months.has(i + 1)} data-testid={`reminders-month-${i + 1}`}
                onChange={(e) => {
                  const n = new Set(months)
                  if (e.target.checked) n.add(i + 1); else n.delete(i + 1)
                  setMonths(n)
                }} />
              {m}
            </label>
          ))}
        </div>
        {months.size === 0 && (
          <p className="text-xs text-slate-500 mt-1" data-testid="reminders-assumption">
            Not sure? We assume reviews happen in the first quarter of the year and remind you in early January.
          </p>
        )}
      </fieldset>
      <div className="flex items-center gap-3">
        <button onClick={() => void save(true)} data-testid="reminders-save"
          className="bg-slate-900 text-white rounded-lg px-3 py-1">
          {state.enabled ? 'Save changes' : 'Turn on reminders'}
        </button>
        {state.enabled && (
          <button onClick={() => void save(false)} data-testid="reminders-off" className="underline">
            Turn off
          </button>
        )}
        <span data-testid="reminders-state" className="text-slate-600">
          {state.enabled ? 'Reminders are on' : 'Reminders are off'}
        </span>
      </div>
      {saved && <p className="text-xs text-emerald-700">Saved.</p>}
      {error && <p className="text-xs text-red-600">{error}</p>}
    </section>
  )
}
