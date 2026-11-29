// Synthetic fixtures and a fake server used when VITE_USE_MOCK is on. All content is invented.
import { useSyncExternalStore } from "react";
import type { Band, Health, Result, Route, SearchResponse, Variant, VideoInfo } from "./types";

// ---------- Dev scenario store ----------
export const SCENARIOS = [
  { key: "normal", label: "Normal (ready)" },
  { key: "warming", label: "Warming up" },
  { key: "searching", label: "Searching (never finishes)" },
  { key: "empty", label: "Empty result" },
  { key: "no_speech", label: "No-speech notice" },
  { key: "low_confidence", label: "Low confidence" },
  { key: "video_error", label: "Video fails to load" },
  { key: "offline", label: "Offline (backend unreachable)" },
  { key: "err_engine_not_ready", label: "Error: engine_not_ready (503)" },
  { key: "err_unknown_video", label: "Error: unknown_video" },
  { key: "err_empty_query", label: "Error: empty_query" },
  { key: "err_query_too_long", label: "Error: query_too_long" },
  { key: "err_internal_error", label: "Error: internal_error" },
] as const;
export type Scenario = (typeof SCENARIOS)[number]["key"];

let scenario: Scenario = "normal";
let warmStart = 0;
const listeners = new Set<() => void>();
export function setScenario(s: Scenario) {
  scenario = s;
  if (s === "warming") warmStart = Date.now();
  listeners.forEach((l) => l());
}
export function useScenario(): Scenario {
  return useSyncExternalStore(
    (l) => { listeners.add(l); return () => listeners.delete(l); },
    () => scenario,
    () => "normal",
  );
}

// ---------- Fixtures ----------
const VIDEOS: Array<Partial<VideoInfo> & { id: string }> = [
  { id: "demo-bread", title: "Sourdough baking basics", duration_s: 312, has_speech: true, has_frames: true, has_captions: true, speech_status: "speech", playback_url: "/api/media/demo-bread", poster_url: "/api/frames/demo-bread/10", note: null, example_questions: ["What does the baker say about hydration?", "When does the dough get folded?", "When is the loaf scored?", "Who is the baker thanking?", "What does the baker say about oven temperature?"] },
  { id: "demo-bike", title: "City bike repair", duration_s: 240, has_speech: false, has_frames: true, has_captions: true, speech_status: "no_audio", playback_url: "/api/media/demo-bike", poster_url: "/api/frames/demo-bike/10", note: null, example_questions: ["When is the wheel removed?", "When does a hand hold up the chain?", "When is the tyre pumped?", "When is the brake lever adjusted?", "What does the mechanic say about the chain?"] },
  { id: "demo-talk", title: "A short interview on gardening", duration_s: 290, has_speech: true, has_frames: true, has_captions: false, speech_status: "speech", playback_url: "/api/media/demo-talk", poster_url: "/api/frames/demo-talk/10", note: "Previously exposed during design; do not cite as evidence of performance.", example_questions: ["What is the first tip about soil?", "Why does she water in the morning?", "What does she say about compost?", "Who taught her to garden?", "What does she say about tomatoes?"] },
];

const VARIANTS: Variant[] = [
  { key: "hybrid_rrf", label: "Hybrid (BM25 + dense, RRF)", description: "Fuses keyword and embedding retrieval with reciprocal rank fusion.", default: true },
  { key: "dense_only", label: "Dense only", description: "Embedding similarity over speech passages and frames.", default: false },
  { key: "bm25_only", label: "BM25 only", description: "Keyword retrieval over transcripts and captions.", default: false },
];

const STEPS = ["Loading text model", "Loading frame model", "Opening videos", "Preparing speech index", "Warm-up query"];

interface Moment {
  start: number; end: number; frameT: number;
  kind: "speech" | "frame" | "both";
  transcript?: string; caption?: string; keywords: string[]; why: string;
}

