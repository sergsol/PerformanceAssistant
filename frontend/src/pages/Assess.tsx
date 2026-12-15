import { useState, useRef, FormEvent, ChangeEvent } from 'react'
import { Link, Navigate } from 'react-router-dom'
import { trackEvent } from '../analytics'
import Nav from '../components/Nav'
import { assess } from '../api/assess'
import { ApiError } from '../api/client'
import { useSelection } from '../context/SelectionContext'
import SaveToHistory from '../components/SaveToHistory'
import { useAuth } from '../context/AuthContext'
import { listHistory } from '../api/history'
import { findRole } from '../data/roles'
import { tipsFor } from '../data/tips'
import ComparisonView from '../components/ComparisonView'
import { downloadResult, readPreviousResult } from '../lib/exportResult'
import type { AssessResponse, AssessResult } from '../types'

const BAND_COLOR: Record<string, string> = {
  Below: 'bg-red-100 text-red-800',
  Meets: 'bg-emerald-100 text-emerald-800',
  Exceeds: 'bg-indigo-100 text-indigo-800',
}

// Recommended minimum so the model has something to grade (mirrors the server heuristic).
const MIN_WORDS = 120
// Hard minimum: the button stays disabled below this (mirrors ASSESS_MIN_SELF_REPORT_CHARS).
const MIN_CHARS = 400
const wordCount = (t: string) => t.trim().split(/\s+/).filter(Boolean).length

