Approved 2026-11-27. Source of truth for the demo app; implementation is by Sonnet subagents reviewed by the lead.

# Demo app plan: Natural-Language Video Investigator (development version)

Planning only. No code changed, no Modal job run, no Git write. Decision from the maintainer: **FastAPI backend + Lovable-built React UI**.

## Execution model (maintainer instruction)

**Implementation is done by Sonnet subagents (`Agent` with `model: "sonnet"`). The lead agent (Opus) only writes each subagent's work order and reviews the result; it writes no application code itself.** Rules for every work order:
- Self-contained prompt: goal, exact files to create or edit, the relevant plan sections, acceptance checks, and the report format (files changed, test output).
- Standing constraints copied into every prompt: AGENTS.md Git rules (no stage, commit, push, branch or config change; show Git writes as commands only); never open held-out labels or the six held-out videos' questions; never read or send `data/tl/*`, `*labels*`, `queries_*` to anything external; no Modal run, `pip install`, or `npm`/Lovable project creation without the lead relaying the maintainer's approval; frozen files (`scripts/team_final_dev.py`, `vi/search/*`) are read-only except the one approved line in task 9.
- Lead's review gate after each work order (read the diff, run the stated tests, spot-check against the plan); changes needed go back to the same subagent via `SendMessage`. Tasks are not marked done on a subagent's say-so.
- Parallelism: tasks 2 and 5 can run together; 3 needs 2; 4 needs 3; 6 needs 5 (and 4 for wiring); 7 follows 3-4; 9 and 10 wait for approval.
- Lovable calls (`create_project`, `send_message`) are made by the lead or by a subagent only on explicit maintainer approval, because they spend credits and send content to an external service.
- The `EXPERIMENTS.md` entry (task 0) is also written by a subagent and reviewed by the lead, per AGENTS.md.

| Work order | Tasks | Subagent output reviewed by lead |
|---|---|---|
| A. Environment and latency probe | 1 | timing numbers, Range and Cues findings |
| B. Catalog, fits, proxies | 2 | catalog/proxy checks, no label paths |
| C. Engine and variants | 3 | parity test results |
| D. API, DTO, confidence, media | 4 | curl transcripts, Range 206 |
| E. Contract and mocks | 5 | schema validation |
| F. Lovable UI build and wiring | 6 | diff review, screenshots via browser tools |
| G. Tests | 7 | full suite output |
| H. Integration and rehearsal | 8 | signed checklist |
| I. Upload path, more videos | 9, 10 | only after maintainer approval of each Modal run |

## Context

The two-week plan (days 1-3) needs a demo that a stranger can use: pick a video, type a new question, play the returned moment, see why it was returned. It must run live and fail gracefully. Nothing exists yet: no `vi/api`, no UI, no latency numbers (`timings_ms` is empty in every saved prediction). Retrieval is already callable: `ReleaseSearch.search(query, variant)` in `vi/search/release.py:258` returns `(SearchResult, audit)`.

## Corrections to the brief (verified in the repo)

1. **Only 4 of 6 videos have speech.** `ac-03-lacemaking` is `no_audio`, `ac-09-origami` is `no_speech` (B1 status in `index/team-final-dev/inputs.json`). They are frame-only. Speech-cued questions on them silently route to frames (`route_query` returns `route="visual"`, `requested_route="spoken"`), so the UI must say so.
2. **sp-01 and sp-07 have no caption index (B3).** Their cards show no caption. Only the four `team-dev-visual` videos have captions (and mx-02/mx-09 captions are generic "static screen" text at times).
3. **`modal_transcript_pilot.py` uses an L4, a hard-coded `input.webm`, a single `VIDEO_ID`, and a volume upload.** The existing GPU visual worker (`scripts/modal_charades_captions.py::VisualWorker`, T4) already accepts media as bytes but refuses anything except `("team","dev")` / `("charades-sta","dev")`. Neither can take an arbitrary upload as is.
4. **Pinned frame config is float32** (`visual_config.precision`). Live-upload frame indexing must stay float32 on the T4 (SigLIP so400m fits in 16 GB) or the config check in `LocalSearches.open` fails and vectors drift. fp16 applies to Whisper only.
5. **`vi/search/visual_provenance.py:70` (`check_real_video`) accepts only `team/dev` and `charades-sta/dev`** (plus reserved splits only with `allow_reserved`). An uploaded clip therefore cannot even be *loaded* today. See task 9.
6. **H.264 copies exist only in `index/team-final-dev/review/`** (`ac-09-origami.mp4`, `sp-07-noam-chomsky.mp4`). That folder also holds `index.html` and `judgments.csv` with labeled dev queries. Never mount or serve the folder.
7. **`index/team-media/` holds all 30 videos, including the six held-out ones.** The app must use an explicit allow-list, never a directory glob.
8. Python is 3.13; `fastapi`, `uvicorn`, `python-multipart` are not installed in `pilot-venv` (scipy, pydantic, torch 2.8 CPU, transformers 4.57.1, sentence-transformers 5.1.2 are). Installing them needs network once and the maintainer's go-ahead.

## 1. Architecture

```
Browser (Chrome/Edge)  ->  FastAPI (1 uvicorn worker, localhost:8000)
  static ui/dist  -----------^   /api/videos /api/search /api/media /api/frames /api/health /api/uploads*
                                 |
                       app/engine.py  (Engine: lock, warm-up, variant registry)
                                 |
                  build_release_search(...)  ->  ReleaseSearch(variant)  (vi/search/release.py)
```

