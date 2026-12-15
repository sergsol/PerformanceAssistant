export interface AssessInput {
  self_report: string
  scorecard_role: string
  company?: string | null
  tech_context?: string | null
  previous_result?: AssessResult | null
}

export interface DimensionScore {
  dimension: string
  band: 'Below' | 'Meets' | 'Exceeds'
  evidence: string[]
  gap: string | null
  insufficient_evidence?: boolean
}

export interface AssessResult {
  overall_band: 'Below' | 'Meets' | 'Exceeds'
  overall_summary: string
  trending: string | null
  dimensions: DimensionScore[]
  recommendations: string[]
  evidence_level?: 'low' | 'adequate'
  evidence_note?: string | null
  input_words?: number | null
  input_too_short?: boolean
}

export type Change = 'improved' | 'declined' | 'same' | 'new' | 'removed'

export interface DimensionChange {
  dimension: string
  previous: DimensionScore['band'] | null
  current: DimensionScore['band'] | null
  change: Change
}

export interface Comparison {
  overall_previous: AssessResult['overall_band']
  overall_current: AssessResult['overall_band']
  overall_change: 'improved' | 'declined' | 'same'
  dimensions: DimensionChange[]
  new_recommendations: string[]
  dropped_recommendations: string[]
}

export interface AssessResponse extends AssessResult {
  comparison?: Comparison | null
}

export interface ExportEnvelope {
  schema_version: number
  exported_at: string
  scorecard_role: string | null
  result: AssessResult
}
