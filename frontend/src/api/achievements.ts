import { API_BASE } from './client'
import type { Requester } from './history'

export interface Achievement {
  id: string
  occurred_on: string
  text: string
  dimension: string | null
  impact_what: string | null
  impact_before: string | null
  impact_after: string | null
  has_impact: boolean
  created_at: string
}

export type AchievementInput = Pick<
  Achievement, 'text' | 'dimension' | 'impact_what' | 'impact_before' | 'impact_after'
> & { occurred_on?: string | null }

export interface AchievementsState { consented: boolean; prompt_due: boolean }

const BASE = '/api/me/achievements'

export const getState = (req: Requester) => req<AchievementsState>(`${BASE}/state`)
export const consent = (req: Requester) => req<AchievementsState>(`${BASE}/consent`, { method: 'POST' })
export const dismissPrompt = (req: Requester) => req<void>(`${BASE}/prompt/dismiss`, { method: 'POST' })
export const listEntries = (req: Requester, dateFrom?: string) =>
  req<Achievement[]>(dateFrom ? `${BASE}?date_from=${dateFrom}` : BASE)
export const addEntry = (req: Requester, e: AchievementInput) =>
  req<Achievement>(BASE, { method: 'POST', body: JSON.stringify(e) })
export const updateEntry = (req: Requester, id: string, e: AchievementInput) =>
  req<Achievement>(`${BASE}/${id}`, { method: 'PUT', body: JSON.stringify(e) })
export const deleteEntry = (req: Requester, id: string) => req<void>(`${BASE}/${id}`, { method: 'DELETE' })

export async function getDimensions(role: string): Promise<string[]> {
  const res = await fetch(`${API_BASE}/api/scorecards/${role}/dimensions`)
  return res.ok ? res.json() : []
}

/** Text for the self-assessment field: the entry and, if given, its measurable effect. */
export function entryAsText(e: Achievement): string {
  const effect = [e.impact_what, e.impact_before && e.impact_after ? `${e.impact_before} → ${e.impact_after}` : e.impact_before || e.impact_after]
    .filter(Boolean).join(': ')
  return `${e.text}${effect ? ` (${effect})` : ''}`
}

export const PROMPT_QUESTIONS = [
  'What was the problem or the goal?',
  'What did you do about it?',
  'What changed, in numbers or in how the team works?',
  'Who benefited?',
  'How do you know?',
]

export const REWRITES: { activity: string; outcome: string }[] = [
  { activity: 'Wrote test cases for checkout', outcome: 'Cut checkout regression from 2 days to 3 hours by automating the top 40 risk cases' },
  { activity: 'Fixed flaky tests', outcome: 'Reduced flaky failures from 12% to 2%, so releases stopped waiting for manual re-runs' },
  { activity: 'Reported bugs', outcome: 'Found a payment rounding defect before release, avoiding an estimated 300 wrong invoices' },
]
