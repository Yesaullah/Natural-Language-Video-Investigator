# Held-out handoff for Yesaullah

**Status on 27 November 2026.** The candidate failed blinded completeness and the baseline is selected. The seven-question public pilot fitted an exact baseline threshold of `0.9908270025851997`. The one-time six-video evaluation awaits the private release freeze. Its 36 reviewed labels, their hash, the private freeze record and the detailed output stay with Yesaullah. Use the [fitted public report](../index/public-calibration/ytcommentqa/calibration.json) and the [assigned originals and labeling guide](team-video-labeling.md). The threshold rejected all public pilot negatives and abstained on all four positives. Report that coverage cost alongside the held-out rejection result.

## Before the freeze

1. Verify the private `queries_test.jsonl` contains q01–q06 on each of the six originals, with four positives and two verified negatives per video. Preserve the independent timestamps and negative-verification notes separately. Confirm the verifier watched the originals with sound and had no access to tuning. Compare media identities against the public calibration reservation.
2. Ask an independent reviewer to open the [blinded packet](../index/team-final-dev/review/index.html) and fill all 64 entries in the [judgment sheet](../index/team-final-dev/review/judgments.csv). Preserve the packet's relative media paths if moving it. Provide the reviewer only the packet, its media and the blank sheet. Keep the arm identity key, predictions, ranking diagnostics and outcome summaries private. Ask the reviewer to resolve uncertain cases with a blinded recheck.
3. Validate a returned sheet locally with the following command. It reports raw localization and completeness gates separately. A positive baseline-complete clip whose candidate counterpart is incomplete fails preservation. Blank, uncertain, or a complete mark on a known negative requires reconciliation. Yesaullah confirms reviewer independence separately.

   ```powershell
   python -B -m scripts.team_final_review --sheet '<private returned judgments.csv>'
   ```

4. Complete the [public calibration audit's remaining inputs](final-retrieval-calibration-audit.md) and obtain one validated threshold per system. Decide promotion according to the frozen rule. Keep the baseline if a gate fails. Record the selected variant, calibration metrics and evidence, and lock the release configuration and threshold before the held-out scoring run. The protocol and sealed input hash already identify the frozen retrieval settings and model revisions.

## Custodian commands after release selection

Run locally from the repository root with the pinned pilot environment, model cache and FFmpeg on PATH. The prepare stage uses the six assigned originals in the private media directory and builds the frozen B1 and B2 indexes without opening label files. New captions are outside the comparison. Use the original audio and video, including for the Theora sources. On Windows the reserved frame path reads the same cached SigLIP weights through the safetensors positional-read backend.

```powershell
$holdPython = '.\index\pilot-venv\Scripts\python.exe'
$holdProtocol = 'index/team-final-dev/protocol.json'
$holdRoot = '<custodian-owned output directory>'
$holdMedia = '<directory with the six originals>'
$holdLabels = '<private queries_test.jsonl>'
$holdCalibration = 'index/public-calibration/ytcommentqa/calibration.json'
$holdFreeze = Join-Path $holdRoot 'release-freeze.json'

& $holdPython -B -m scripts.team_final_holdout prepare --protocol $holdProtocol --out $holdRoot --media $holdMedia
if ($LASTEXITCODE -ne 0) { throw 'Held-out input preparation failed' }
```

The validated public calibration report must include `status: "validated"`, `protocol_sha256`, and `thresholds` with numeric `baseline` and `candidate` entries, plus its public provenance, class/route counts and operating-point counts. After reviewing promotion and preparing the media, create the private freeze file once using the selected variant. Preserve the attestation and freeze file. Commands below assume PowerShell 7.

```powershell
$holdVariant = '<selected baseline or candidate>'
$holdCal = Get-Content -Raw -LiteralPath $holdCalibration | ConvertFrom-Json
$holdInputs = Join-Path $holdRoot 'heldout-inputs.json'
if (Test-Path -LiteralPath $holdFreeze) { throw 'Release freeze already exists' }
$holdFreezeData = [ordered]@{
    variant = $holdVariant
    threshold = $holdCal.thresholds.$holdVariant
    protocol_sha256 = (Get-FileHash -LiteralPath $holdProtocol).Hash.ToLowerInvariant()
    inputs_sha256 = (Get-FileHash -LiteralPath $holdInputs).Hash.ToLowerInvariant()
    labels_sha256 = (Get-FileHash -LiteralPath $holdLabels).Hash.ToLowerInvariant()
    calibration_sha256 = (Get-FileHash -LiteralPath $holdCalibration).Hash.ToLowerInvariant()
}
$holdFreezeData | ConvertTo-Json | Set-Content -LiteralPath $holdFreeze -Encoding utf8NoBOM

& $holdPython -B -m scripts.team_final_holdout run --protocol $holdProtocol --out $holdRoot `
    --freeze $holdFreeze --calibration $holdCalibration --labels $holdLabels
if ($LASTEXITCODE -ne 0) { throw 'Held-out scoring failed' }
```

Keep `heldout-report.json` private. Share aggregate false-answer, false-abstention, accepted correct hit, raw hit and route-by-label counts after the run. Each negative changes the false-answer rate by 8.3 points on the 12 negatives. If the process stops before publishing the report, inspect the failure locally with the freeze held fixed. An interrupted process can leave a `.heldout-running` directory. Confirm the process exited and no report was published before clearing that marker for an authorized retry.

## Fixture coverage

`python -B -m pytest -q -p no:cacheprovider tests/test_team_release_handoff.py tests/test_team_final_dev.py tests/test_visual_real_retrieval.py` exercises threshold equality, empty predictions, report publication, repeat-run and hash-change rejection, and handling of uncertain judgments or completeness losses. The frozen release tests also exercise mixed routing and ranking with fixtures. The [synthetic media smoke](../index/team-release-followup/fixture/smoke.py) uses generated color bars with the pinned B1/B2 builders. No actual held-out run was performed.