const BANK: Record<string, Moment[]> = {
  "demo-bread": [
    { start: 42.5, end: 58.0, frameT: 50, kind: "speech", transcript: "You want the dough wetter than feels comfortable, around seventy-five percent hydration. It's sticky, and that's fine.", caption: "Baker presses a wet, shaggy dough with her fingertips.", keywords: ["hydration", "water", "wet", "sticky", "percent"], why: "Speech passage matched your question about hydration." },
    { start: 96.0, end: 109.5, frameT: 102, kind: "speech", transcript: "Hydration really depends on your flour. Whole wheat drinks more water, so add a splash more.", keywords: ["hydration", "water", "flour", "wheat"], why: "Speech passage mentions hydration and flour." },
    { start: 131.0, end: 146.5, frameT: 137, kind: "both", transcript: "Now we fold: stretch one side up and over, turn the bowl a quarter, and repeat.", caption: "Hands stretch dough up and fold it over in a glass bowl.", keywords: ["fold", "folded", "folding", "stretch", "dough", "bowl"], why: "Speech about folding agrees with a frame of hands folding dough." },
    { start: 205.0, end: 213.0, frameT: 209, kind: "frame", caption: "A razor blade cuts a curved line across a floured loaf.", keywords: ["scored", "score", "scoring", "blade", "loaf", "cut"], why: "Frame caption describes the loaf being cut with a blade." },
    { start: 228.0, end: 244.0, frameT: 236, kind: "speech", transcript: "Get the oven properly hot. I preheat to two hundred and fifty degrees with the pot inside for forty-five minutes.", keywords: ["oven", "temperature", "hot", "degrees", "preheat"], why: "Speech passage talks about oven temperature." },
    { start: 268.2, end: 281.0, frameT: 274, kind: "speech", transcript: "A big thank you to my grandmother, who taught me that bread takes patience, and to Sam for filming.", keywords: ["thank", "thanking", "thanks", "grandmother", "who"], why: "Speech passage contains a thank-you." },
    { start: 15.0, end: 27.0, frameT: 20, kind: "speech", transcript: "Today we're making a simple country loaf with just flour, water, salt and a lively starter.", keywords: ["starter", "flour", "salt", "loaf"], why: "Opening passage introduces the ingredients." },
  ],
  "demo-bike": [
    { start: 30, end: 38, frameT: 34, kind: "frame", caption: "A hand spins the rear wheel to check it runs true.", keywords: ["wheel", "spin", "spins"], why: "Frame shows the wheel being handled." },
    { start: 58, end: 66, frameT: 62, kind: "frame", caption: "The quick-release lever is opened and the wheel is lifted out of the frame.", keywords: ["wheel", "removed", "remove", "lifted", "out"], why: "Frame caption describes the wheel coming out." },
    { start: 94, end: 102, frameT: 98, kind: "frame", caption: "A greasy bicycle chain hangs over a hand.", keywords: ["chain", "hand", "hold", "holds", "greasy"], why: "Frame shows a hand holding the chain." },
    { start: 127, end: 135, frameT: 131, kind: "frame", caption: "A floor pump is attached to the tyre valve.", keywords: ["tyre", "tire", "pump", "pumped", "valve"], why: "Frame caption mentions a pump on the tyre." },
    { start: 172, end: 180, frameT: 176, kind: "frame", caption: "A screwdriver turns a small screw on the brake lever.", keywords: ["brake", "lever", "adjusted", "adjust", "screw"], why: "Frame shows work on the brake lever." },
    { start: 206, end: 214, frameT: 210, kind: "frame", caption: "The bike is flipped upright and the pedals are turned.", keywords: ["pedal", "pedals", "chain", "upright"], why: "Frame shows the drivetrain turning." },
  ],
  "demo-talk": [
    { start: 22, end: 38, frameT: 30, kind: "speech", transcript: "The first thing is soil. Feel it: if it crumbles in your hand like chocolate cake, you're in good shape.", keywords: ["soil", "first", "tip"], why: "Speech passage matched your question about soil." },
    { start: 70, end: 86, frameT: 78, kind: "speech", transcript: "I water in the morning so the leaves dry off by evening. Wet leaves overnight invite mildew.", keywords: ["water", "watering", "morning", "why", "leaves"], why: "Speech passage explains morning watering." },
    { start: 120, end: 137, frameT: 128, kind: "speech", transcript: "Compost is the closest thing to magic: kitchen scraps, leaves, and a bit of patience.", keywords: ["compost", "scraps"], why: "Speech passage is about compost." },
    { start: 175, end: 190, frameT: 182, kind: "speech", transcript: "My neighbour, Mrs. Okafor, taught me everything. She'd hand me seeds over the fence.", keywords: ["taught", "who", "neighbour", "garden", "learn"], why: "Speech passage names who taught her." },
    { start: 230, end: 248, frameT: 238, kind: "speech", transcript: "Tomatoes want sun and space. Don't crowd them, and pinch out the side shoots.", keywords: ["tomatoes", "tomato", "sun"], why: "Speech passage is about tomatoes." },
  ],
};

