# Revised M4 · Real B2 and B3 on Charades-STA dev

## Question and deliverable

On the same 30 train-derived development videos, how often do frame search (B2), caption search (B3), and random windows (B0) return the labeled action at rank one with temporal IoU at least 0.5? Deliver reproducible real-media indexes, per-query predictions, paired comparisons and a keep/fix decision per path. The [course strategy](../video_investigator_plan.md) assigns speech to NMSQA and the mixed-query study to the team videos. Human annotation proceeds independently.

## 1. Freeze the public inputs and run B0 first

- Obtain the authors' Charades-STA train annotations and Charades 480p media. Record source URLs, release identifiers and SHA-256 hashes. Keep restricted media, frames and derived local artifacts under the ignored directory `index/charades-sta-dev/`. The authors link the annotation releases in [TALL](https://github.com/jiyanggao/TALL), and the project plan identifies the video archive.
- Use the existing `scripts/sample_cs_slice.py --dataset cs` with seed 20261114. Supply inventories of annotated video IDs for train and test; the sampler only needs IDs for test. Preserve the full disjoint 30 dev / 30 calibration / 60 test manifest. Decode, index and score only its 30 dev videos. Confirm that rerunning the sampler produces the same manifest hash.
- Parse each selected train row as video ID, start, end and the sentence following the first `##`. Preserve all released queries, including repeated text with distinct annotations. Use stable unique query IDs and `answerable=true`, `qtype=temporal`. Verify intervals against probed durations, report exact video/query counts and flag malformed or out-of-bounds rows before scoring. Record any source correction or exclusion and its effect on coverage. Never replace a video on the basis of retrieval performance.
- Generate the per-video SQLite metadata the existing B0 CLI reads. Run the dev random baseline with the pooled gold lengths from this slice, 1,000 trials per query, five candidates per trial and generation seed 0. Save per-query trial means. Gold text and intervals are evaluation inputs; the indexer gets only the video, model configuration and media clock. In particular, B3 corpus text must be generated from pixels.

## 2. Build both real indexes on a small smoke run

Use the first two dev IDs in lexicographic order. Save their membership before inference and include them in the full dev run. Verify FFmpeg, model cache, available disk, accelerator and precision. Use the selected project models or the documented defaults below; record full revisions, processor revisions, package versions and device. Measure actual runtime and peak memory before extrapolating to 30 videos.

| Path | Index-time work | Query-time work |
|---|---|---|
| B2 frames | Decode at 1 frame/s on the video clock. Store actual timestamps, JPEG references and normalized SigLIP 2 image vectors in row order. Default model is `google/siglip2-so400m-patch16-384`. | Use the matching text tower, lowercase text and pad to 64 tokens. Reconstruct the model logit with its learned scale and bias, then apply sigmoid. Compare reconstructed scores to the model's image/text forward pass on the same decoded frames within a recorded numerical tolerance. |
| B3 captions | Use 3-second windows at a 1.5-second stride. Feed six chronological frames per full window to the selected captioner, initially `Qwen/Qwen3-VL-4B-Instruct`. Use the section 3.3 prompt, greedy decoding and 48-token cap. Store each generated sentence with its actual interval. Embed sentences with pinned `Qwen/Qwen3-Embedding-0.6B`, without a query prompt. | Use the same embedding revision with its query prompt. Start with equal weights on query-length-normalized BM25 and raw cosine. Build BM25 once per video's generated captions. |

Define the short-video/tail rule before indexing: clip the last window to the media end and sample available in-window frames; record any repeated frames needed by the processor. Never sample padding from another interval. Track corrupt frames, empty captions, truncation and failed windows. Respect recorded model selection and fallback decisions; if changing a model, prompt or sampling setting, version the configuration and rebuild affected artifacts consistently.

Write the existing SQLite/NumPy layout for frames and captions. Record media, model and configuration hashes, dimensions, timestamps, decode settings and per-stage timing. Publish a video index only after reopening it and checking identities, row alignment, finite unit vectors, time bounds and evidence. Resume from validated indexes with matching provenance. Allow both modalities to coexist when completing or retrying a partially indexed video.

## 3. Enable real retrieval and verify the smoke run

Extend the frame/caption readers, search classes, evaluators and `vi.eval.run_eval` together. Real mode currently rejects B2/B3 and both readers require synthetic metadata. Require real model identities and dimensions in real mode; make invalid or missing artifacts explicit errors. Keep fixture scores reproducible. Preserve raw SigLIP probabilities and B3 raw components alongside ranked windows.

Reuse one-second projection, covered-bin standardization, peak growth and suppression. Fit a **separate** mean and population SD per real path on covered bins of dev query/video pairs, with the existing zero-variance convention. Freeze those fits and scoring settings for the reported full run. Use smoke-only fits to check plumbing and discard them before full evaluation. Report identity/provenance for each fit. Gold windows enter only after ranking, except for constructing B0's length pool.

For both smoke videos, verify decoded timestamps and inspect a representative frame, generated caption, and returned window against the source media. Check that each evidence item contributed to its window. Time decoding, embedding, caption generation and query processing separately. Exercise retry after a failed stage and verify a stale model/config hash prevents cache reuse. Continue after both paths produce valid real results and measured throughput supports the full batch or a documented fallback.

## 4. Run the 30-video comparison

Use the existing evaluator entry point after implementation. The following is the target invocation; the implementation must document how the pinned real settings and fitted statistics are supplied and record the exact executed command.

```powershell
python -B -m vi.eval.run_eval --mode real --split dev --systems B0,B2,B3 --manifest index/charades-sta-dev/manifest.json --label-file index/charades-sta-dev/queries_dev.jsonl --index-root index/charades-sta-dev/indexes --output-dir index/charades-sta-dev/results
python -B -m pytest -q -p no:cacheprovider
```

- Run all three systems on identical ordered query keys. Compare standalone and combined predictions, verify B0 against the saved trial means, and independently recompute top-window IoUs and aggregate hit counts. Save ranked timestamps, evidence and raw scores. Give each distinct real configuration its own report path.
- Report raw R@1 at IoU 0.5, numerator/denominator for deterministic paths and trial-average recall for B0. Compute paired B2–B0, B3–B0 and B3–B2 differences using the same 10,000 whole-video bootstrap draws, seed 42. Show video count, query count and intervals. Mark rejection metrics requiring negative examples as inapplicable for this answerable-only comparison.
- Inspect misses and disagreements by path. For B2 distinguish missing visual evidence from wrong ranking or window growth. For B3 check whether the action was present in the generated caption, retrieved correctly and localized accurately. Record example IDs, timestamps, compute cost and limitations. Treat changes motivated by dev errors as new configurations and retain the first run.

## Completion and handoff

Revised M4 requires verified real indexes covering the dev slice, reproducible comparisons, a passing regression suite, and an evidence-backed keep/fix decision for each path before fusion. A smoke-only result is partial. A loss against B0 calls for diagnosis and a recorded decision. Record commands, versions, settings, hashes, timings, any failed inputs and report locations in [EXPERIMENTS.md](../EXPERIMENTS.md). The Charades test evaluation and abstention calibration belong to later stages.
