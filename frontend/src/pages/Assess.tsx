import { useState, FormEvent } from 'react'
import { Link, Navigate } from 'react-router-dom'
import Nav from '../components/Nav'
import { assess } from '../api/assess'
import { ApiError } from '../api/client'
import { useSelection } from '../context/SelectionContext'
import { findRole } from '../data/roles'
import { tipsFor } from '../data/tips'
import { useI18n, type MessageKey } from '../i18n'
import type { AssessResult } from '../types'

const BAND_COLOR: Record<string, string> = {
  Below: 'bg-red-100 text-red-800',
  Meets: 'bg-emerald-100 text-emerald-800',
  Exceeds: 'bg-indigo-100 text-indigo-800',
}

export default function Assess() {
  const [text, setText] = useState('')
  const [result, setResult] = useState<AssessResult | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [showTips, setShowTips] = useState(false)
  const { selection } = useSelection()
  const { t, tNode, lang, levelTitle } = useI18n()

  // Nothing chosen yet (e.g. deep link): start at the role selector.
  const role = selection ? findRole(selection.scorecardKey) : null
  if (!selection || !role) return <Navigate to="/" replace />

  const tips = tipsFor(selection.scorecardKey)
  const bandLabel = (b: string) => (b in BAND_COLOR ? t(`band.${b}` as MessageKey) : b)

  async function handleSubmit(e: FormEvent) {
    e.preventDefault()
    setLoading(true); setError(''); setResult(null)
    try {
      const r = await assess({
        self_report: text,
        scorecard_role: selection!.scorecardKey,
        company: selection!.company || null,
        tech_context: selection!.techContext || null,
        language: lang,
      })
      setResult(r)
    } catch (err) {
      if (err instanceof ApiError) {
        // Known cases are localized; other server messages are shown as sent.
        setError(err.status === 0 ? t('error.network') : err.status === 429 ? t('error.rateLimit') : err.message)
      } else {
        setError(t('error.generic'))
      }
    } finally { setLoading(false) }
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <Nav />
      <main className="max-w-3xl mx-auto px-4 py-6">
        <h1 className="text-xl font-medium mb-1">{t('assess.title')}</h1>
        <p className="text-sm text-slate-600 mb-4">
          {tNode('assess.assessedAgainst', { title: <span className="font-medium">{levelTitle(role.level.key, role.level.title)}</span> })}
        </p>
        {tips.length > 0 && (
          <div className="mb-4">
            <button onClick={() => setShowTips(!showTips)}
              className="flex items-center gap-2 text-sm text-slate-600 hover:text-slate-900">
              <span>{showTips ? '▾' : '▸'}</span>
              {t('assess.tips.toggle')}
            </button>
            {showTips && (
              <>
              {lang !== 'en' && <p className="mt-2 text-xs text-slate-500">{t('assess.tips.englishNote')}</p>}
              <div className="mt-3 grid grid-cols-1 sm:grid-cols-2 gap-3">
                {tips.map((tip, i) => (
                  <div key={i} className="rounded-lg border border-slate-200 overflow-hidden text-sm">
                    <div className="bg-red-50 px-3 py-2 text-red-800">
                      <span className="font-medium">{t('assess.tips.instead')}</span> {tip.weak}
                    </div>
                    <div className="bg-emerald-50 px-3 py-2 text-emerald-800">
                      <span className="font-medium">{t('assess.tips.write')}</span> {tip.strong}
                    </div>
                  </div>
                ))}
              </div>
              </>
            )}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-3">
          <textarea
            name="self_report"
            value={text}
            onChange={e => setText(e.target.value)}
            rows={8}
            required
            placeholder={t('assess.placeholder')}
            className="w-full border border-slate-300 rounded-lg px-3 py-3 text-base bg-white resize-y"
          />
          <button disabled={loading || !text.trim()}
            className="w-full sm:w-auto bg-slate-900 text-white rounded-lg px-6 py-3 text-base font-medium disabled:opacity-60">
            {loading ? t('assess.submitting') : t('assess.submit')}
          </button>
        </form>
        <p className="text-xs text-slate-500 mt-2">
          {t('assess.privacy')}{' '}
          <Link to="/privacy" className="underline">{t('privacy.link')}</Link>
        </p>

        {error && <p className="mt-4 text-sm text-red-600 bg-red-50 border border-red-200 rounded-lg px-3 py-2">{error}</p>}

        {result && (
          <div className="mt-6">
            <div className={`rounded-xl p-4 mb-4 ${result.trending ? 'bg-amber-50 border border-amber-200' : 'bg-white border border-slate-200'}`}>
              <p className="text-sm text-slate-600">{t('assess.verdict')}</p>
              <p className="text-2xl font-medium">
                {bandLabel(result.overall_band)}{result.trending && ` — ${t('assess.trending', { band: bandLabel(result.trending) })}`}
              </p>
              <p className="text-sm text-slate-700 mt-2">{result.overall_summary}</p>
            </div>

            <p className="text-sm text-slate-600 mb-2">{t('assess.byDimension')}</p>
            <div className="space-y-2 mb-4">
              {result.dimensions.map(d => (
                <div key={d.dimension} className="bg-white border border-slate-200 rounded-lg px-4 py-3">
                  <div className="flex items-start sm:items-center gap-3">
                    <span className="flex-1 text-sm font-medium">{d.dimension}</span>
                    <span className={`text-xs font-medium px-2.5 py-1 rounded shrink-0 ${BAND_COLOR[d.band]}`}>{bandLabel(d.band)}</span>
                  </div>
                  {d.evidence.length > 0 && (
                    <div className="mt-2">
                      <p className="text-xs font-medium text-emerald-700 mb-1">{t('assess.evidence')}</p>
                      <ul className="text-sm text-slate-700 space-y-1">
                        {d.evidence.map((ev, i) => (
                          <li key={i} className="flex gap-2"><span className="text-emerald-600 shrink-0">✓</span>{ev}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                  {d.evidence.length === 0 && d.band === 'Below' && (
                    <p className="mt-2 text-sm text-slate-500 italic">{t('assess.noEvidence')}</p>
                  )}
                  {d.gap && (
                    <div className="mt-2 bg-amber-50 border border-amber-100 rounded-lg px-3 py-2">
                      <p className="text-xs font-medium text-amber-800 mb-0.5">{t('assess.nextBand')}</p>
                      <p className="text-sm text-amber-900">{d.gap}</p>
                    </div>
                  )}
                </div>
              ))}
            </div>

            {result.recommendations.length > 0 && (
              <div className="bg-slate-900 text-white rounded-xl p-4">
                <p className="text-sm font-medium mb-2">{t('assess.actionPlan')}</p>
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
