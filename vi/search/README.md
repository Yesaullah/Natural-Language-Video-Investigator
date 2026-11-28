# B1 transcript search

Use the CPU requirements file and generate the existing synthetic indexes before
running development evaluation.

```powershell
python -m pip install -r requirements-cpu.txt
python scripts/make_stub_index.py
python -m vi.eval.run_eval --split dev --systems B1
python -m vi.eval.run_eval --split dev --systems B0,B1
python -m pytest -q
```

Reports default to `results/dev_B1.json` and `results/dev_B0,B1.json`. B0 alone
continues to write `results/dev_B0.json`. Use `--output-dir` to redirect reports.
The CLI fixture encoder hashes the input text deterministically. The synthetic
passage vectors have no semantic relationship to the transcripts.

## Real development inputs

```powershell
python -m vi.eval.run_eval --mode real --split dev --systems B0,B1 --manifest <m2-json> --label-file <dev-jsonl> --index-root <root> --b1-settings <fitted-json>
```

The manifest selects the development videos in one dataset. Supply labels for
exactly those videos. SQLite supplies video durations because the M2 manifest
has no duration field. The evaluator checks label window bounds against those
durations. B0 pools all gold-window lengths within that dataset.

When B1 is requested on real Charades development data, the evaluator validates
every selected transcript index and reports the fraction of selected videos
with at least one passage. Below 10%, B1 is inapplicable and the report includes
the reason and coverage counts. B0 still runs when requested. This case needs
no fitted settings or encoder. At exactly 10% or higher, scoring requires
fitted settings. Missing or corrupt transcript indexes fail the run.

Real reports are written under `<output-dir>/<dataset>/`. B0 alone uses
`dev_B0.json`. Applicable B1 runs use
`dev_<systems>_<variant>_<settings-id>.json`, with systems sorted and
comma-separated. The settings ID is the first 24 hex characters of the
SHA-256 digest of the validated fitted settings serialized
as UTF-8 compact JSON with sorted keys, including weights, window settings,
standardization and index provenance. Different weights within the same
variant get different files. Inapplicable B1 runs use
`dev_<systems>_inapplicable.json`.

The index writer publishes immutable SQLite and NumPy files, with the array row
for each zero-based passage ID holding a normalized, 1,024-dimensional float32
embedding of that row's exact text. Overlap is allowed. The eventual writer
should start at each Whisper segment and merge consecutive segments until
their elapsed span reaches 10 seconds, including elapsed gaps in that span
and retaining a shorter tail. Segment times and text order are preserved.
The index owner still needs to confirm the provisional writer policy and test
it on real output. The reader uses an absolute unit-norm tolerance of 0.0001.

Extend the M1 `meta.json` fields on real indexes with these entries.

- Set `synthetic` to false and `models.text_embed` to
  `Qwen/Qwen3-Embedding-0.6B`. Record the full immutable model revision in
  `revisions.text_embed` and the writer configuration hash in `config_hash`.
- Add `transcript_passage_policy` with `target_span_s` 10, `stride`
  `every_segment`, `gap` `include_elapsed_gap`, `tail` `retain_short`,
  `embedded_text` `exact_persisted_text`, `passage_prompt` null and
  `query_prompt` `query`.
- Add `transcript_file_sha256` with SHA-256 digests keyed by `index.sqlite`
  and `transcript.npy`. Close the writer and checkpoint SQLite before hashing.
  Publish the database without a WAL sidecar.

Real dense scoring loads Sentence Transformers and the locally cached model
lazily using the full recorded revision. Pre-cache that revision before the
real run. The default CPU requirements exclude model packages and weights.

## Provisional scoring and development selection

BM25 uses Lucene scoring with k1 1.5 and b 0.75. Both passages and queries use
the same Unicode alphanumeric tokenizer, case folding, and no stemming or
stopword filtering. Repeated query terms count separately. The mixed score is
the weighted sum of cosine and BM25 divided by query token count. A query
with zero tokens contributes zero lexical score. Set `dense_weight` to 0 for
lexical only, 1 for dense only, or a value between them for B1.

For each fixed scoring configuration, project raw passage scores to one-second
bins using the maximum over passages with positive overlap. Fit a single mean
and population SD across covered bins over all dev queries, including
unanswerable queries. Each covered bin contributes once per query. Use scale 1
when SD is zero and retain the recorded SD of zero. Store the fit alongside
the scoring identity and index provenance. See `RealSettings` for the JSON
contract, `SearchSettings.scoring_identity()` for the identity dictionary,
and `fit_standardization()` for estimating the constants from raw timelines.
The CPU fixture uses mean 0, SD 1, and equal lexical and dense weights.

Windows use the earliest bin of each peak plateau, keep the seed even for a
nonpositive peak, and grow over contiguous covered bins above alpha times
the peak. Alpha defaults to 0.7. The master plan's strict cutoff is the default.
Set `include_cutoff` to true to test the B1 brief's inclusive proposal. Rank by
peak score, then earlier start and end. Suppress IoU strictly above 0.5. The
uncalibrated confidence is the sigmoid of the top score. An empty transcript
abstains at confidence zero and remains in evaluation denominators.

The proposed, untried real-dev grid uses dense weights 0, 0.25, 0.5, 0.75 and 1
with the other settings fixed. Report every tried configuration and its own fit.
Select the combined B1 among 0.25, 0.5 and 0.75 by spoken raw R@1 at IoU 0.5.
Break ties by proximity to 0.5 and then lower dense weight. Report both
single-component X1 variants separately. For real-data acceptance and the selected team videos, follow the [active course strategy](../../video_investigator_plan.md).