New files (all new; frozen `scripts/team_final_dev.py` and `vi/search/*` untouched in days 1-3):

| File | Role |
|---|---|
| `app/catalog.json` | Allow-list of demo videos: id, title, `media_path` (original, hash identity), `playback_path` (proxy mp4), B1/B2/B3 dirs, sha256, flags `has_speech/has_frames/has_captions`, `provenance_note` ("previously exposed in design" for sp-01, sp-07). Built from `inputs.json` `videos` (the six dev IDs only). No label paths, no question text. |
| `app/fits.json` | One-time snapshot of the *numbers* `LocalSearches.__init__` derives: `speech_fit` (mean, scale), `speech_settings`, `frame_fit`, `logit_scale/bias`, encoder revisions. Copied from `index/nmsqa-dev-comparison/report.json` and the Charades dev report (public, hash-checked by `charades_reference`). |
| `app/engine.py` | `build_release_search(entry, fits, encoders) -> ReleaseSearch` (a pure function: same body as `LocalSearches.open`, lines 186-231, reading catalog+fits instead of protocol/inputs/labels). `Engine`: `get(video_id)` cached, one global `threading.Lock` around search, `warm()`, `search(video_id, query, variant) -> SearchResponse`. |
| `app/variants.py` | Registry `{"candidate": ..., "baseline": ...}` mapping a key to `ReleaseSearch.search(..., variant)` plus a `label`, `description`, `default`. |

Variant note (candidate-compact): a third, non-default variant `candidate-compact` ("Candidate, merged duplicates (development)") runs the unchanged `candidate` search and then, in app code (`app/variants.py: compact_duplicates`), walks the results in rank order and drops any window whose temporal overlap with an already kept window exceeds 80% of the shorter window's duration (strict `>`; overlap defined as in `release.agrees`, threshold 0.8; modality is ignored). It keeps the best-ranked window, preserves order, filters `audit["ranked"]` by the same indexes, and leaves `route_candidates` and the other audit fields alone. It can return fewer than five results (on the saved 30-query candidate rehearsal, 7 queries fall to 2). `candidate` stays the default and its output is unchanged; the UI reads `/api/variants` and needs no change.
| `app/dto.py` | Pydantic response models + `to_response(result, audit, entry, variant)`. The only place that knows `Ranked.audit()` field names. |
| `app/confidence.py` | z-score to band mapping (section 6). |
| `app/media.py` | Range-capable media route, frame route, `format_timestamp`. |
| `app/server.py` | FastAPI app, error handlers, static mount of `ui/dist`. |
| `ui/` | Lovable React/Vite SPA, built to `ui/dist` and served by FastAPI (works offline, no Node at demo time). |
| `ui-contract/openapi.json`, `ui-contract/mock/*.json` | Contract and **synthetic** mock responses used for Lovable. |

**Calling ReleaseSearch directly.** `Engine` imports `ReleaseSearch`, `TranscriptSearch`, `FrameSearch`, `load_transcript_index`, `load_frame_index`, `load_caption_index`, `SiglipEncoder`, `SpeechEncoder` (class lives in `scripts/team_final_dev.py`; copy ~15 lines into `app/engine.py` rather than import a script module with heavy top-level imports). Two shared encoders for all videos (`SpeechEncoder`, `SiglipEncoder(query=True)`); `@lru_cache` on query encodings as `LocalSearches` does. Keep `allow_reserved=False` (built-in guard against reserved media). `torch.set_num_threads(4)` of 8 logical cores, leaving headroom for ffmpeg/browser.

**Removing the label dependency.** `LocalSearches` needs `protocol.json` -> `initial-inventory.json` -> `inputs.json`, and `inputs.json` carries hashes of `queries_dev.jsonl` and cannot accept new videos. Query-time search itself reads no label: it reads B1/B2/B3 artifacts, the speech fit (from NMSQA dev), and the frame fit (from Charades dev). So:
- `build_catalog.py` (one-off, run by a human) copies the *index paths and hashes* and the fit numbers into `catalog.json`/`fits.json`. After that the app never opens `data/tl/*`, `inputs.json`, `protocol.json` or any `*labels*`/`queries_*` file.
- Verified: `nmsqa_dev_comparison.py`/`charades_indexes.py` have only constants (`ROOT = Path(...)`) at import, no reads, so importing builders in later tasks is safe.
- Acceptance: a test that monkeypatches `builtins.open`/`Path.read_*` and asserts no path containing `queries_`, `labels`, `data/tl` is touched by `Engine.search`; a second test asserts catalog ids are a subset of the six dev IDs and not equal to any held-out filename in `plans/team-video-labeling.md` section 2.
- Parity test: for the six videos and ~10 queries each, `Engine.search` equals `LocalSearches.open(vid).search` (windows, order, scores) for both variants.

**Concurrency.** `ReleaseSearch.sentences` and the encoders are lazily initialised and not thread-safe. One uvicorn worker, `def` (sync) endpoints, one global lock. A second query waits (UI disables Search while one is in flight).

**Warm-up.** On startup (background thread, `/api/health` reports progress): load both encoders, open all catalog videos (rehashes media and index files once, a few seconds), build `SentenceSearch` for speech videos by calling `candidate_speech("warm-up")` (loads the sentence-vector cache already at `index/team-final-dev/sentence-vectors/`, 4 files = the 4 speech videos), then encode one dummy query with each encoder.

