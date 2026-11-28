# M4 B2 frame indexing and retrieval

**Protocol update, 23 November.** Use the [active course strategy](../video_investigator_plan.md) for team scope, calibration and real-data M4 acceptance. Historical milestone criteria below describe the original design.

## Deliverable

Run a text query against one selected video's synthetic frame index and return ranked timestamp windows with frame evidence. Evaluate B2 alone and alongside the existing baselines through the dev CLI. This milestone covers CPU integration using the two existing fixtures. Real SigLIP 2 quality and the formal team-dev comparison require separate evidence. Manual annotation is paused.

## Implementation sequence

1. **Load the frame index.** Use `make_stub_indexes` as the fixture writer. It already writes JPEGs, timestamped SQLite rows, normalized frame vectors in `frames.npy`, and synthetic SigLIP metadata. Add a frame-only reader using the existing `FrameRecord` schema. Check video identity, frame ID to vector row alignment, timestamps within the video, evidence paths within the index, and finite unit vectors of the expected dimension. Open SQLite read-only and load NumPy with pickle disabled. Test both fixtures, a valid empty frame index, and mismatched rows or missing artifacts.

2. **Score a query against the frames.** Load the index once per video. Use a deterministic fixture text encoder for arbitrary queries and inject a known vector in scoring tests. Compute a normalized dot product and apply a sigmoid with explicit synthetic logit scale and bias (proposed scale 1, bias 0). Keep the raw frame score for evidence and confidence. For a future real encoder, the image and text vectors, learned logit scale and bias must come from the same pinned SigLIP 2 revision. Synthetic mode needs no model download.

3. **Return timestamp windows and evidence.** Assign each frame to the one-second bin containing its stored timestamp, taking the maximum when frames share a bin. This proposed fixture convention leaves unsampled seconds uncovered, which matters because these fixtures sample every four or five seconds. Use identity standardization for fixtures and reuse the existing peak growth, overlap suppression and top-five limit. Return a `SearchResult` with the best supporting JPEG in each window and its raw frame score. With a controlled query targeting the 8-second frame in `stub-visual`, verify the top result covers that timestamp and references the corresponding JPEG. Test tied scores, empty input indexes and clipping at fractional video durations.

4. **Integrate with dev evaluation.** Extend `vi.eval.run_eval` to dispatch B2 for synthetic dev runs. Run all nine existing queries. Compare B2 with B0 on the two answerable visual queries using the existing trial-average B0 and paired whole-video bootstrap conventions. Record query counts, fixture identity and scoring settings. Exercise B2 alone, B0+B2 and B0+B1+B2. Check existing B0/B1 report behavior and failure handling. Reject unsupported real B2 requests explicitly.

## Verification and handoff

Run from the repository root after implementation:

```powershell
python -B -m scripts.make_stub_index --output-dir index/b2-fixture/indexes
python -B -m vi.eval.run_eval --split dev --systems B2 --index-root index/b2-fixture/indexes --output-dir index/b2-fixture/results
python -B -m vi.eval.run_eval --split dev --systems B0,B2 --index-root index/b2-fixture/indexes --output-dir index/b2-fixture/results
python -B -m vi.eval.run_eval --split dev --systems B0,B1,B2 --index-root index/b2-fixture/indexes --output-dir index/b2-fixture/results
python -B -m pytest -q -p no:cacheprovider
```

Acceptance requires correct frame, time and evidence in the controlled test, reproducible predictions across the CLI runs, identical query keys across systems and a passing regression suite. The existing fixture vectors are seeded random values, so aggregate recall has no pass threshold. Record reports and results in [the experiment log](../EXPERIMENTS.md). The [project plan](../video_investigator_plan.md) defines real-data M4 acceptance.
