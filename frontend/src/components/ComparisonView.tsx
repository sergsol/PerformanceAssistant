import type { Change, Comparison } from '../types'

const LABEL: Record<Change, string> = {
  improved: '▲ Improved', declined: '▼ Declined', same: '= Same', new: '+ New', removed: '− Not assessed now',
}
const STYLE: Record<Change, string> = {
  improved: 'bg-emerald-100 text-emerald-800', declined: 'bg-red-100 text-red-800',
  same: 'bg-slate-100 text-slate-700', new: 'bg-indigo-100 text-indigo-800',
  removed: 'bg-slate-100 text-slate-500',
}

export default function ComparisonView({ comparison: c }: { comparison: Comparison }) {
  return (
    <section data-testid="comparison" className="mb-4 bg-white border border-slate-200 rounded-xl p-4">
      <p className="text-sm font-medium mb-1">Compared with your previous result</p>
      <p className="text-sm text-slate-700 mb-3" data-testid="overall-change">
        Overall: {c.overall_previous} → {c.overall_current} ({c.overall_change})
      </p>
      <ul className="space-y-1.5 mb-3">
        {c.dimensions.map((d) => (
          <li key={d.dimension} className="flex items-center gap-3 text-sm" data-change={d.change}>
            <span className="flex-1">{d.dimension}</span>
            <span className="text-slate-500">{d.previous ?? '—'} → {d.current ?? '—'}</span>
            <span className={`text-xs font-medium px-2 py-0.5 rounded ${STYLE[d.change]}`}>{LABEL[d.change]}</span>
          </li>
        ))}
      </ul>
      {c.new_recommendations.length > 0 && (
        <div className="mb-2">
          <p className="text-xs font-medium text-indigo-700 mb-1">New recommendations</p>
          <ul className="text-sm list-disc pl-5 space-y-1">{c.new_recommendations.map((r, i) => <li key={i}>{r}</li>)}</ul>
        </div>
      )}
      {c.dropped_recommendations.length > 0 && (
        <div>
          <p className="text-xs font-medium text-slate-500 mb-1">Earlier recommendations no longer listed</p>
          <ul className="text-sm list-disc pl-5 space-y-1 text-slate-600">{c.dropped_recommendations.map((r, i) => <li key={i}>{r}</li>)}</ul>
        </div>
      )}
    </section>
  )
}