## 2. Screen design (single page, three regions)

Built in Lovable (see section 10). Layout, desktop 1280+:

1. **Header**: product name, "Development version" pill, system status dot (Warming up / Ready / Offline).
2. **Left rail**: video picker as cards (poster = middle frame, title, length, badges "Speech", "Frames", "Captions"; frame-only videos show "No speech track"). Under the picker: "Try asking" chips (the five rehearsal questions of that video).
3. **Main**: question box (single line, Enter to search, Search button, spinner), then a variant badge ("Retrieval: candidate, dev") and 3-5 **result cards** (top 5 distinct windows; show five, collapse 4-5 under "More moments" if the screen is short).
4. Top of results: a one-line notice area (route fallback, "no speech in this video", empty result).

**Result card** (`ResultCard`): rank chip; time range `01:12 - 01:20` plus duration; "Matched on speech/frames/both" chip; confidence band badge (section 6); **Play** button (plays inline at the start time and stops at the end); transcript excerpt with the matched text (speech results); supporting frame thumbnail with "frame at 01:16" (frame results: the matched frame; speech results: nearest indexed frame to the window midpoint, labeled "nearest frame", not evidence); caption(s) when present (frame results carry up to 3 local captions from `Evidence.captions`); `Why this result` text built from audit fields ("matched on frames at 01:16", "speech passage + the next sentence added because the question asks why"). **Raw scores/routing** live in a collapsed *Diagnostics* panel per card and a query-level panel (requested route, used route, variant, winning modality, standardized score, raw score, bm25, cosine, passage ids, playback vs evidence bounds, timings).

**States** (each has a mock fixture so the UI is built before the backend exists):
- *Loading/warm-up*: skeleton cards + "Loading models (first start takes about N seconds)" with progress from `/api/health`; Search disabled until ready (or queued).
- *Searching*: spinner in button, skeleton cards, 15 s soft timeout message ("Still working...") and cancel.
- *Empty*: backend returned no windows (`empty_reason`): "No moment found. The index has no usable speech or frames for this question." Offer example chips.
- *Frame-only video with speech-style question*: results shown with banner "This video has no speech, so only the picture was searched."
- *Low confidence*: shown with a "Weak match" badge and muted accent, never hidden or reordered.
- *Error*: `{error:{code,message,retryable}}` -> inline banner with Retry; separate states for backend unreachable, media failed to load (card falls back to thumbnail + timestamps + "Open video at 01:12" link), encoder failure.

## 3. Media playback

Browser: demo on Chrome or Edge (Safari/Firefox not rehearsed).

| Video | Original | Browser support | Decision |
|---|---|---|---|
| ac-03, mx-02, mx-09, sp-01 | `.webm` VP8/VP9 + Opus/Vorbis | Plays natively in Chrome/Edge | Use H.264 proxy anyway (below) |
| ac-09, sp-07 | `.ogv` Theora/Vorbis | Not reliable in current Chrome/Edge | Required: H.264/AAC proxy |

**Decision: one uniform playback proxy per video** in `app/media/<id>.mp4`: H.264 yuv420p, AAC, `-g` = 1 s keyframes, `-movflags +faststart`, max 720p, same ffmpeg recipe the team used in `review_media` (`scripts/team_final_dev.py:415`). Reason: WebM from some muxers has no Cues, which makes seeking slow or fail over HTTP; one format removes a class of demo surprises. Originals are never served; `catalog.json` keeps the original hash and the proxy hash. The `review/*.mp4` copies are listed as reusable for the two Theora videos (verified h264+aac) but are *copied*, not mounted, and re-checked against `review-media.json`.

Proxy acceptance checks (script `app/make_proxies.py`, run once by a human): duration within 0.1 s of the index video duration (team precedent), first-frame `start_time` within 0.05 s of 0, and a pixel comparison of the original and proxy frame at 3 timestamps (mean abs diff below a small bound) so index timestamps still land on the same picture.

**Serving.** `GET /api/media/{video_id}` returns the proxy with HTTP `Range` support (206, `Accept-Ranges: bytes`). Verify the installed Starlette's `FileResponse` honours Range; if not, implement a 30-line range responder. Video ID is looked up in the catalog (no user-supplied path). `GET /api/frames/{video_id}/{frame_id}` resolves through the loaded `FrameIndex` (`frames[frame_id].jpg_path`), never a client path, so no traversal.

**Seek and stop.** One shared `<Player>` component, `<video preload="metadata" src="/api/media/{id}">`. On Play: `currentTime = start`, `play()`. Stop: `requestVideoFrameCallback` (fallback `timeupdate` + `requestAnimationFrame`) pauses when `currentTime >= end - 0.05`; because `timeupdate` fires only about 4 times a second, the frame callback avoids 250 ms overshoot. Same pattern as `write_review_html` (`#t=start,end` plus timeupdate) but with explicit `currentTime`, which is more reliable than the media-fragment alone. Controls after stopping: "Replay", "Continue playing", "Open full video at this time". Only one player plays at a time. Timestamps formatted `m:ss` (`h:mm:ss` over an hour) with a monospace label; the API always sends float seconds.

## 4. Latency on laptop CPU (estimates; no measurements exist)

