import { request } from './client'

export type GradeCounts = Record<string, number>

export type EvidenceItem = {
  type?: string
  ref?: string
  summary?: string
  [key: string]: unknown
}

export type SourceView = {
  id: number
  code: string
  kind: 'machine' | 'human'
  status: string
  level: string | null
  raw_level: string | null
  score?: number | string | null
  actor?: string | null
  signed_at?: string | null
  opinion?: string
  basis?: string[]
  evidence?: EvidenceItem[]
  withdraw_reason?: string | null
  withdrawn_at?: string | null
  withdrawn_by?: string | null
  missing_materials?: string[]
  audit_trail?: AuditEvent[]
}

export type AuditEvent = {
  id?: string
  at?: string
  action?: string
  from_status?: string
  to_status?: string
  actor?: string
  remark?: string
  detail?: Record<string, unknown>
}

export type ReferenceView = {
  reference_id: string
  dispute_id: string
  clause_no: string
  clause_name: string
  machine_source_id?: number
  machine_source_code?: string
  machine_level?: string
  machine_score?: number
  human_source_id?: number
  human_source_code?: string
  human_level?: string | null
  human_status?: string
  adopted?: boolean
  missing?: boolean
  missing_reason?: string
  missing_handling?: string
  required_evidence?: string[]
  final_level: string | null
  grade_source: string
  included_in_stats: boolean
  resolution_status: string
  conflict_code?: string | null
  conflict_message?: string | null
  effective_missing_handling?: string
  current_machine_level?: string | null
  current_human_level?: string | null
  human_effective?: boolean
  machine?: SourceView | null
  human?: SourceView | null
}

export type Statistics = {
  included_count: number
  excluded_count: number
  grade_counts: GradeCounts
  source_counts: Record<string, number>
  raw_machine_grade_counts: GradeCounts
  included_items: Array<Record<string, string | number | null>>
  excluded_items: Array<Record<string, string | number | null>>
}

export type Citation = {
  reference_id: string
  dispute_id: string
  clause_no: string
  clause_name: string
  included_in_stats: boolean
  final_level: string | null
  grade_source: string
  machine_source: {
    source_id?: number
    source_code?: string
    level_at_issuance: string | null
    raw_level?: string | null
    score?: number | string | null
    status_at_issuance?: string
  }
  human_signature: {
    review_id?: number
    review_code?: string
    conclusion: string | null
    status_at_issuance?: string
    signer?: string
    signed_at?: string
    signature?: string
    evidence?: EvidenceItem[]
  } | null
  exclusion?: {
    reason?: string
    handling?: string
    conflict_code?: string | null
  } | null
}

export type Snapshot = {
  version_no: number
  version: string
  issued_at: string
  actor: string
  remark?: string
  report_id: number
  report_no: string
  contract_no: string
  report_type?: string
  statistics: Statistics
  items: ReferenceView[]
  citations: Citation[]
  missing_items: Statistics['excluded_items']
  audit_event_id?: string
}

export type ReportCase = {
  id: number
  报告编号: string
  合同编号: string
  合同名称?: string
  status: string
  pending?: boolean
  负责人?: string
  编制人?: string
  附注?: string
  缺项处理规则?: string
  reference_count: number
  included_count: number
  excluded_count: number
  grade_counts: GradeCounts
  source_counts: Record<string, number>
  raw_machine_grade_counts: GradeCounts
  conflict_count: number
  conflict_codes: string[]
  current_version?: string
  issued_at?: string
  items: ReferenceView[]
  statistics: Statistics
  versions: Snapshot[]
}

export type ChecklistItem = {
  report_id: number
  report_no: string
  report_status: string
  reference_id: string
  dispute_id: string
  clause_no: string
  clause_name: string
  confirmation_type: string
  review_id?: number
  review_code?: string
  conclusion?: string | null
  actor?: string
  signed_at?: string
  counted_in_pending_stats: boolean
}

export type UnresolvedItem = {
  report_id: number
  report_no: string
  report_status: string
  reference_id: string
  dispute_id: string
  clause_no: string
  clause_name: string
  reason?: string
  handling?: string
  counted_in_stats: boolean
}

export type Worklist = {
  items: ReportCase[]
  checklist: ChecklistItem[]
  unresolved_items: UnresolvedItem[]
  conflicts: Array<Record<string, string | number>>
  stats: {
    pending_report_count: number
    blocked_report_count: number
    draft_report_count: number
    issued_report_count: number
    issued_version_count: number
    effective_human_opinion_count: number
    unresolved_dispute_count: number
    preview: Statistics
    issued_latest: Statistics
    issued_all_versions: Statistics
  }
}

export type ReportDetail = {
  id: number
  report: ReportCase & { audit_trail?: AuditEvent[]; reference_history?: unknown[]; conflicts?: unknown[] }
  items: ReferenceView[]
  statistics: Statistics
  versions: Snapshot[]
  conflicts: unknown[]
}

export type ActionResult = {
  ok: boolean
  message: string
  entry?: Record<string, unknown> | null
}

export type IssuanceResult = {
  ok: boolean
  message: string
  conflict_code?: string
  blockers?: Array<Record<string, unknown>>
  next_action?: { type: string; label: string; reference_id?: string; clause_no?: string }
  report?: Record<string, unknown>
  snapshot?: Snapshot
  statistics?: Statistics
}

async function readJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await request(path, init)
  if (!response.ok) {
    throw new Error(`接口返回 ${response.status}，操作未完成`)
  }
  return (await response.json()) as T
}

function postJson<T>(path: string, body: unknown): Promise<T> {
  return readJson<T>(path, { method: 'POST', body: JSON.stringify(body) })
}

export const issuanceApi = {
  worklist(): Promise<Worklist> {
    return readJson<Worklist>('/api/report-issuance/worklist')
  },
  detail(reportId: number): Promise<ReportDetail> {
    return readJson<ReportDetail>(`/api/report-issuance/reports/${reportId}`)
  },
  snapshot(reportId: number, versionNo: number): Promise<{ report: unknown; snapshot: Snapshot }> {
    return readJson(`/api/report-issuance/reports/${reportId}/versions/${versionNo}`)
  },
  issue(reportId: number, payload: { actor?: string; remark?: string }): Promise<IssuanceResult> {
    return postJson(`/api/report-issuance/reports/${reportId}/issue`, payload)
  },
  withdrawReview(
    reviewId: number,
    payload: { reason: string; evidence?: string[]; actor?: string; remark?: string },
  ): Promise<ActionResult> {
    return postJson(`/api/report-issuance/reviews/${reviewId}/withdraw`, payload)
  },
  createFollowup(payload: {
    values: Record<string, unknown>
    evidence?: string[]
    actor?: string
    confirm?: boolean
  }): Promise<ActionResult> {
    return postJson('/api/report-issuance/reviews/follow-up', payload)
  },
  adoptReview(
    reportId: number,
    payload: { reference_id: string; review_id: number; actor?: string; remark?: string },
  ): Promise<IssuanceResult> {
    return postJson(`/api/report-issuance/reports/${reportId}/adopt-review`, payload)
  },
}
