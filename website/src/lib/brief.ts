import { useQuery, type UseQueryResult } from '@tanstack/react-query'

/**
 * Types mirror the JSON files in website_brief/ 1:1. There is no codegen between the
 * brief and this site: the sync script copies the files into public/brief/ and these
 * interfaces describe exactly what is in them. Every number rendered anywhere in the
 * UI is read from one of these structures.
 */

export interface SystemResult {
  system: string
  total_pause_segments: number
  premature_cutoffs: number
  premature_cutoff_rate: number
  total_turn_ends: number
  correct_turn_fires: number
  turn_recall: number
  median_added_latency_ms: number | null
  p90_added_latency_ms: number | null
  false_barge_in_rate: string
  true_barge_in_recall: string
  notes: string
}

export interface SplitSample {
  clips: number
  sentence_count?: number
  pause_segments?: number
  turn_end_segments?: number
  voice_count: number
  voices: string[]
  origin?: string
}

export interface MetricsBrief {
  description: string
  audit_status: {
    source_document: string
    audit_verdict: string
    barge_in_demo_scenario_status: string
    total_corpus_clips: number
    notes: string
  }
  sample_sizes: {
    synthetic_train_split: SplitSample
    synthetic_val_split: SplitSample
    synthetic_test_split: SplitSample
    real_human_mucs_evaluation: {
      dataset: string
      total_clips: number
      total_frames: number
      origin?: string
    }
  }
  phase5_system_comparison_v2_recommended: {
    description: string
    origin_file?: string
    systems: { B0: SystemResult; B1: SystemResult; VaniSTU: SystemResult }
  }
  phase5_system_comparison_original: {
    description: string
    origin_file?: string
    systems: { B0: SystemResult; B1: SystemResult; VaniSTU: SystemResult }
  }
  real_mucs_results: {
    origin_file?: string
    speech_frame_accuracy: number
    false_turn_end_cut_off_rate: number
    class_frame_percentages: Record<string, number>
  }
  stu_inference_benchmark: {
    origin_file?: string
    device: string
    window_size_frames: number
    batch_size: number
    median_ms: number | null
    mean_ms: number | null
    p95_ms: number | null
    unit: string
  }
  model_architecture: {
    origin_file?: string
    total_parameters: number
    trainable_parameters: number
    layers: {
      name: string
      type: string
      in_feat?: number
      in_features?: number
      out_features?: number
      d_spectral?: number
      d_prosodic?: number
      L?: number
      K?: number
    }[]
  }
  phase3_preregistered_gate_outcome: {
    origin_file?: string
    spec_reference: string
    gates: { metric: string; threshold: string; measured_value: number; outcome: string }[]
    overall_verdict: string
    fallback_in_force: boolean
    fallback_description: string
  }
  pace_controller: {
    origin_file?: string
    wps_ref: number
    sample_count: number
    speed_min: number
    speed_max: number
    unit: string
  }
}

export interface ScenarioTransition {
  time_ms: number
  time_sec: number
  state: string
  action: string
  transcript?: string
  tts_speed?: number
}

export interface Scenario {
  scenario_id: string
  title: string
  description: string
  audio_path?: string
  duration_sec: number
  sample_rate_hz: number
  transcript: string
  expected_behaviour: { b0: string; vanistu: string }
  logged_outcomes: { b0: string; vanistu: string }
  event_timeline: {
    b0_transitions: ScenarioTransition[]
    vanistu_transitions: ScenarioTransition[]
  }
}

export type ScenarioMap = Record<string, Scenario>

export interface TimelineFrame {
  frame_index: number
  time_sec: number
  time_ms: number
  p_speech: number
  p_nonspeech: number
  p_pause: number
  p_end: number
  state: string
  action: string
}

export interface ProbabilityTimeline {
  scenario_id: string
  description: string
  log_path?: string
  sampling_rate_hz: number
  hop_length_ms: number
  total_frames: number
  duration_sec: number
  classes: Record<string, string>
  timeline: TimelineFrame[]
}

export interface CaptionItem {
  id: string
  heading: string
  origin?: string | null
  title: string | null
  caption: string | null
}

export interface CaptionsFile {
  items: CaptionItem[]
}

export interface LimitationItem {
  id: string
  title: string
  bullets: { label: string; text: string }[]
}

export interface LimitationsFile {
  origin?: string
  items: LimitationItem[]
}

export interface CopyEntry {
  key: string
  text: string
  origin?: string
  verify?: string
}

export interface CopyFile {
  branch_name?: string
  entries: CopyEntry[]
}

export interface SourcesFile {
  repository: string
  branch: string
  generated_by: string
  generated_at_utc: string
  files_read: string[]
  missing_files: { path: string; status: string; used_for: string | null; note?: string }[]
  missing_scenarios: { scenario_id: string; status: string; referenced_by: string; note: string }[]
  audio: { scenario_id: string; filename: string; status: string; duration_sec: number }[]
  provenance_checks_passed: number
  restricted_excluded: string[]
}

export const GITHUB_URL = 'https://github.com/ASHMEET555/gnani-ai-hackathon'
export const SOURCE_BRANCH_URL = `${GITHUB_URL}/tree/freeze-for-website`

async function loadJson<T>(filePath: string): Promise<T> {
  const response = await fetch(`/brief/${filePath}`)
  if (!response.ok) {
    throw new Error(`Could not read /brief/${filePath} (HTTP ${response.status}). Run "npm run sync-brief".`)
  }
  return (await response.json()) as T
}

export function useBrief<T>(filePath: string): UseQueryResult<T, Error> {
  return useQuery({
    queryKey: ['brief', filePath],
    queryFn: () => loadJson<T>(filePath),
    staleTime: Infinity,
  })
}

/** Verbatim prose, keyed by a stable name, each entry naming the brief file it came from. */
export function copyText(copy: CopyFile | undefined, key: string): string {
  const entry = copy?.entries.find((item) => item.key === key)
  return entry?.text ?? 'not available'
}

export function copySource(copy: CopyFile | undefined, key: string): string {
  const entry = copy?.entries.find((item) => item.key === key)
  return (entry as any)?.source ?? entry?.origin ?? 'not available'
}