export default function Assess() {
  const [text, setText] = useState('')
  const [result, setResult] = useState<AssessResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [showTips, setShowTips] = useState(false)
  const [previous, setPrevious] = useState<{ name: string; result: AssessResult } | null>(null)
  const [prevError, setPrevError] = useState('')
  const [compareLatest, setCompareLatest] = useState(false)
  const fileRef = useRef<HTMLInputElement>(null)
  const { isPaid, request } = useAuth()
  const { selection } = useSelection()

  // Nothing chosen yet (e.g. deep link): start at the role selector.
  const role = selection ? findRole(selection.scorecardKey) : null
  if (!selection || !role) return <Navigate to="/" replace />

  const tips = tipsFor(selection.scorecardKey)
  const words = wordCount(text)
  const chars = text.trim().length
  const tooShort = chars < MIN_CHARS

  async function handleFile(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0]
    setPrevError('')
    if (!file) return
    try {
      setPrevious({ name: file.name, result: await readPreviousResult(file) })
    } catch (err) {
      setPrevious(null)
      setPrevError(err instanceof Error ? err.message : 'Could not read the file')
    }
  }

  function clearPrevious() {
    setPrevious(null); setPrevError('')
    if (fileRef.current) fileRef.current.value = ''
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault()
    setLoading(true); setError(''); setResult(null)
    try {
      // Paid users can compare with their latest saved result; the server keeps no state for this.
      let prev = previous?.result ?? null
      if (compareLatest && isPaid) {
        const latest = (await listHistory(request, 1))[0]
        if (latest) prev = latest.result
      }
      const r = await assess({
        self_report: text,
        scorecard_role: selection!.scorecardKey,
        company: selection!.company || null,
        tech_context: selection!.techContext || null,
        previous_result: prev,
      })
      setResult(r)
      trackEvent('assessment_completed', { role: selection!.scorecardKey })
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Something went wrong')
    } finally { setLoading(false) }
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <div className="print:hidden"><Nav /></div>
      <main className="max-w-3xl mx-auto px-4 py-6">
        <h1 className="text-xl font-medium mb-1">Your self-assessment</h1>
        <p className="hidden print:block text-xs text-slate-500 mb-2">
          {role.level.title} · {new Date().toLocaleDateString()}
        </p>
        <p className="text-sm text-slate-600 mb-4">
          Assessed against <span className="font-medium">{role.level.title}</span> expectations.
        </p>
        {tips.length > 0 && (
          <div className="mb-4 print:hidden">
            <button onClick={() => setShowTips(!showTips)}
              className="flex items-center gap-2 text-sm text-slate-600 hover:text-slate-900">
              <span>{showTips ? '▾' : '▸'}</span>
              Tips for a stronger self assessment
            </button>
            {showTips && (
              <div className="mt-3 grid grid-cols-1 sm:grid-cols-2 gap-3">
                {tips.map((tip, i) => (
                  <div key={i} className="rounded-lg border border-slate-200 overflow-hidden text-sm">
                    <div className="bg-red-50 px-3 py-2 text-red-800">
                      <span className="font-medium">Instead of:</span> {tip.weak}
                    </div>
                    <div className="bg-emerald-50 px-3 py-2 text-emerald-800">
                      <span className="font-medium">Write:</span> {tip.strong}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        <div className="mb-4 print:hidden text-sm" data-testid="previous-upload">
          <label className="block text-slate-600 mb-1" htmlFor="previous-file">
            Have a result from an earlier run? Upload it to see what changed (optional).
          </label>
          <input id="previous-file" ref={fileRef} type="file" accept="application/json,.json"
            onChange={handleFile} className="text-sm" />
          {previous && (
            <p className="mt-1 text-emerald-700">
              Loaded: {previous.name}{' '}
              <button type="button" onClick={clearPrevious} className="underline text-slate-600">remove</button>
            </p>
          )}
          {prevError && <p className="mt-1 text-red-600" role="alert">{prevError}</p>}
          <p className="mt-1 text-xs text-slate-500">
            The file is processed in memory and never stored on our servers.
          </p>
        </div>

        {isPaid && (
          <label className="mb-4 print:hidden flex items-center gap-2 text-sm text-slate-700">
            <input type="checkbox" checked={compareLatest} onChange={(e) => setCompareLatest(e.target.checked)}
              data-testid="compare-latest" />
            Compare with my latest saved result
          </label>
        )}

        <form onSubmit={handleSubmit} className="space-y-3 print:hidden">
          <textarea
            name="self_report"
            value={text}
            onChange={e => setText(e.target.value)}
            rows={8}
            required
            aria-describedby="length-hint"
            placeholder="Describe what you've been working on this performance cycle — include specific examples, numbers, and outcomes where you can."
            className="w-full border border-slate-300 rounded-lg px-3 py-3 text-base bg-white resize-y"
          />
          <button disabled={loading || tooShort}
            className="w-full sm:w-auto bg-slate-900 text-white rounded-lg px-6 py-3 text-base font-medium disabled:opacity-60">
            {loading ? 'Assessing…' : 'Get assessment'}
          </button>
        </form>
        <p data-testid="length-hint" id="length-hint"
          className={`text-xs mt-2 ${chars > 0 && (tooShort || words < MIN_WORDS) ? 'text-amber-700' : 'text-slate-500'}`}>
          {chars === 0
            ? `Write at least ${MIN_CHARS} characters (a few sentences, ideally ${MIN_WORDS}+ words): what you did, how, and what changed as a result.`
            : tooShort
              ? `${chars}/${MIN_CHARS} characters — add more detail to enable the assessment.`
              : words < MIN_WORDS
                ? `${words} words — you can submit, but more examples and outcomes (aim for ${MIN_WORDS}+) give a more reliable assessment.`
                : `${words} words — good amount of detail.`}
        </p>
        <p className="text-xs text-slate-500 mt-2">
          🔒 Not stored: your text is sent to an AI model only to produce this result, and disappears when you close the page.{' '}
          <Link to="/privacy" className="underline">Privacy &amp; GDPR</Link>
        </p>

        {error && <p className="mt-4 text-sm text-red-600 bg-red-50 border border-red-200 rounded-lg px-3 py-2">{error}</p>}

        {result && (
          <div className="mt-6">
            <div className="flex gap-2 mb-3 print:hidden">
              <button type="button" onClick={() => downloadResult(result, selection!.scorecardKey)}
                className="border border-slate-300 bg-white rounded-lg px-4 py-2 text-sm">
                Download result (.json)
              </button>
              <button type="button" onClick={() => window.print()}
                className="border border-slate-300 bg-white rounded-lg px-4 py-2 text-sm">
                Save as PDF
              </button>
            </div>
            <SaveToHistory result={result} role={selection!.scorecardKey} />
            {result.comparison && <ComparisonView comparison={result.comparison} />}
            {result.evidence_level === 'low' && (
              <div role="alert" data-testid="low-evidence-warning"
                className="rounded-xl p-4 mb-4 bg-amber-50 border border-amber-300 text-amber-900">
                <p className="font-medium text-sm">Not enough information for a reliable assessment</p>
                <p className="text-sm mt-1">
                  {result.input_too_short && result.input_words != null
                    ? `You wrote ${result.input_words} words. `
                    : ''}
                  {result.evidence_note ||
                    'Treat the ratings below as a rough guess. Describe more of your work — specific examples, your role, numbers and outcomes — and run the assessment again.'}
                </p>
              </div>
            )}
            <div className={`rounded-xl p-4 mb-4 ${result.trending ? 'bg-amber-50 border border-amber-200' : 'bg-white border border-slate-200'}`}>
              <p className="text-sm text-slate-600">Overall verdict</p>
              <p className="text-2xl font-medium">
                {result.overall_band}{result.trending && ` — trending ${result.trending}`}
              </p>
              <p className="text-sm text-slate-700 mt-2">{result.overall_summary}</p>
            </div>

            <p className="text-sm text-slate-600 mb-2">By dimension</p>
            <div className="space-y-2 mb-4">
              {result.dimensions.map(d => (
                <div key={d.dimension} className="bg-white border border-slate-200 rounded-lg px-4 py-3">
                  <div className="flex items-start sm:items-center gap-3">
                    <span className="flex-1 text-sm font-medium">{d.dimension}</span>
                    {d.insufficient_evidence
                      ? <span className="text-xs font-medium px-2.5 py-1 rounded shrink-0 bg-slate-100 text-slate-600">Not enough evidence</span>
                      : <span className={`text-xs font-medium px-2.5 py-1 rounded shrink-0 ${BAND_COLOR[d.band]}`}>{d.band}</span>}
                  </div>
                  {d.evidence.length > 0 && (
                    <div className="mt-2">
                      <p className="text-xs font-medium text-emerald-700 mb-1">What supported this score</p>
                      <ul className="text-sm text-slate-700 space-y-1">
                        {d.evidence.map((ev, i) => (
                          <li key={i} className="flex gap-2"><span className="text-emerald-600 shrink-0">✓</span>{ev}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                  {d.evidence.length === 0 && d.band === 'Below' && !d.insufficient_evidence && (
                    <p className="mt-2 text-sm text-slate-500 italic">No evidence found for this dimension in what you wrote.</p>
                  )}
                  {d.gap && (
                    <div className="mt-2 bg-amber-50 border border-amber-100 rounded-lg px-3 py-2">
                      <p className="text-xs font-medium text-amber-800 mb-0.5">{d.insufficient_evidence ? 'What to add' : 'To reach the next band'}</p>
                      <p className="text-sm text-amber-900">{d.gap}</p>
                    </div>
                  )}
                </div>
              ))}
            </div>

            {result.recommendations.length > 0 && (
              <div className="bg-slate-900 text-white rounded-xl p-4">
                <p className="text-sm font-medium mb-2">Your action plan for next cycle</p>
                <ul className="text-sm space-y-2">
                  {result.recommendations.map((r, i) => (
                    <li key={i} className="flex gap-2.5">
                      <span className="shrink-0 w-5 h-5 rounded-full bg-white/15 flex items-center justify-center text-xs">{i + 1}</span>
                      {r}
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}
      </main>
    </div>
  )
}
