import type { AssessResult } from '../types'

export interface SavedAssessment {
  id: string
  taken_at: string
  scorecard_role: string
  overall_band: AssessResult['overall_band']
  label: string | null
  source: string
  created_at: string
  result: AssessResult
}

export type Requester = <T>(path: string, init?: RequestInit) => Promise<T>

export const listHistory = (req: Requester, limit = 200) =>
  req<SavedAssessment[]>(`/api/me/assessments?limit=${limit}`)

export const saveToHistory = (req: Requester, result: AssessResult, scorecardRole: string) =>
  req<SavedAssessment>('/api/me/assessments', {
    method: 'POST',
    body: JSON.stringify({ result: pickStable(result), scorecard_role: scorecardRole }),
  })

export const deleteFromHistory = (req: Requester, id: string) =>
  req<void>(`/api/me/assessments/${id}`, { method: 'DELETE' })

// Only the stable result fields are sent (no comparison and no other transient data).
export function pickStable(r: AssessResult): AssessResult {
  const { overall_band, overall_summary, trending, dimensions, recommendations } = r
  return { overall_band, overall_summary, trending, dimensions, recommendations }
}

// An unsaved result waits in this browser while the user signs in (kept at most one hour).
const DRAFT_KEY = 'pa_draft'
const DRAFT_TTL_MS = 60 * 60 * 1000
export interface Draft { result: AssessResult; scorecard_role: string; saved_at: number }

export function storeDraft(result: AssessResult, scorecardRole: string): void {
  const d: Draft = { result: pickStable(result), scorecard_role: scorecardRole, saved_at: Date.now() }
  localStorage.setItem(DRAFT_KEY, JSON.stringify(d))
}
export function readDraft(): Draft | null {
  try {
    const d = JSON.parse(localStorage.getItem(DRAFT_KEY) ?? 'null') as Draft | null
    if (d && Date.now() - d.saved_at < DRAFT_TTL_MS) return d
  } catch { /* fall through */ }
  clearDraft()
  return null
}
export const clearDraft = () => localStorage.removeItem(DRAFT_KEY)
