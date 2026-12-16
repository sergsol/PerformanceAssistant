import type { Requester } from './history'

export const SIZE_BANDS = ['1-10', '11-50', '51-200', '201-1000', '1000+'] as const
export const STAGES = ['startup', 'scale-up', 'enterprise', 'agency', 'public sector', 'other'] as const

export interface CompanyProfile {
  size_band: string | null
  stage: string | null
  team_structure: string | null
  evaluation: string | null
  description: string | null
}

export const getCompany = (req: Requester) => req<CompanyProfile>('/api/me/company')

export const saveCompany = (req: Requester, p: CompanyProfile) =>
  req<CompanyProfile>('/api/me/company', { method: 'PUT', body: JSON.stringify(p) })

export const clearCompany = (req: Requester) => req<void>('/api/me/company', { method: 'DELETE' })
