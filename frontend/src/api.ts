import { useEffect, useState } from 'react'

export const FEATURES = ['N', 'P', 'K', 'temperature', 'humidity', 'ph', 'rainfall'] as const
export type Feature = (typeof FEATURES)[number]
export type ZoneId = 'northern' | 'central' | 'southern'

export interface Inputs extends Record<Feature, number> {
  zone: ZoneId | null
  landscape: 'plains' | 'plateau' | null
  district: string | null
  season: 'kharif' | 'rabi' | 'summer' | null
  irrigation: 'rainfed' | 'limited' | 'assured' | null
}

export interface Limits { optimal: [number, number]; absolute: [number, number] }
export interface Profile {
  name: string
  scientific_name: string
  ecocrop_url: string
  temperature_c: Limits
  annual_rainfall_mm: Limits
  ph: Limits
  drainage: string | null
  soil_depth: string | null
  drought_sensitivity: string | null
  drought_sensitive_period: string | null
}
export interface Comparison {
  feature: Feature; name: string; value: number; p05: number; median: number; p95: number
  position: 'below' | 'within' | 'above'
}
export interface Candidate {
  rank: number; crop: string; name: string; probability: number; weak: boolean
  feature_comparison: Comparison[]; profile: Profile
}
export interface Source { id: string; title: string; publisher: string; url: string }
export interface Advisory {
  rule_id: string; rule_version: string; category: string; scope: 'field' | 'crop'; crop: string | null
  title: string; guidance: string; triggered_by: Record<string, string>; sources: Source[]
}
export interface Recommendation {
  generated_at: string
  inputs: Inputs
  candidates: Candidate[]
  warnings: { code: string; feature: string | null; message: string }[]
  reliability: string
  explanation: {
    method: string
    effects: { feature: Feature; name: string; value: number; replaced_with: number; probability_change: number }[]
  }
  sensitivity: { method: string; same_first_crop: number; same_three_crops: number }
  advisories: Advisory[]
  advisory_note: string
  model: { model_version: string; algorithm: string; calibration: string; trained_at: string }
  rules_version: string
  attribution: string[]
  disclaimer: string
}

export interface FeatureMeta {
  name: Feature; label: string; unit: string; median: number
  train_min: number; train_max: number; accept_min: number; accept_max: number
}
export interface Metadata {
  features: FeatureMeta[]
  crops: { id: string; name: string }[]
  constraints: string
  disclaimer: string
  model: {
    model_version: string; algorithm: string; parameters: Record<string, unknown>; calibration: string
    trained_at: string; scikit_learn_version: string
    dataset: { file: string; sha256: string; rows: number }
    split: { method: string; test_size: number; seed: number; train_rows: number; test_rows: number }
  }
}

export interface CvStat { mean: number; std: number; folds: number[] }
export interface ModelResult {
  parameters: Record<string, unknown>
  cv: Record<'f1_macro' | 'accuracy' | 'log_loss' | 'top3', CvStat>
  seconds: { fit_best_model: number; full_search: number; configurations: number }
  test: {
    accuracy: number; f1_macro: number; f1_weighted: number; precision_macro: number; recall_macro: number
    top3_accuracy: number; log_loss: number; errors: number
    per_class: Record<string, { precision: number; recall: number; 'f1-score': number; support: number }>
    confusion_matrix: number[][]
    calibration: {
      expected_calibration_error: number
      bins: { bin: string; count: number; mean_probability: number; observed_accuracy: number }[]
    }
    latency_ms: { median: number; p95: number; calls: number }
  }
}
export interface Metrics {
  model_version: string
  selected: string
  classes: string[]
  split: Metadata['model']['split']
  selection: { procedure: string; folds: number; shortlist: string[]; calibration: { method: string } }
  models: Record<string, ModelResult>
  permutation_importance: { feature: Feature; mean: number; std: number }[]
  noise_robustness: { noise_in_std: number; accuracy: number }[]
}

export interface DatasetSummary {
  file: string; sha256: string; rows: number; crops: number; balanced: boolean
  rows_per_crop: Record<string, number>
  missing_values: number; duplicate_rows: number
  near_duplicates: { definition: string; rows: number }
  nearest_neighbour_same_crop_share: number
  features: Record<Feature, {
    min: number; max: number; mean: number; std: number; median: number; skew: number; iqr_outliers: number
    between_crop_variance_share: number; histogram: { from: number; to: number; count: number }[]
  }>
  correlation: Record<Feature, Record<Feature, number>>
  ranges_by_crop: Record<string, Record<Feature, [number, number, number]>>
  limitations: string[]
  handling: string
  provenance: {
    datasets: Record<string, {
      url: string; license: string; obtained: string; files: Record<string, { rows: number; sha256: string }>
    }>
    comparison: { byte_identical: boolean; rows_only_in_kaggle_copy: number }
  }
}
export interface History {
  yield: { scope: string; years: [number, number]; definition: string; unit: string
    crops: Record<string, { year: number; yield: number }[]> }
  rainfall: { scope: string; years: [number, number]; annual_mean_mm: number; annual_sd_mm: number
    monthly_mean_mm: { month: string; mm: number }[]; annual_mm: { year: number; mm: number }[] }
}
export interface Zone {
  id: ZoneId; name: string; districts: string[]
  annual_rainfall_mm: { mean: number; range: [number, number] }
  southwest_monsoon_share_pct: number; annual_mean_temperature_c: [number, number]
  soils: string; horticultural_crops_listed: string[]
}
export interface Regions {
  zones: Zone[]; notes: string[]; source: Source; sources: Source[]; rules_version: string
  rules: { id: string; version: string; category: string; scope: string; title: string; guidance: string
    when: Record<string, (string | null)[]>; sources: string[] }[]
}

export class ApiError extends Error {
  problems: { field: string; message: string }[]
  constructor(message: string, problems: { field: string; message: string }[] = []) {
    super(message)
    this.problems = problems
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(`/api/v1${path}`, init)
  } catch {
    throw new ApiError('The API is not reachable. Start the backend and try again.')
  }
  const body = await response.json().catch(() => null)
  if (response.ok) return body as T
  if (Array.isArray(body?.detail)) {
    throw new ApiError(
      'No recommendation was made. Check the values below.',
      body.detail.map((d: { loc: string[]; msg: string }) => ({ field: String(d.loc.at(-1)), message: d.msg })),
    )
  }
  throw new ApiError(body?.detail ?? `The API returned an error (${response.status}). Is the backend running?`)
}

export const recommend = (inputs: Inputs) =>
  request<Recommendation>('/recommend', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(inputs),
  })

/** Fetch a read-only endpoint once per component. These never change while the server runs. */
export function useApi<T>(path: '/metadata' | '/models/metrics' | '/datasets/summary' | '/datasets/history' | '/regions') {
  const [state, setState] = useState<{ data?: T; error?: string }>({})
  useEffect(() => {
    let live = true
    request<T>(path).then(
      (data) => live && setState({ data }),
      (error: Error) => live && setState({ error: error.message }),
    )
    return () => { live = false }
  }, [path])
  return state
}

export const percent = (v: number, digits = 1) => `${(v * 100).toFixed(digits)}%`
export const titleCase = (s: string) => s.charAt(0).toUpperCase() + s.slice(1)
