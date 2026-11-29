// The only module that talks to the API. Mock vs real is decided here; nothing else changes.
import type { Health, SearchRequest, SearchResponse, UploadJob, Variant, VideoInfo } from "./types";
import { mockFetch, mockMediaUrl } from "./mock";

const env = import.meta.env;
export const API_BASE: string = (env["VITE_API_BASE"] as string | undefined) ?? "";
export const USE_MOCK: boolean = String(env["VITE_USE_MOCK"] ?? "true") !== "false";

export class ApiError extends Error {
  code: string;
  retryable: boolean;
  status: number;
  constructor(code: string, message: string, retryable: boolean, status: number) {
    super(message);
    this.code = code;
    this.retryable = retryable;
    this.status = status;
  }
}

function isAbort(e: unknown) {
  return e instanceof DOMException && e.name === "AbortError";
}

async function request<T>(method: "GET" | "POST", path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  const form = typeof FormData !== "undefined" && body instanceof FormData;
  let status: number;
  let json: unknown;
  try {
    if (USE_MOCK) {
      ({ status, json } = await mockFetch(method, path, body, signal));
    } else {
      const init: RequestInit = { method, signal: signal ?? null };
      if (form) {
        // The custom header is required by the server; the browser sets the multipart boundary.
        init.headers = { "X-Demo-Upload": "1" };
        init.body = body as FormData;
      } else if (body !== undefined) {
        init.headers = { "Content-Type": "application/json" };
        init.body = JSON.stringify(body);
      }
      const res = await fetch(API_BASE + path, init);
      status = res.status;
      json = await res.json().catch(() => null);
    }
  } catch (e) {
    if (isAbort(e)) throw e;
    throw new ApiError("offline", "Could not reach the search service.", true, 0);
  }
  if (status >= 400) {
    const err = (json as Partial<{ error: Partial<{ code: string; message: string; retryable: boolean }> }> | null)?.error;
    throw new ApiError(err?.code ?? "internal_error", err?.message ?? `HTTP ${status}`, err?.retryable ?? status >= 500, status);
  }
  return json as T;
}

function normalizeVideo(v: Partial<VideoInfo> & { id: string }): VideoInfo {
  return {
    id: v.id,
    title: v.title ?? v.id,
    duration_s: v.duration_s ?? 0,
    has_speech: v.has_speech ?? false,
    has_frames: v.has_frames ?? false,
    has_captions: v.has_captions ?? false,
    speech_status: v.speech_status ?? "unknown",
    playback_url: v.playback_url ?? null,
    poster_url: v.poster_url ?? null,
    note: v.note ?? null,
    example_questions: v.example_questions ?? [],
  };
}

export const api = {
  getHealth: (signal?: AbortSignal) => request<Health>("GET", "/api/health", undefined, signal),
  getVideos: async (signal?: AbortSignal) =>
    (await request<Array<Partial<VideoInfo> & { id: string }>>("GET", "/api/videos", undefined, signal)).map(normalizeVideo),
  getVariants: (signal?: AbortSignal) => request<Variant[]>("GET", "/api/variants", undefined, signal),
  search: (body: SearchRequest, signal?: AbortSignal) => request<SearchResponse>("POST", "/api/search", body, signal),
  createUpload: (file: File) => {
    const body = new FormData();
    body.append("file", file);
    return request<UploadJob>("POST", "/api/uploads", body);
  },
  getUpload: (jobId: string) => request<UploadJob>("GET", `/api/uploads/${encodeURIComponent(jobId)}`),
};

/** Resolve a media/frame URL from an API response into something the browser can load. */
export function mediaUrl(url: string | null): string | null {
  if (!url) return null;
  if (USE_MOCK) return mockMediaUrl(url);
  if (/^(https?:|data:|blob:)/.test(url)) return url;
  return API_BASE + url;
}

/** A link a person can open in a new tab to watch from a given second. */
export function externalVideoLink(url: string | null, t: number): string | null {
  if (!url) return null;
  const base = /^(https?:)/.test(url) ? url : API_BASE + url;
  return `${base}#t=${Math.floor(t)}`;
}