// ---------- Fake server ----------
function delay(ms: number, signal?: AbortSignal) {
  return new Promise<void>((resolve, reject) => {
    const abort = () => reject(new DOMException("Aborted", "AbortError"));
    if (signal?.aborted) return abort();
    signal?.addEventListener("abort", abort, { once: true });
    if (Number.isFinite(ms)) setTimeout(resolve, ms);
  });
}
const r2 = (n: number) => Math.round(n * 100) / 100;
const r3 = (n: number) => Math.round(n * 1000) / 1000;

function err(status: number, code: string, message: string, retryable: boolean) {
  return { status, json: { error: { code, message, retryable } } };
}

function health(): Health {
  if (scenario !== "warming") {
    return { state: "ready", steps: STEPS.map((name) => ({ name, done: true })), eta_s: null, default_variant: "hybrid_rrf", modal_upload_enabled: false, upload_mode: "off", message: null };
  }
  const elapsed = (Date.now() - warmStart) / 1000;
  const done = Math.min(STEPS.length, Math.floor(elapsed / 2.2));
  return {
    state: done >= STEPS.length ? "ready" : "warming",
    steps: STEPS.map((name, i) => ({ name, done: i < done })),
    eta_s: done >= STEPS.length ? null : Math.max(1, Math.round(STEPS.length * 2.2 - elapsed)),
    default_variant: "hybrid_rrf",
    modal_upload_enabled: false, upload_mode: "off",
    message: done >= STEPS.length ? null : "Loading models",
  };
}

function classify(q: string): Route {
  if (/\b(say|says|said|talk|mention|tell|why|who|tip)\b/.test(q)) return "spoken";
  if (/\b(when|show|hold|see|looks?)\b/.test(q)) return "visual";
  return "mixed";
}

