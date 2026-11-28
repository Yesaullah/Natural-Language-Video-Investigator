# M4 B3 caption search on CPU fixtures

**Protocol update, 23 November.** Use the [active course strategy](../video_investigator_plan.md) for team scope, calibration and real-data M4 acceptance. Historical milestone criteria below describe the original design.

## Deliverable

Search the stored captions of one selected video by text and return ranked timestamp windows with supporting caption text. The two existing fixtures already supply five captions for `stub-spoken` and three for `stub-visual`. Use their persisted timestamps, texts and vectors. Manual annotation is paused.

## Implementation sequence

1. **Read the caption index.** Open SQLite read-only and load `caption_units` in unit ID order using `CaptionUnit`. Load `captions.npy` with pickle disabled. Validate video and fixture identity, encoder metadata, contiguous zero-based IDs, nonblank text, finite in-bounds intervals and a finite normalized float32 matrix of the recorded dimension with one row per caption. Preserve overlapping captions. Accept an empty table paired with a correctly shaped empty matrix. Test that B3 runs with only its required artifacts and that missing or mismatched caption data raises a clear error.

2. **Score captions.** Build the BM25 corpus once per video. Reuse B1 tokenization, lexical normalization, cosine scoring and the deterministic SHAKE-256 fixture query encoder. For this fixture run use equal weights for BM25 divided by query term count and raw cosine, with zero lexical contribution for a nonblank query with no tokens. Test each component and their weighted sum independently so a working lexical path cannot hide a broken dense path. Only video selection and query text enter retrieval.

3. **Produce windows and evidence.** Project each caption score over its half-open interval. Take the maximum over captions per positively overlapped one-second bin and leave gaps uncovered. Reuse identity standardization, peak growth and top-five overlap suppression. Return the caption route and caption evidence from units that supplied window scores. Use B1's fixture confidence convention and retain raw component scores for verification. Test overlapping captions, ties, gaps, fractional end times and abstention on an empty caption index.

4. **Integrate synthetic dev evaluation.** Use the shared evaluator for B3 alone and in combined runs. Record all nine query keys, ordered predictions, scoring settings, input identities and the actual query encoder algorithm. With B0 selected, compare rank-one recall at IoU 0.5 on the two answerable temporal queries using per-query B0 trial means and the existing paired whole-video bootstrap. Reject real B3 requests explicitly. Verify existing B0, B1 and B2 reports and preserve prior reports on failed runs.

## Acceptance checks

On `stub-visual`, query “sands down the smooth wooden edges” with an injected query vector aligned to caption row 2. The top window should be `[10, 18)` with “The craftsman sands down the smooth wooden edges.” as evidence. Check the overlap at 10–11 seconds, where row 1 is also active. Use the ordinary synthetic encoder for all CLI evaluations.

Run these commands from the repository root after implementation.

```powershell
python -B -m scripts.make_stub_index --output-dir index/b3-fixture/indexes
foreach ($systems in @('B3', 'B0,B3', 'B0,B1,B2,B3')) {
    python -B -m vi.eval.run_eval --mode synthetic --split dev --systems $systems --index-root index/b3-fixture/indexes --output-dir index/b3-fixture/results
    if ($LASTEXITCODE -ne 0) { throw "Evaluation failed for $systems" }
}
python -B -m pytest -q -p no:cacheprovider
```

Compare ordered B3 predictions across all three reports and query keys across every selected system. Verify the temporal comparison agrees between the two runs containing B0. Record commands, results, artifacts and any deviations in [EXPERIMENTS.md](../EXPERIMENTS.md). Fixture acceptance depends on the controlled retrieval result, reproducibility and passing regression tests. The [formal M4 comparison](../video_investigator_plan.md) remains open for a protocol decision before fusion.
