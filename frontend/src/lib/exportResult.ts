import type { AssessResult, ExportEnvelope } from '../types'

export const EXPORT_SCHEMA_VERSION = 1
const MAX_FILE_BYTES = 200_000
const BANDS = ['Below', 'Meets', 'Exceeds']

export function buildEnvelope(result: AssessResult, scorecardRole: string | null): ExportEnvelope {
  // Drop `comparison` etc.: only the stable AssessResult fields are exported.
  const { overall_band, overall_summary, trending, dimensions, recommendations } = result
  return {
    schema_version: EXPORT_SCHEMA_VERSION,
    exported_at: new Date().toISOString(),
    scorecard_role: scorecardRole,
    result: { overall_band, overall_summary, trending, dimensions, recommendations },
  }
}

export function downloadResult(result: AssessResult, scorecardRole: string | null): void {
  const blob = new Blob([JSON.stringify(buildEnvelope(result, scorecardRole), null, 2)], {
    type: 'application/json',
  })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `performance-assessment-${new Date().toISOString().slice(0, 10)}.json`
  a.click()
  URL.revokeObjectURL(url)
}

/** Parse an uploaded export (or a bare result). Throws Error with a user-facing message. */
export async function readPreviousResult(file: File): Promise<AssessResult> {
  if (file.size > MAX_FILE_BYTES) throw new Error('File is too large to be an exported result.')
  let data: unknown
  try {
    data = JSON.parse(await file.text())
  } catch {
    throw new Error('This is not a valid JSON export.')
  }
  const root = data as { result?: unknown } | null
  const r = (root && typeof root === 'object' && 'result' in root ? root.result : data) as
    | Partial<AssessResult>
    | null
  if (
    !r || typeof r !== 'object' ||
    !BANDS.includes(String(r.overall_band)) ||
    typeof r.overall_summary !== 'string' ||
    !Array.isArray(r.dimensions) ||
    !r.dimensions.every((d) => d && typeof d.dimension === 'string' && BANDS.includes(d.band))
  ) {
    throw new Error('This file is not an export from this app.')
  }
  return {
    overall_band: r.overall_band!,
    overall_summary: r.overall_summary,
    trending: r.trending ?? null,
    dimensions: r.dimensions.map((d) => ({
      dimension: d.dimension, band: d.band,
      evidence: Array.isArray(d.evidence) ? d.evidence.map(String) : [],
      gap: d.gap ?? null,
    })),
    recommendations: Array.isArray(r.recommendations) ? r.recommendations.map(String) : [],
  }
}
