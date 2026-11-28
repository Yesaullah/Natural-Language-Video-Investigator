# Real B2 and B3 transfer to four team development videos

## Objective

Measure how the frozen Charades development configurations transfer to longer team videos. B2 returns eight-second playback around its selected frame. B3 retrieves windows from generated captions. Use the two paths independently in the first run. The primary outcome is rank-one recall at temporal IoU ≥ 0.5 on the answerable questions. Save the first predictions before any team-specific tuning.

| Manifest video ID | Original file under `index/team-media/` | Role |
|---|---|---|
| ac-09-origami | ac-09-origami.ogv | Action-heavy |
| ac-03-lacemaking | ac-03-lacemaking.webm | Action-heavy, prior indexing check |
| mx-02-motion-capture | mx-02-motion-capture.webm | Mixed |
| mx-09-fantasy-art | mx-09-fantasy-art.webm | Mixed |

## While labeling is underway

1. **Freeze the inputs.** Resolve the four exact IDs against the original team manifest and roster. Verify dev membership, file presence and uniqueness, probe each original video stream and record duration, time base, media SHA-256 and manifest hash. Write a reproducible selection artifact under `index/team-dev-visual/`. Preserve the complete roster manifest. Keep all model outputs in the engineering artifact directory, away from the annotation workspace. Authors use original media only. Record actual index and label freeze times so authors can apply the existing late-label rule accurately. Follow the [labeling guide](team-video-labeling.md).

2. **Reuse the real index builders.** Separate the Charades-specific input inventory in `scripts/charades_indexes.py` from its per-video construction and publication logic. Populate team/dev video metadata from the selected files. Extend real-index validation in `vi/search/visual_provenance.py` and both readers to verify the requested dataset, split, video, media and configuration. Use dedicated team artifact paths. Reuse the exact Charades B2 config `config-47e36134ae570a28.json` and B3 config `config-0e837fb426ee865b.json` from `index/charades-sta-dev/`. These specify the SigLIP frame index and four-frame, 336-pixel caption fallback with the pinned Qwen text encoder. Preserve the actual saved preprocessing, prompt, stride, tail, decoding and scoring settings. Index from pixels without loading label files.

3. **Smoke-test and build.** Start with Origami to exercise OGV timestamps and the longer-video workload, then process the other three, including WebM and the silent lacemaking clip. Validate JPEG timestamps and paths, vector norms, caption intervals, nonempty generated texts, real model identities, direct SigLIP score parity, truncation counts, duration bounds and coverage. Neutral fixed text on a separate fixture can exercise query plumbing while annotations are open. Log time and peak memory; reuse the proven caption worker if available. Resume matching indexes, reject stale artifacts and publish each completed modality atomically. An indexed video can be marked ready before its labels are frozen.

4. **Implement the transfer evaluator through the existing CLI.** Add an explicit dev-subset selector against the full manifest. Reject duplicate, unknown, calibration or test IDs. Select labels for those four videos before checking coverage; the eight earlier interview rows remain separate. Preserve Charades smoke/real behavior and synthetic fixtures. The current `frozen_fit` checks exact equality with the original fitting population. Implement explicit transfer of each verified Charades fit: validate the source fit hash against the verified reference report, system, model/scoring config, and encoder identity. Apply its saved mean and scale to the target search objects. Record the source fitting population and target evaluation population separately, including target label hash, index hashes and query keys. Team-specific query-vector caches must be keyed by the actual new texts and encoder configuration. Test wrong-path or mismatched-config fit rejection and prove that transferred stats have the same values as the saved source. Keep the ordinary same-population fit checks intact.

**Readiness checkpoint:** all eight modality indexes reopen across four videos; a retry reuses them; CLI regression tests exercise explicit selection, transfer fits and both playback policies on test data. Publish an indexing/readiness summary with exact commands and artifact hashes. The fresh transfer score becomes available after label freeze.

## After the four label sets are frozen

1. Snapshot and hash the authorized dev labels. Validate exactly 24 unique selected keys, six per video, with four answerable and two verified negatives per video. Check label schema, original-clock bounds, positive review and negative verification per the guide. Keep the earlier interview results separate. If labels are partial, report readiness and missing counts; reserve the first complete comparison for the frozen set.
2. Run real B2 alone with `--b2-playback fixed-8s`, B3 alone, then `--systems B2,B3` with the same subset, configs, fits and label snapshot. Save configuration-addressed reports and a single reproduction command or script for each stage. Require exact standalone/combined agreement on query keys, rank-one bounds, evidence and scores, apart from timings. Recompute each answerable query's maximum IoU across its gold windows independently.
3. Report hits out of 16, mean IoU and the paired B2/B3 gains and losses. Give per-video counts and descriptive query-type breakdowns with denominators. For B2 record whether the supporting frame landed inside a gold interval and whether eight-second playback could reach the IoU threshold. For B3 distinguish missing or truncated action descriptions, ranking misses and poor playback boundaries. Inspect mixed questions for the need for speech evidence. For the eight negatives, report observed answers/abstentions under the frozen behavior and illustrative false matches. These retrieval paths can return a result for every nonempty index; a reported confidence alone supplies no calibrated abstention threshold.
4. Record limits and the keep/fix decision for each path in `EXPERIMENTS.md`. Four development videos support error analysis and a transfer check. Preserve the frozen first run when trying subsequent changes. Fusion, threshold tuning and the six held-out team videos belong to later stages.

## Verification

Add focused tests for team/dev provenance, subset isolation, frozen-fit transfer, OGV/WebM handling, and preservation of completed output after a failed run. Rerun the saved Charades playback verification and the full regression suite. For handoff report commands, source/target hashes, selected IDs, files changed, tests, and which of indexing readiness and frozen-label evaluation actually completed.
