export type Cell = string | number | null
export type Column = { name: string; type: string; nullable: boolean; primary_key: boolean }
export type Relationship = { table: string; from: string; to: string }
export type TableMeta = { description: string; columns: Column[]; relationships: Relationship[]; indexes: string[] }
export type Snapshot = {
  id: string; label: string; version: string; sha256: string
  tables: Record<string, TableMeta>; glossary: Record<string, string>
}
export type Result = {
  columns: string[]; types: string[][]; rows: Cell[][]; truncated: boolean; elapsed_ms: number; executed_sql: string
}
export type Chart = { kind: 'table' } | { kind: 'kpi'; y: number } |
  { kind: 'line' | 'bar' | 'scatter'; x: number; y: number }
export type RecordSummary = {
  id: string; question: string; dataset: string; status: string; created: string; saved: boolean; parent: string | null
}
export type Attempt = {
  number: number; candidate?: { sql: string; assumptions?: string; intent?: Record<string, string> }
  error?: { code: string; message: string }; validated?: boolean; executed?: boolean; usage?: Record<string, number>
}
export type Evidence = RecordSummary & {
  result?: Result; report?: { row_count: number; truncated: boolean; chart: Chart;
    facts: { column: string; index: number; min: number; max: number }[] }
  snapshot?: string; model?: string; options?: Record<string, unknown>; prompt_version?: string; provider?: string
  retrieval?: { method: string; tables: string[]; context: string; glossary: Record<string, string> }
  attempts?: Attempt[]; message?: string; elapsed_ms?: number
  traces?: { stage: string; status: string; elapsed_ms: number; code?: string }[]
}
export type Score = {
  suite: string; model: string; policy: string; run: string; cases: number; execution_correct: number; query_cases: number
  retrieval_version: string
  first_correct: number; execution_success: number; first_valid: number; corrected: number; correction_cases: number
  unsafe_rejected: number; unsafe_cases: number; clarified: number; ambiguous_cases: number; false_rejects: number
  latency_median_ms: number; generation_median_ms: number | null; provider_errors: number
  latency_max_ms: number; by_schema: Record<string, { correct: number; queries: number }>
  observed_statuses: Record<string, number>
}
export type Evaluation = {
  summary: Score[]
  repairs: { variant: string; model: string; dataset: string; correct: boolean; evidence: Evidence }[]
  retrieval: { case: string; variant: string; required: string[]; lexical: string[]; hybrid: string[] }[]
  cases: { suite: string; run: string; model: string; policy: string; case: string; dataset: string;
    correct: boolean; expected: Result | null; expected_status: string; reference_sql: string | null;
    config: Record<string, unknown>; evidence: Evidence }[]
}
export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch('/api' + path, init)
  if (!response.ok) {
    const data = await response.json().catch(() => ({}))
    throw new Error(typeof data.detail === 'string' ? data.detail : 'The local API could not complete this request.')
  }
  return response.json()
}
export function post<T>(path: string, body?: unknown): Promise<T> {
  return api(path, { method: 'POST', ...(body === undefined ? {} : {
    headers: { 'content-type': 'application/json' }, body: JSON.stringify(body),
  }) })
}