### Word timing in newly built pilot indexes

The Modal writer records the `video_clock_words_v1` gap policy. FFmpeg decodes
the selected audio stream against the playback clock, including leading delay
and timestamp discontinuities. SQLite stores each Whisper word once in
`transcript_words`; each passage references a half-open range of word IDs.
Context still starts at each segment, with an additional break at a word gap of
one second or more. B1 projects scores only into one-second bins touched by a
positive-duration word. Returned windows retain B1's one-second resolution.
The writer keeps zero-duration words as text context within a block that
contains timed speech. It skips isolated blocks with no positive-duration
words. SP-07 exposed this case, and the transcript pilot regression test
checks that the index can be written and reopened.

The metadata field `transcript_status` is `speech`, `no_audio`, or `no_speech`.
Both empty states have zero passage rows and a float32 embedding matrix with
shape (0, 1024). Decode failures abort the build. Existing indexes without the
word timing policy keep their original passage-based search behavior. To obtain
word times for an older index, rebuild it from its source media.

## B2 frame search on CPU fixtures

Load one generated video directory with `load_frame_index(directory, video_id)`
from `vi.search.frame_index` and call `FrameSearch(index).search(query)` from
`vi.search.frame_search`. The reader checks the SQLite frame IDs against the
rows in `frames.npy` and checks the index-relative JPEG paths. It does not
require caption or transcript artifacts. A frame timestamp must precede the
video end so the frame can support a half-open result window.

The deterministic fixture text encoder hashes the query. B2 uses cosine
similarity followed by sigmoid with logit scale 1 and bias 0. It keeps the
maximum score per one-second bin, leaves unsampled bins uncovered, and uses
identity standardization with the same growth and suppression rules as B1.
Each candidate contains the path to its best JPEG and that frame's score in
`path_scores.frame`. Equal supporting scores favor the lowest frame ID. The
top frame score is the result confidence. An empty index abstains at zero.

Run `python -m vi.eval.run_eval --split dev --systems B2` on the generated
fixtures or include B2 alongside B0 and B1. Combined runs with B0 report a
paired comparison on answerable visual queries. The B2 report includes ordered
per-query predictions and fixture provenance. The seeded vectors support
integration tests. Real B2 uses compatible image and text vectors and learned
logit parameters from the same pinned SigLIP 2 revision.

## B2 playback on real development videos

Use `search.search(query, playback="fixed-8s")` on a prepared `FrameSearch`
instance for the recommended real-development playback policy. Omit
`playback` or pass `playback="classical"` to use classical B2.

Fixed playback changes only the first window's bounds after classical ranking
and suppression. It centers an eight-second window on the actual media
timestamp of rank one's supporting JPEG. At a media edge it shifts the clip
to preserve its width. A shorter video uses its full duration. The supporting
frame, scores, and lower ranks stay the same. In real reports, the absolute
JPEG in `evidence.frames` identifies the matching index-relative record in
`indexes[video_id].frames`, which provides the frame ID and timestamp.

Run these commands from the repository root with the saved Charades-STA
development artifacts and pinned query vectors.

```powershell
$base = 'index/charades-sta-dev'
$py = 'index/pilot-venv/Scripts/python.exe'
$out = "$base/b2-playback-cli"
$common = @(
    '-B', '-m', 'vi.eval.run_eval', '--mode', 'real', '--split', 'dev',
    '--manifest', "$base/manifest.json", '--label-file', "$base/queries_dev.jsonl",
    '--index-root', "$base/indexes", '--output-dir', $out,
    '--visual-fit-dir', "$base/fits/full", '--visual-query-cache', "$base/query-vectors",
    '--visual-config', "$base/config-47e36134ae570a28.json"
)
& $py @common --systems B2 --b2-playback classical
& $py @common --systems B2 --b2-playback fixed-8s
```

For a combined run, use the pinned B3 text model already cached locally and
pass the matching caption configuration.

```powershell
$env:HF_HOME = (Resolve-Path 'index/pilot-model-cache').Path
$env:HF_HUB_OFFLINE = '1'
$env:PYTHONUTF8 = '1'
& $py @common --systems 'B0,B2,B3' --b2-playback fixed-8s --visual-config "$base/config-0e837fb426ee865b.json"
```

Fixed-width reports include `settings.playback` and a real B2 playback
configuration SHA-256 derived from the policy settings and the frozen B2
fit hash. The `_playback-fixed-8s-<hash>_` filename segment lets fixed and
classical reports coexist. Classical commands keep the original report
name and schema.

## B3 caption search on CPU fixtures

Load one generated video with `load_caption_index(directory, video_id)` from
`vi.search.caption_index`, then call `CaptionSearch(index).search(query)` from
`vi.search.caption_search`. The reader validates `index.sqlite`, `captions.npy`,
and `meta.json`, preserving overlapping caption intervals and row order.

B3 gives equal weight to BM25 divided by query token count and cosine similarity
with the SHAKE-256 fixture query vector. It takes the maximum score in each
one-second bin with positive caption overlap. It reuses B1's identity
standardization, window growth and suppression, and sigmoid confidence.
Candidates include the text of every caption that supplies a bin maximum and
the raw BM25 and cosine of the lowest-ID contributor matching the window score.
An empty caption index abstains with confidence zero.

Run `python -m vi.eval.run_eval --mode synthetic --split dev --systems B3`
on the generated fixtures. Runs that include B0 also report the paired
rank-one comparison on answerable temporal queries.