function search(body: { video_id?: string; query?: string; variant?: string }): { status: number; json: unknown } {
  const errMap: Partial<Record<Scenario, ReturnType<typeof err>>> = {
    err_engine_not_ready: err(503, "engine_not_ready", "The engine is still loading models.", true),
    err_unknown_video: err(404, "unknown_video", "No video with that id is indexed.", false),
    err_empty_query: err(400, "empty_query", "The query is empty.", false),
    err_query_too_long: err(400, "query_too_long", "The query exceeds 300 characters.", false),
    err_internal_error: err(500, "internal_error", "Unexpected failure while fusing results.", true),
  };
  const forced = errMap[scenario];
  if (forced) return forced;
  const query = (body.query ?? "").trim();
  if (!query) return errMap.err_empty_query!;
  if (query.length > 300) return errMap.err_query_too_long!;
  const video = VIDEOS.find((v) => v.id === body.video_id);
  const bank = video ? BANK[video.id] : undefined;
  if (!video || !bank) return errMap.err_unknown_video!;

  const variant = VARIANTS.find((v) => v.key === body.variant) ?? VARIANTS[0]!;
  const q = query.toLowerCase();
  const words = q.match(/[a-z]+/g) ?? [];
  const requested = classify(q);
  const noSpeech = !video.has_speech || scenario === "no_speech";
  const used: Route = noSpeech && requested !== "visual" ? "visual" : requested;
  const timings_ms = { route: 2, embed_query: 18, retrieve_speech: noSpeech ? 0 : 31, retrieve_frames: 44, fuse: 3, assemble: 6 };
  const took_ms = Object.values(timings_ms).reduce((a, b) => a + b, 0) + 7;
  const route = { requested, used, note: noSpeech && requested !== "visual" ? "This video has no speech, so only the picture was searched." : null };
  const base = { video_id: video.id, query, variant: { key: variant.key, label: variant.label }, route, took_ms, timings_ms };

  if (scenario === "empty") {
    return { status: 200, json: { ...base, route: { ...route, used: "empty" }, notice: null, empty_reason: "No moment found. The index has no usable speech or frames for this question.", results: [] } satisfies SearchResponse };
  }

  const scored = bank
    .map((m, idx) => ({ m, idx, score: m.keywords.filter((k) => words.some((w) => w === k || (w.length > 4 && k.startsWith(w.slice(0, 5))))).length }))
    .filter(({ m }) => !noSpeech || m.kind !== "speech" || !!m.caption || video.id === "demo-bike")
    .sort((a, b) => b.score - a.score || a.m.start - b.m.start);
  const count = noSpeech ? 5 : requested === "mixed" ? 4 : 3;
  const picked = scored.slice(0, count);
  const top = Math.max(1, picked[0]?.score ?? 1);

  const results: Result[] = picked.map(({ m, idx, score }, i) => {
    const rank = i + 1;
    const asFrame = noSpeech || m.kind === "frame";
    const start = asFrame ? m.frameT - 4 : m.start;
    const end = asFrame ? m.frameT + 4 : m.end;
    let band: Band;
    if (scenario === "low_confidence" || score === 0) band = "weak";
    else if (noSpeech) band = rank === 1 ? "possible" : "weak";
    else band = rank === 1 ? "strong" : rank === 2 ? "possible" : "weak";
    const rs = rank === 1 ? 1 : r2(Math.max(0.12, (score / top) * 0.72 * Math.pow(0.8, rank - 2) + 0.08));
    const both = !noSpeech && m.kind === "both";
    const matched_on = asFrame ? "frames" : both ? "both" : "speech";
    return {
      rank, start_s: start, end_s: end, duration_s: r2(end - start),
      modality: asFrame ? "frame" : "transcript",
      matched_on, band,
      band_label: band === "strong" ? "Strong match" : band === "possible" ? "Possible match" : "Weak match",
      relative_strength: rs,
      transcript: asFrame ? null : m.transcript ?? null,
      captions: video.has_captions && m.caption ? [{ timestamp_s: m.frameT, text: m.caption }] : [],
      frame: { url: `/api/frames/${video.id}/${m.frameT}`, t_s: m.frameT, kind: asFrame || both ? "matched" : "nearest" },
      why: noSpeech && m.kind !== "frame" && video.id !== "demo-bike" ? "Frame caption was the closest visual match." : m.why,
      diagnostics: {
        confidence_raw: r3(0.18 + 0.6 * rs * (band === "weak" ? 0.6 : 1)),
        standardized_score: r2(-0.6 + 2.5 * rs * (band === "weak" ? 0.5 : 1)),
        raw_score: r2(score * 4.1 + rs * 9),
        source: asFrame ? [0, 1] : both ? [1, 1] : [1, 0],
        evidence_bounds_s: [start, end],
        playback_bounds_s: [Math.max(0, r2(start - 1.5)), r2(end + 1)],
        selection_reason: asFrame ? "frame_window_centered" : both ? "corroborated_merge" : "top_k_rrf",
        bm25_contribution: asFrame ? null : r3(0.05 * score + 0.35 * rs),
        cosine: r3(0.28 + 0.46 * rs),
        passage_ids: asFrame ? [] : [`${video.id}-p${String(idx).padStart(3, "0")}`],
        original_bounds_s: asFrame ? [m.frameT, m.frameT] : [m.start, m.end],
        anchor_timestamp_s: m.frameT,
        corroborated: both,
      },
    };
  });

  return {
    status: 200,
    json: { ...base, notice: route.note ? "Showing visual matches only." : null, empty_reason: null, results } satisfies SearchResponse,
  };
}

