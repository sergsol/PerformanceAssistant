import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Achievement, entryAsText, getState, listEntries } from '../api/achievements'
import { useAuth } from '../context/AuthContext'

const PERIODS = [
  { label: 'Last 30 days', days: 30 },
  { label: 'Last 90 days', days: 90 },
  { label: 'Last year', days: 365 },
]

/** Lets a paid user copy chosen log entries into the self-assessment text. Nothing is sent
 *  anywhere until they submit the form themselves. */
export default function InsertAchievements({ onInsert }: { onInsert: (text: string) => void }) {
  const { isPaid, request } = useAuth()
  const [open, setOpen] = useState(false)
  const [consented, setConsented] = useState(true)
  const [days, setDays] = useState(90)
  const [rows, setRows] = useState<Achievement[]>([])
  const [picked, setPicked] = useState<Set<string>>(new Set())
  const [error, setError] = useState('')

  if (!isPaid) return null

  async function load(d: number) {
    setError('')
    try {
      const st = await getState(request)
      setConsented(st.consented)
      if (!st.consented) { setRows([]); return }
      const from = new Date(Date.now() - d * 86_400_000).toISOString().slice(0, 10)
      setRows(await listEntries(request, from)); setPicked(new Set())
    } catch (e) { setError(e instanceof Error ? e.message : 'Could not load your entries') }
  }

  function toggle() {
    const next = !open
    setOpen(next)
    if (next) void load(days)
  }

  function insert() {
    const chosen = rows.filter((r) => picked.has(r.id)).map((r) => `- ${entryAsText(r)}`)
    if (chosen.length) onInsert(chosen.join('\n'))
    setOpen(false)
  }

  return (
    <div className="mb-4 print:hidden text-sm" data-testid="insert-achievements">
      <button type="button" onClick={toggle} data-testid="insert-toggle"
        className="text-slate-600 hover:text-slate-900 underline">
        {open ? 'Close' : 'Insert from my achievements'}
      </button>
      {open && (
        <div className="mt-2 bg-white border border-slate-200 rounded-lg p-3 space-y-2">
          {!consented ? (
            <p>You have not started your log yet. <Link to="/achievements" className="underline">Open achievements</Link></p>
          ) : (
            <>
              <label className="block">Period{' '}
                <select value={days} data-testid="insert-period"
                  onChange={(e) => { const d = Number(e.target.value); setDays(d); void load(d) }}
                  className="border border-slate-300 rounded px-2 py-1">
                  {PERIODS.map((p) => <option key={p.days} value={p.days}>{p.label}</option>)}
                </select>
              </label>
              {rows.length === 0 ? <p data-testid="insert-empty">No entries in this period.</p> : (
                <ul className="space-y-1">
                  {rows.map((r) => (
                    <li key={r.id}>
                      <label className="flex gap-2 items-start">
                        <input type="checkbox" checked={picked.has(r.id)} data-testid="insert-pick"
                          onChange={(e) => {
                            const n = new Set(picked)
                            if (e.target.checked) n.add(r.id); else n.delete(r.id)
                            setPicked(n)
                          }} />
                        <span>{entryAsText(r)}</span>
                      </label>
                    </li>
                  ))}
                </ul>
              )}
              <button type="button" onClick={insert} disabled={picked.size === 0} data-testid="insert-button"
                className="border border-slate-300 rounded-lg px-3 py-1 disabled:opacity-50">
                Insert into my self-assessment
              </button>
              <p className="text-xs text-slate-500">Inserted text is yours to edit. Nothing is sent until you press “Get assessment”.</p>
            </>
          )}
          {error && <p className="text-red-600">{error}</p>}
        </div>
      )}
    </div>
  )
}
