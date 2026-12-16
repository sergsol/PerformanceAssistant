import type { Requester } from './history'

export interface GoalView {
  id: string
  dimension: string
  text: string
  status: 'open' | 'done'
  created_at: string
  progress_entries: number
  period: 'month' | 'quarter' | null
  due_on: string | null
}
export interface EntryBrief { id: string; occurred_on: string; text: string; has_impact: boolean }
export interface DimensionView {
  name: string
  current_band: string | null
  target_expectation: string
  evidence_missing: boolean
  entries_90d: number
  entries_without_impact_90d: number
  entries: EntryBrief[]
  goals: GoalView[]
}
export interface GrowthView {
  target_role: string | null
  target_title: string | null
  assessment_date: string | null
  consented: boolean
  dimensions: DimensionView[]
}

const BASE = '/api/me/growth'

export const getGrowth = (req: Requester) => req<GrowthView>(BASE)
export const setTarget = (req: Requester, target_role: string | null) =>
  req<GrowthView>(`${BASE}/target`, { method: 'PUT', body: JSON.stringify({ target_role }) })
export const addGoal = (req: Requester, dimension: string, text: string, period: 'month' | 'quarter' = 'month') =>
  req<GoalView>(`${BASE}/goals`, { method: 'POST', body: JSON.stringify({ dimension, text, period }) })
export const setGoalStatus = (req: Requester, id: string, status: 'open' | 'done') =>
  req<GoalView>(`${BASE}/goals/${id}`, { method: 'PATCH', body: JSON.stringify({ status }) })
export const deleteGoal = (req: Requester, id: string) => req<void>(`${BASE}/goals/${id}`, { method: 'DELETE' })
export const suggestSteps = (req: Requester, dimension: string, entry_ids: string[]) =>
  req<{ steps: string[] }>(`${BASE}/suggestions`, {
    method: 'POST', body: JSON.stringify({ dimension, entry_ids }),
  })
