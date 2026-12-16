import { apiFetch } from './client'
import type { Requester } from './history'

export interface ReminderSettings {
  enabled: boolean
  cadence: 'monthly' | 'quarterly' | null
  review_months: number[] | null
  assumed_review_quarter: number
}

export const getReminders = (req: Requester) => req<ReminderSettings>('/api/me/reminders')
export const saveReminders = (
  req: Requester,
  body: { enabled: boolean; cadence?: 'monthly' | 'quarterly'; review_months?: number[] | null },
) => req<ReminderSettings>('/api/me/reminders', { method: 'PUT', body: JSON.stringify(body) })

// No sign-in: the signed token from the mail is the proof.
export const unsubscribe = (token: string) =>
  apiFetch<{ status: string }>(`/api/reminders/unsubscribe?t=${encodeURIComponent(token)}`, { method: 'POST' })