export async function mockFetch(method: string, path: string, body: unknown, signal?: AbortSignal): Promise<{ status: number; json: unknown }> {
  const isSearch = path === "/api/search";
  await delay(isSearch ? (scenario === "searching" ? Infinity : 900) : 220, signal);
  if (scenario === "offline") throw new TypeError("Failed to fetch");
  if (path === "/api/health") return { status: 200, json: health() };
  if (path === "/api/videos") return { status: 200, json: VIDEOS };
  if (path === "/api/variants") return { status: 200, json: VARIANTS };
  if (isSearch && method === "POST") return search((body ?? {}) as { video_id?: string; query?: string; variant?: string });
  return err(404, "not_found", "Unknown endpoint.", false);
}

// ---------- Generated placeholder media ----------
const HUES: Record<string, number> = { "demo-bread": 35, "demo-bike": 220, "demo-talk": 140 };
export function hueFor(id: string) {
  return HUES[id] ?? 260;
}
function fmt(t: number) {
  const s = Math.floor(t);
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

function frameSvg(id: string, t: number) {
  const h = hueFor(id);
  const x = 80 + ((t * 37) % 440);
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 360"><defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="hsl(${h},45%,32%)"/><stop offset="1" stop-color="hsl(${(h + 40) % 360},40%,14%)"/></linearGradient></defs><rect width="640" height="360" fill="url(#g)"/><circle cx="${x}" cy="170" r="70" fill="hsl(${h},60%,60%)" opacity=".35"/><rect x="${560 - x * 0.6}" y="200" width="160" height="90" rx="12" fill="hsl(${(h + 180) % 360},30%,70%)" opacity=".18"/><text x="24" y="40" font-family="monospace" font-size="16" fill="white" opacity=".6">SYNTHETIC FRAME · ${id}</text><text x="24" y="330" font-family="monospace" font-size="28" fill="white" opacity=".9">${fmt(t)}</text></svg>`;
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
}

export function mockMediaUrl(url: string): string {
  const frame = url.match(/^\/api\/frames\/([^/]+)\/(\d+(?:\.\d+)?)/);
  if (frame) return frameSvg(frame[1] ?? "", Number(frame[2]));
  const media = url.match(/^\/api\/media\/([^/?#]+)/);
  if (media) return `${scenario === "video_error" ? "mock-media-broken" : "mock-media"}:${media[1] ?? ""}`;
  return url;
}

/** Draws a moving test pattern standing in for video in mock mode. */
export function drawMockFrame(ctx: CanvasRenderingContext2D, id: string, title: string, t: number, duration: number) {
  const { width: w, height: hgt } = ctx.canvas;
  const h = hueFor(id);
  const g = ctx.createLinearGradient(0, 0, w, hgt);
  g.addColorStop(0, `hsl(${h},45%,30%)`);
  g.addColorStop(1, `hsl(${(h + 40) % 360},40%,12%)`);
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, w, hgt);
  for (let i = 0; i < 7; i++) {
    ctx.fillStyle = `hsla(${(h + i * 25) % 360},55%,60%,0.16)`;
    const bx = ((t * 40 + i * 110) % (w + 120)) - 120;
    ctx.fillRect(bx, hgt * 0.18 + i * 12, 90, hgt * 0.5);
  }
  ctx.fillStyle = "rgba(255,255,255,0.65)";
  ctx.font = `${Math.round(hgt * 0.045)}px monospace`;
  ctx.fillText(`TEST PATTERN · ${title}`, w * 0.04, hgt * 0.09);
  ctx.fillStyle = "white";
  ctx.font = `600 ${Math.round(hgt * 0.16)}px monospace`;
  const label = `${fmt(t)}.${String(Math.floor((t % 1) * 10))}`;
  const tw = ctx.measureText(label).width;
  ctx.fillText(label, (w - tw) / 2, hgt * 0.58);
  ctx.fillStyle = "rgba(255,255,255,0.15)";
  ctx.fillRect(0, hgt - 6, w, 6);
  ctx.fillStyle = `hsl(${h},70%,65%)`;
  ctx.fillRect(0, hgt - 6, (w * t) / Math.max(1, duration), 6);
}

export function mockDurationFor(id: string) {
  return VIDEOS.find((v) => v.id === id)?.duration_s ?? 300;
}
