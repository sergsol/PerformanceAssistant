import { useCallback, useEffect, useState } from 'react'
import { Link, Navigate } from 'react-router-dom'
import Nav from '../components/Nav'
import { ACCOUNTS_ENABLED } from '../api/auth'
import {
  clearDraft, deleteFromHistory, listHistory, readDraft, saveToHistory, SavedAssessment,
} from '../api/history'
import { useAuth } from '../context/AuthContext'
import { findRole } from '../data/roles'

const CELL: Record<string, string> = {
  Below: 'bg-red-100 text-red-800',
  Meets: 'bg-emerald-100 text-emerald-800',
  Exceeds: 'bg-indigo-100 text-indigo-800',
}

const roleTitle = (key: string) => findRole(key)?.level.title ?? key

export default function History() {
  const { user, loading: authLoading, isPaid, request } = useAuth()
  const [rows, setRows] = useState<SavedAssessment[] | null>(null)
  const [error, setError] = useState('')
  const [draft, setDraft] = useState(readDraft())

  const load = useCallback(async () => {
    try { setRows(await listHistory(request)) }
    catch (e) { setError(e instanceof Error ? e.message : 'Could not load history') }
  }, [request])

  useEffect(() => { if (user && isPaid) void load() }, [user, isPaid, load])

  if (!ACCOUNTS_ENABLED) return <Navigate to="/" replace />
  if (authLoading) return null
  if (!user) return <Navigate to="/signin" replace />

  async function saveDraft() {
    if (!draft) return
    try {
      await saveToHistory(request, draft.result, draft.scorecard_role)
      clearDraft(); setDraft(null); await load()
    } catch (e) { setError(e instanceof Error ? e.message : 'Could not save') }
  }
  async function remove(id: string) {
    try { await deleteFromHistory(request, id); await load() }
    catch (e) { setError(e instanceof Error ? e.message : 'Could not delete') }
  }

  // Oldest first, so the table reads left to right in time.
  const chrono = rows ? [...rows].reverse() : []
  const dims = Array.from(new Set(chrono.flatMap((r) => r.result.dimensions.map((d) => d.dimension))))

  return (
    <div className="min-h-[calc(100vh-4rem)] bg-slate-50">
      <div className="print:hidden"><Nav /></div>
      <main className="max-w-4xl mx-auto px-4 py-6">
        <div className="flex items-center gap-3 mb-4">
          <h1 className="text-xl font-medium">Your history</h1>
          {isPaid && rows && rows.length > 0 && (
            <button onClick={() => window.print()} data-testid="print-history"
              className="ml-auto print:hidden border border-slate-300 bg-white rounded-lg px-4 py-2 text-sm">
              Print
            </button>
          )}
        </div>

        {!isPaid && (
          <div data-testid="history-upgrade" className="bg-white border border-slate-200 rounded-lg p-4 text-sm text-slate-700">
            Saved results and progress charts are part of the paid plan, which is not open yet.
            Your account is free and keeps working for assessments.
          </div>
        )}

        {isPaid && draft && (
          <div data-testid="draft-banner" className="print:hidden bg-amber-50 border border-amber-200 rounded-lg p-4 text-sm mb-4">
            Save the result you just got ({draft.result.overall_band})?
            <button onClick={() => void saveDraft()} data-testid="draft-save" className="ml-3 underline">Save</button>
            <button onClick={() => { clearDraft(); setDraft(null) }} className="ml-3 underline text-slate-600">Discard</button>
          </div>
        )}

        {error && <p className="text-sm text-red-700 mb-3" role="alert">{error}</p>}

        {isPaid && rows && rows.length === 0 && (
          <p className="text-sm text-slate-600" data-testid="history-empty">
            Nothing saved yet. Run an assessment and press “Save to history”. <Link to="/" className="underline">Start</Link>
          </p>
        )}

        {isPaid && rows && rows.length > 0 && (
          <>
            <div className="overflow-x-auto bg-white border border-slate-200 rounded-lg mb-6">
              <table className="w-full text-sm" data-testid="trend-table">
                <thead>
                  <tr className="text-left text-slate-600">
                    <th className="px-3 py-2 font-medium">Dimension</th>
                    {chrono.map((r) => (
                      <th key={r.id} className="px-3 py-2 font-medium whitespace-nowrap">{r.taken_at}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <td className="px-3 py-2 font-medium">Overall</td>
                    {chrono.map((r) => (
                      <td key={r.id} className="px-3 py-2">
                        <span className={`px-2 py-0.5 rounded text-xs ${CELL[r.overall_band]}`}>{r.overall_band}</span>
                      </td>
                    ))}
                  </tr>
                  {dims.map((name) => (
                    <tr key={name} className="border-t border-slate-100">
                      <td className="px-3 py-2">{name}</td>
                      {chrono.map((r) => {
                        const d = r.result.dimensions.find((x) => x.dimension === name)
                        return (
                          <td key={r.id} className="px-3 py-2">
                            {d ? (d.insufficient_evidence
                              ? <span className="text-xs text-slate-500">n/a</span>
                              : <span className={`px-2 py-0.5 rounded text-xs ${CELL[d.band]}`}>{d.band}</span>) : '–'}
                          </td>
                        )
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <ul className="space-y-3" data-testid="history-list">
              {rows.map((r) => (
                <li key={r.id} className="bg-white border border-slate-200 rounded-lg p-4">
                  <div className="flex items-center gap-3">
                    <span className="font-medium">{r.taken_at}</span>
                    <span className="text-slate-600 text-sm">{roleTitle(r.scorecard_role)}</span>
                    {r.label && <span className="text-sm text-slate-500">· {r.label}</span>}
                    <span className={`ml-auto px-2 py-0.5 rounded text-xs ${CELL[r.overall_band]}`}>{r.overall_band}</span>
                    <button onClick={() => void remove(r.id)} data-testid="delete-record"
                      className="print:hidden text-xs underline text-slate-500">Delete</button>
                  </div>
                  <p className="text-sm text-slate-700 mt-2">{r.result.overall_summary}</p>
                  {r.result.recommendations.length > 0 && (
                    <ul className="text-sm text-slate-600 mt-2 list-disc pl-5">
                      {r.result.recommendations.map((x, i) => <li key={i}>{x}</li>)}
                    </ul>
                  )}
                </li>
              ))}
            </ul>
          </>
        )}
      </main>
    </div>
  )
}