The models: SigLIP 2 so400m (4.3 GB cached; the code loads the full model in float32, about 4-5 GB RAM, though only the text tower is needed) and Qwen3-Embedding-0.6B (1.2 GB cache, about 2.4 GB RAM in float32). Estimates, labelled as such, 4 threads:

| Step | Estimate |
|---|---|
| Process start + torch/transformers import | 5-10 s |
| SigLIP load, cold disk / warm cache | 20-60 s / 8-20 s |
| Qwen load, cold / warm | 10-25 s / 5-10 s |
| Open 6 videos (rehash media + frames) | 3-10 s |
| First SigLIP text encode (lazy kernels) | 1-3 s |
| First Qwen encode | 0.5-2 s |
| Warm query: encode + score + windows | 0.3-1.0 s (candidate speech adds BM25 and cosine over at most a few hundred cached sentence vectors) |
| Candidate speech on a video with **no** sentence-vector cache | minutes (Qwen over every sentence and pair; `EXPERIMENTS.md` records about 0.74 s per text for captions). Avoided by precomputing at index time. |
| Memory | roughly 7-9 GB for both models, plus indexes |

**Measure first (task 1, no code change):** a scratchpad script that imports `LocalSearches` with `HF_HOME=index/pilot-model-cache HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1`, times model load, then runs the same two queries twice with `--variant baseline` (baseline never writes the sentence-vector cache; the candidate cache already exists for the 4 speech videos, so candidate is safe too). Record numbers in `EXPERIMENTS.md`; use `Engine` timings thereafter (`timings_ms` per stage in the DTO).

**Warm-up and spinner.** `/api/health` -> `{state, steps:[{name, done}], eta_s}`. UI shows the step list ("Loading frame model", "Loading text model", "Opening 6 videos", "Preparing speech index") with a determinate bar from step count. A start script (`run_demo.ps1`) launches the server and prints "Ready" after warm-up; the rehearsal rule is: do not open the audience screen until Ready. Query spinner copy: "Searching frames and speech..." Add a per-query `took_ms` in the footer.

## 5. Which variant, and how to switch later

**Default: `candidate`.** Reasons (checked in the saved predictions and `release.py`): baseline frame ranks 2-5 keep classical windows of inconsistent length (e.g. 131-139 s and 146-250 s in one query; the scale-dependent growth bug), baseline frame results carry no captions, and baseline speech windows can be 80-200 s, so baseline cannot meet the "3-5 bounded cards with caption/frame evidence" requirement. Candidate returns up to five distinct, bounded windows with local captions. Caveats shown to the maintainer: candidate was 11/24 complete versus baseline 14/24 in the blinded review, and candidate's mixed route fired on **none** of the 32 dev rows, so the mixed path is the least-tested path in the demo. Baseline stays selectable via a "Developer" dropdown or `?variant=baseline` so the two can be compared live, and the variant badge is always visible.

**No UI rewrite later.** `variants.py` is a server-side registry (`key -> callable(video_id, query) -> (SearchResult, audit)`). The UI only knows `GET /api/variants` (`[{key, label, description, default}]`) and sends the key in `POST /api/search`. When the speech-completeness and speech-plus-frame changes land (days 5-9) they are added as new keys (e.g. `completeness`, `fused`) returning the same `SearchResponse`. `dto.to_response` is the single adapter if `Ranked.audit()` fields change; contract test fails first if they do.

## 6. Confidence display

Problem: speech `confidence = expit(z)` sits in 0.57-0.68 for everything; frame `confidence` is a raw SigLIP sigmoid that ranges 0.001-1.0 and saturates (a 0.99996 vs 0.9999 gap says nothing). They are not comparable and 0.9908 would reject every speech answer.

