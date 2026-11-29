// Types mirror the Video Investigator HTTP contract. All floats are seconds.
export type HealthState = "warming" | "ready" | "error";
export interface HealthStep { name: string; done: boolean }
export interface Health {
  state: HealthState;
  steps: HealthStep[];
  eta_s: number | null;
  default_variant: string;
  modal_upload_enabled: boolean;
  upload_mode?: UploadMode;
  message: string | null;
}

export type UploadMode = "off" | "modal" | "local";
export interface UploadJob {
  job_id: string;
  state: "queued" | "running" | "ready" | "failed";
  progress: number;
  message: string | null;
  video: VideoInfo | null;
}

export interface VideoInfo {
  id: string;
  title: string;
  duration_s: number;
  has_speech: boolean;
  has_frames: boolean;
  has_captions: boolean;
  speech_status: string;
  playback_url: string | null;
  poster_url: string | null;
  note: string | null;
  example_questions: string[];
}

export interface Variant { key: string; label: string; description: string; default: boolean }

export type Route = "spoken" | "visual" | "mixed" | "empty";
export type Band = "strong" | "possible" | "weak";

export interface Caption { timestamp_s: number; text: string }
export interface Frame { url: string; t_s: number; kind: "matched" | "nearest" }

export interface Diagnostics {
  confidence_raw: number;
  standardized_score: number;
  raw_score: number;
  source: number[];
  evidence_bounds_s: [number, number];
  playback_bounds_s: [number, number];
  selection_reason: string;
  bm25_contribution: number | null;
  cosine: number | null;
  passage_ids: string[];
  original_bounds_s: [number, number] | null;
  anchor_timestamp_s: number | null;
  corroborated: boolean;
}

export interface Result {
  rank: number;
  start_s: number;
  end_s: number;
  duration_s: number;
  modality: "transcript" | "frame";
  matched_on: "speech" | "frames" | "both";
  band: Band;
  band_label: string;
  relative_strength: number;
  transcript: string | null;
  captions: Caption[];
  frame: Frame | null;
  why: string;
  diagnostics: Diagnostics;
}

export interface SearchRequest { video_id: string; query: string; variant?: string }

export interface SearchResponse {
  video_id: string;
  query: string;
  variant: { key: string; label: string };
  route: { requested: Route; used: Route; note: string | null };
  took_ms: number;
  notice: string | null;
  empty_reason: string | null;
  timings_ms: Record<string, number>;
  results: Result[];
}

export interface ApiErrorBody { error: { code: string; message: string; retryable: boolean } }