Proposal:
- **Never show raw probability or "xx %".** Use the per-route standardized score already in the audit (`standardized_score`, a z under each route's own saved fit) and map to **three labelled bands**: *Strong match / Possible match / Weak match*, with route-specific z cut-offs stored in `app/fits.json` and labelled in the UI as a "development heuristic, not calibrated". Initial cut-offs come from an offline look at the saved dev predictions' rank-one z-scores per route (read-only; dev labels only; held-out untouched), written as constants, never fitted at query time and never the 0.9908 threshold.
- Badge text names the route: "Strong match on frames", "Possible match on speech". No cross-route comparison number.
- Within a result list show a thin bar scaled to the top result of the *same* query ("relative to the best result"), not an absolute scale.
- Weak match = muted style plus tooltip "Low confidence: this may not answer the question." Shown, never hidden, never reordered.
- No threshold means `abstained` is never true in the demo; the UI says "Always returns the best moments; check the confidence badge." The Diagnostics panel shows the raw numbers (confidence, z, raw score).
- Mixed-route results rank by reciprocal-rank votes (no confidence); the badge uses the winning card's own route band and adds "Matched on both" when `corroboration` is present.

## 7. Modal T4 path (days 3-4; every run needs maintainer approval; not run here)

Existing builders to reuse: `scripts/modal_charades_captions.py::VisualWorker` (T4, bytes in, B2/B3 out; `decode_frames`, `index_frames`, `generate_captions` in `scripts/charades_indexes.py`), and `vi/transcript_pilot.py` (`index_audio`, `write_index`, `probe_media`) as used by `scripts/modal_transcript_pilot.py` (L4 today).

New `scripts/modal_demo_index.py` (do not edit the two frozen scripts): app `video-investigator-demo-index`, T4, same pinned images/revisions (Whisper turbo `0a363e91...`, Qwen `97b0c614...`, SigLIP `dd658faa...`).
- **Sent to Modal:** the normalized clip bytes (trimmed to at most 120 s, H.264 720p proxy made locally, so the indexed media equals the playback media) and the index settings (`VisualConfig` dict, transcription settings, passage policy). **Never** labels, queries, transcripts, or label hashes. Queries always run on the laptop.
- **Whisper** `turbo` fp16 on T4 (word timestamps, as pinned); **SigLIP** float32 (pinned config); Qwen passage embedding on worker CPU as in the pilot; optional **B3 captions** skipped by default in live mode (cards then show "captions unavailable") because the caption model is the slowest piece.
- **Return:** index files (zip/bytes), unpacked locally to `app/uploads/<job>/`, verified by `load_*_index`, then the sentence vectors for the candidate variant are precomputed locally right after download (otherwise the first candidate query is slow), and a `catalog` entry is added with `dataset="demo", split="upload"`.
- **Provenance blocker:** `check_real_video` (`vi/search/visual_provenance.py:70`) and the worker's guard accept only dev sources. Task 9 adds the single new source `("demo","upload")` to that set (one line plus a test that it can never satisfy the held-out `allow_reserved` path), flagged for the maintainer's review because the file is on the frozen path. Rejected alternative: tag uploads as `team/dev`, which would misstate provenance.
- **Time estimate for a 90 s clip** (from `team-dev-visual` mx-02 timings: model load 25 s, decode 9 s, embed 36 s for 200 s of video): T4 about 60-120 s warm, 2-4 min with a cold container (image + weights from the volume). Pre-warm the container (`modal run` ping) before the demo; `scaledown_window` stays short to limit cost unless the maintainer prefers `min_containers=1` for the demo window.
- **Gate:** `DEMO_ALLOW_MODAL=0` by default; the upload button is disabled with a tooltip until the maintainer sets it to 1 for a specific session, which is the per-run approval.
- **Laptop-only fallback if Modal is down** (`UploadMode=local`): same builders on CPU: B1 faster-whisper int8 (precedent: a 47.55 s recording took 89.6 s including model init, so about 3-5 min for a 90 s clip), B2 SigLIP image embedding on CPU at 1 frame/s (precedent: `team_final_inputs build frames` indexed the two interviews locally), no captions. Estimated 5-8 min total; the UI shows an honest progress panel and the six pre-indexed videos stay fully available throughout.
- **Index more videos (days 3-4, needs approval):** 4+ unlabeled, non-held-out videos via the same worker; they are added to `catalog.json` only after `load_*_index` verification. Held-out filenames are excluded by a test.

## 8. Tests (`tests/test_demo_*.py`, run with `python -B -m pytest -q -p no:cacheprovider`)

Unit (no models; synthetic encoders and synthetic indexes from `index/b2-fixture`-style fixtures, as the existing tests do):
- `format_timestamp`: 0, 59.999, 60, 3599.5, 3600, negative rejected, `NaN` rejected.
- `to_response`: transcript result, frame result with captions, mixed result with `corroboration`, result without evidence frames (speech) gets the nearest-frame fallback, ranks 1..n contiguous, floats finite, no absolute paths in the JSON (frame URLs only).
- `confidence.band`: boundaries per route, monotone, same z gives different bands per route only through the stored cut-offs, never uses 0.9908.
- Route notices: speech question on a frame-only video -> `route.note` set; `requested_route != route`.
- Empty index: a video with empty `passages` and empty `frames` -> `results=[]`, `empty_reason` set, HTTP 200, no exception; blank/whitespace query -> HTTP 422 with `code="empty_query"`; query over 500 chars rejected.
- Catalog: ids are exactly the six dev IDs; none of the held-out filenames from the labeling plan; no label path in any field; unknown `video_id` -> 404.
- No-label-access test and `LocalSearches` parity test (section 1).
- Media route: `Range: bytes=0-99` -> 206 with correct `Content-Range`; out-of-range -> 416; unknown id 404; path traversal id rejected; frame route returns JPEG only for ids in the index.
- Variant registry: unknown key -> 400; default is `candidate`; adding a registry key requires no change in `dto` (response schema test).
- Contract: response validates against `ui-contract/openapi.json`; mock fixtures validate against the same schema.
- Concurrency: two simultaneous searches serialize (lock) and both succeed.

Manual demo checklist (rehearse on the demo laptop, twice, one day before):
1. Fresh boot, `run_demo.ps1`, wait for Ready; time cold start; record in EXPERIMENTS.md.
2. All six videos play from 0:00 and seek by clicking a card; confirm sound on the speech videos.
3. For every rehearsal question below: card count 1-5, Play starts at the shown start, stops within 0.3 s of the end, frame thumbnail loads, Diagnostics opens.
4. Negative question shows results with a *Weak match* badge, not blank, not "no answer".
5. Frame-only video + speech question shows the "no speech" banner.
6. Disconnect Wi-Fi, reload: everything still works (offline fallback).
7. Kill the backend mid-demo: error banner with Retry, restarts cleanly.
8. Upload path with `DEMO_ALLOW_MODAL=0`: disabled with explanation; with local mode: progress shown.

**Five rehearsal questions per video.** Drafted from the dev captions/transcripts I read; checked against the titles in `queries_dev.jsonl` so none repeats a dev query; **each must still be verified by watching the clip on Day 3** and edited if the video disagrees (captions for ac-03 are noisy). A unit test asserts none equals any `queries_dev.jsonl` row (dev file only).

| Video | Questions (type) |
|---|---|
| ac-03-lacemaking (frames only) | 1. When does she adjust the wooden bobbins wound with silver thread? (visual) 2. When does she hold up a piece of cream-coloured lace? (visual) 3. When are the thread spools arranged in front of the patterned backdrop? (visual) 4. When does she cut the threads with scissors? (visual; replaced 2026-11-29, see note below) 5. When does the narrator explain the price of the lace? (negative; also tests the "no speech" banner) |
| ac-09-origami (frames only) | 1. When does a hand first lift the golden paper off the table? 2. When is the paper folded into a triangle? 3. When is a crease pressed along the diagonal? 4. When is the finished model shaped into a small bird? 5. When does he stir a cup of tea? (negative) |
| mx-02-motion-capture (speech + frames + captions) | 1. What does the narrator say about downloading the add-on? (spoken) 2. Where does the narrator say the data gets sent to the armature? (spoken) 3. When does the node tree appear on screen? (visual) 4. When does he open the mocap layout and explain the node structure? (mixed) 5. What does the narrator say about exporting to Unity? (negative) |
| mx-09-fantasy-art (speech + frames + captions) | 1. Who does he thank for the ideas behind this method? (spoken) 2. What does he say the prompt formula should depict? (spoken) 3. When does a Discord chat window appear? (visual) 4. When does he paste the formula into a new chat? (mixed) 5. What does he say about subscription pricing? (negative) |
| sp-01-jane-goodall (speech; previously exposed) | 1. What is her second reason for hope? (spoken) 2. What does she compare to cracks in a brick wall? (spoken) 3. What happened when she began studying chimpanzees in 1960? (spoken) 4. Who formed groups at universities and schools? (spoken) 5. What does she say about elephants? (negative, verify) |
| sp-07-noam-chomsky (speech; previously exposed) | 1. What was the agreement between Gorbachev and the US about NATO? (spoken) 2. What did Clinton do after taking office? (spoken) 3. Why does he say there is no defence against Soviet aggression? (spoken) 4. What does he say about the collapse of the Soviet Union? (spoken) 5. What does he say about the war in Iraq? (negative, verify) |

Replaced 2026-11-29 after the AI check in `results/o9-answer-check/` (not independent): ac-03 question 4 was "When does someone cut open a round cheese in floral paper?". The video shows a floral lace pillow and no cheese.

Interviews are talking heads, so visual questions there are expected to return Weak matches, which makes a good honest example. sp-01 and sp-07 carry a "previously exposed during design" note; do not quote their results as evidence of performance.

## 9. Ordered tasks (days 1-3, then 3-4)

Rough hours (one engineer; the backend/UI split can run in parallel):

| # | Task | Output | Done when | h |
|---|---|---|---|---|
| 0 | After approval: record this plan in `EXPERIMENTS.md` and copy it to `plans/demo-app.md` | docs | Entry added per AGENTS.md | 0.5 |
| 1 | Environment + latency probe: pip-install `fastapi uvicorn python-multipart` into pilot-venv (maintainer OK), scratchpad timing script, check Starlette Range, ffprobe Cues | numbers in EXPERIMENTS.md | Cold/first/warm times recorded | 1.5 |
| 2 | `app/build_catalog.py`, `catalog.json`, `fits.json`, `make_proxies.py`, six proxies | files | Proxy checks pass; catalog test passes | 2.5 |
| 3 | `app/engine.py`, `variants.py`, warm-up, lock, parity test vs `LocalSearches` | engine | Identical windows for both variants on 6 videos | 3.5 |
| 4 | `app/dto.py`, `confidence.py`, `media.py`, `server.py`, error model, `run_demo.ps1` | API | curl search returns cards; Range 206 works | 3.5 |
| 5 | `ui-contract/` OpenAPI + synthetic mock JSON for every state | contract | Mocks validate against schema | 1.0 |
| 6 | Lovable UI: create project, 3-4 iterations, pull files into `ui/`, build `dist/`, wire to API, Player seek/stop | SPA | A stranger completes pick, ask, play, see why | 5.0 |
| 7 | Unit tests (section 8) | tests | New tests green plus the existing 228 | 2.0 |
| 8 | Integration run, tune band cut-offs from saved dev audit, rehearsals, fix list, record in EXPERIMENTS.md | checklist signed | Section 8 checklist all ticked | 2.5 |
| | **Days 1-3 total** | | | **about 22 h** |
| 9 | Upload path: `scripts/modal_demo_index.py`, `app/uploads.py`, `("demo","upload")` provenance line, local fallback, env gate, tests | upload | 90 s clip searchable (Modal run needs approval) | 7.0 |
| 10 | Index 4+ unlabeled non-held-out videos on T4 (approval) and add to catalog | catalog | At least 10 videos searchable | 3.0 |

**Risks that could block a live demo** (with mitigation):
1. **Cold model load takes 1-2 minutes** or RAM exceeds the laptop (7-9 GB for the two models). Mitigate: start server 15 minutes before, warm-up gate, measured in task 1; if RAM is short, load only the SigLIP text tower (a later change to frozen code, not in days 1-3).
2. **Windows mmap crash in SigLIP loading** (the code has a `use_pread` workaround for the custodian runtime). Dev prediction runs worked, but rehearse on the demo machine; keep a query-embedding cache for rehearsed questions under `index/team-dev-visual/query-vectors` as a last-resort mode that only serves those questions, labeled "cached".
3. **Theora/WebM playback or seeking** misbehaves. Mitigated by proxies and Range test; fall back to thumbnail plus timestamps.
4. **Provenance guard rejects uploads** until task 9; Modal down or cold; no approval for a run on the day. Mitigate: upload is optional, pre-indexed videos carry the demo; local fallback.
5. **Weak results on new questions** (spoken completeness 11-14 of 24, mixed path untested, frame-only captions noisy). Mitigate: honest badges, rehearsed questions chosen from verified-good types, "Development version" label, no performance claims.
6. **Lovable constraints:** each `send_message` spends workspace credits; the cloud preview cannot reach `localhost`, so the real API is exercised only after pulling the code and building `dist/` locally; generated code may add Supabase/auth. Mitigate: explicit prompt rules (section 10), mock-data development, review the diff.
7. **Frozen code coupling:** `release.py` audit field names change when days 5-9 work lands. Mitigate: `dto.py` is the single adapter plus a contract test.
8. **Contamination:** media folder contains held-out videos; allow-list plus test; never mount `index/team-media`, `review/`, `data/tl`.
9. **Thread safety/lag:** single worker plus lock; UI disables Search while busy.

## 10. Lovable usage

- Create the project with `mcp__lovable__create_project` (needs the maintainer's confirmation of workspace and credit use; not done in planning). First message (`plan_mode=true`) then build. Prompt rules: static Vite React SPA, shadcn/ui + Tailwind, **no Supabase, no auth, no database, no edge functions**, API base URL from `VITE_API_BASE` (default same origin), all data typed from `ui-contract/openapi.json`, develop against the mock JSON in `ui-contract/mock/`, include loading, empty, low-confidence, no-speech, error and offline states, dark-friendly, accessible (keyboard Play, focus rings, captions for timestamps), responsive to 1280 and 1920 projectors.
- **Send Lovable only** the UI spec, the schema and *synthetic* mock responses (invented videos and questions). No real transcripts, captions, frames, media, dev questions, or labels. Lovable is an external service.
- Code retrieval: `list_files`/`read_file` at `latest_commit_sha` into `ui/` (ordinary file writes), `get_diff` to review each iteration. Lovable's GitHub sync is a Git write and stays with the maintainer. Build `ui/dist` locally with `npm ci && npm run build` (Node is installed), served by FastAPI, so demo day needs neither Node nor internet.
- Use the `frontend-design` skill for the visual brief given to Lovable (typography, restrained palette, evidence-forward cards).

## Verification (end to end, after implementation)

1. `python -B -m pytest -q -p no:cacheprovider` (existing 228 plus new demo tests) green.
2. `run_demo.ps1`; `curl /api/health` reaches ready; `curl -X POST /api/search` for each rehearsal question returns 1-5 results with finite floats.
3. Parity script: `Engine` vs `LocalSearches` identical on 6 videos x both variants.
4. Playwright/Chrome check (MCP browser tools) of pick -> ask -> play -> stop at end, error and offline states.
5. Fill section 8 checklist; record timings, outcomes and the next open step in `EXPERIMENTS.md`.

## Git commands for the maintainer (none run here)

When the work exists, the maintainer stages and commits manually, for example:
`git add app/ ui/ ui-contract/ tests/test_demo_*.py plans/demo-app.md EXPERIMENTS.md` then `git commit -m "Add local demo app over indexed dev videos"`. Reason: AGENTS.md reserves all Git writes to the maintainer. Do not add `app/media/`, `app/uploads/`, `ui/node_modules/` (add to `.gitignore`; that edit is also the maintainer's).

## EXPERIMENTS.md update (first action after plan approval)

Plan mode blocks editing it now. Entry to add, "Demo app plan, 2026-11-27": decision (FastAPI + Lovable React UI, candidate default, explicit allow-list, proxies for all playback, bands instead of probabilities), the corrections above (4 of 6 speech videos, no captions on interviews, L4/T4, float32 pin, provenance guard), inputs (read-only), blockers (framework install approval, `("demo","upload")` review), artifact paths (`plans/demo-app.md`), next open step: task 1 latency probe.


## Band calibration (task 8a, 2026-11-27)

Development heuristic, not a calibrated probability. Cut-offs live in `app/fits.json` key `bands` (a `provenance` string sits beside the two routes; the loader ignores it).

Inputs: `index/team-final-dev/candidate-predictions.json` (32 dev queries, 6 dev videos, 15 speech-routed, 17 frame-routed), fields `audit.ranked[].modality/rank/standardized_score` only. No labels, judgments, review folder or query text were opened; nothing was fitted to labels. `baseline-predictions.json` has no `standardized_score` on frame rows (null), so it was not used for frames. Its transcript z (passage-level `window.score`, same formula `(raw - mean) / scale` with the same speech fit) is slightly lower than the candidate's sentence-level z (rank-1 median 0.43 vs 0.50, rank-5 max 0.30 vs 0.50). The demo's default variant is the candidate; the baseline variant reuses the same cut-offs, so it will skew toward weak (rank-1 baseline counts 4 / 3 / 8).

Finding: the saved `standardized_score` is not on the same scale for the two routes. Transcript z (speech fit mean 0, sd 1, scale 1) spans 0.14 to 0.75, so the placeholder 1.0 / 2.0 could never fire (hence the correct sp-01 answer at 0.5 to 0.75 showing weak). Frame z spans -0.24 to 9.54 and saturates near 9.5.

Candidate score quantiles (min, q10, q25, q50, q75, q90, max):

| route, group | n | min | q10 | q25 | q50 | q75 | q90 | max |
|---|---|---|---|---|---|---|---|---|
| transcript rank 1 | 15 | 0.28 | 0.33 | 0.43 | 0.50 | 0.57 | 0.58 | 0.75 |
| transcript ranks 2-5 | 59 | 0.25 | 0.29 | 0.32 | 0.41 | 0.48 | 0.51 | 0.72 |
| transcript rank 5 | 15 | 0.25 | 0.29 | 0.31 | 0.36 | 0.42 | 0.48 | 0.50 |
| frame rank 1 | 17 | -0.23 | 0.98 | 7.99 | 9.29 | 9.53 | 9.54 | 9.54 |
| frame ranks 2-5 | 68 | -0.24 | -0.12 | 1.07 | 6.51 | 9.43 | 9.52 | 9.54 |
| frame rank 5 | 17 | -0.24 | -0.17 | 0.68 | 4.22 | 9.37 | 9.48 | 9.52 |

Why 0.55 / 0.45 although only 0.10 apart: the transcript z range is narrow (rank-1 0.28 to 0.75), so 0.10 is about a fifth of it. 0.55 sits in a gap of the sorted rank-1 values (0.518 | 0.574) and keeps the 0.574 / 0.575 / 0.576 / 0.583 cluster together; 0.45 falls between 0.434 and 0.457. Widening to 0.60 / 0.40 would leave 1 strong and 11 possible at rank 1 (worse spread). Rank 5 stays mostly weak (12 of 15). Chosen: transcript strong 0.55, possible 0.45; frame strong 9.4, possible 5.0. Transcript follows the suggested rule (about the rank-1 top quartile and the rank-1 median region). Frame: the q75 (9.5) is the saturation ceiling and the median (9.3) is nearly the same, so quartiles would leave no middle band; 9.4 and 5.0 were chosen to keep rank-1 spread and to separate mx-02's graded lists.

Counts (strong / possible / weak) on the saved candidate results:

| route | rank 1 | rank 5 | ranks 2-5 |
|---|---|---|---|
| transcript | 5 / 5 / 5 of 15 | 0 / 3 / 12 of 15 | 3 / 20 / 36 of 59 |
| frame | 7 / 6 / 4 of 17 | 4 / 4 / 9 of 17 | 19 / 20 / 29 of 68 |

Sanity checks: sp-01 rank-1 z are 0.75, 0.52, 0.58, 0.49, so all four are at least possible (two strong); under the old cut-offs all were weak. mx-02 frame lists are [9.31, 7.35, 6.99, 6.33, 2.75], [9.53, 9.26, 0.94, 0.39, 0.30], [9.23, 8.95, 0.35, -0.10, -0.21], giving possible/possible/possible/possible/weak, strong/possible/weak x3, possible/possible/weak x3, so no longer all strong. The specific live queries (sp-01 1960, mx-02 node tree) were not matched by query text, only by video and rank.

Caveats: 32 queries over 6 dev videos; cut-offs are dev-only and unvalidated. Two of the dev videos were historically exposed. Frame z saturates: ac-03 and mx-09 have all five results at 9.0 to 9.5 on several queries, so 4 of 17 rank-5 frame results are still strong; a band cannot separate saturated results (relative_strength and the ranking still order them). Re-tune if the fits or the index change. Tests read the cut-offs from `fits.json`.

## Rehearsal results (2026-11-27)

Artifacts: `results/demo-rehearsal/rehearsal-2026-11-27.json` (raw responses) and `.md` (tables). Dev videos only. Answer correctness was NOT verified (no labels used, videos not watched); this checks latency, structure and anomalies.

- Start via `run_demo.ps1`: free memory printed 3.5 GB (below its 6 GB warning), READY about 32 s after launch.
- 30 example questions x candidate cold, baseline cold, candidate warm (90 calls), no errors, no zero-result queries, no took_ms above 8000. Candidate took_ms cold min/median/max 2/382/1172 ms, warm 1/2/6 ms; baseline cold 3/7/16 ms. All 186 distinct frame URLs return 200 image/jpeg.
- Rank 1 band (candidate): 6 strong, 8 possible, 16 weak. Routes: 18 spoken, 10 visual, 1 mixed, 1 spoken>visual (with the no-speech notice).
- Anomalies: candidate returns nested duplicate transcript windows (overlap >80%) in 54 of about 300 within-query result pairs per pass (spoken videos, e.g. Goodall ranks 1-3 are near-identical sentences); baseline has windows over 40 s (max 54 s) on spoken videos; all-weak results on 16/30 candidate queries (all origami, most off-topic distractor questions).
- Failure behaviours: unknown video 404, unknown variant 400, empty/whitespace query 422, 501 chars 422 (500 ok), Range 0-1023 206, bytes=9999999999- 416, HEAD 200 with length.
- UI: final ui/dist loads, Ready, search works, no googleapis/gstatic requests, only console error is React #418.
- Change: `app/server.py` sets `Cache-Control: no-cache` on the HTML shell (index.html and SPA fallback); hashed assets keep default caching. Test added in `tests/test_demo_api.py`.
