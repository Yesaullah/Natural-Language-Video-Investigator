param(
    [Parameter(Mandatory)][string]$FrameConfig,
    [Parameter(Mandatory)][string]$CaptionConfig,
    [string]$Root = 'index/charades-sta-dev',
    [string]$Python = 'index/pilot-venv/Scripts/python.exe',
    [switch]$Smoke
)

$ErrorActionPreference = 'Stop'
$frameHash = (Get-FileHash -LiteralPath $FrameConfig).Hash.Substring(0, 16).ToLowerInvariant()
$captionHash = (Get-FileHash -LiteralPath $CaptionConfig).Hash.Substring(0, 16).ToLowerInvariant()
$population = if ($Smoke) { 'smoke' } else { 'full' }
$out = "$Root/results/$population-$frameHash-$captionHash"
$label = "$Root/queries_dev.jsonl"
$common = @(
    '-B', '-m', 'vi.eval.run_eval', '--mode', 'real', '--split', 'dev',
    '--manifest', "$Root/manifest.json", '--label-file', $label, '--index-root', "$Root/indexes",
    '--output-dir', $out, '--visual-fit-dir', "$Root/fits/$population",
    '--visual-query-cache', "$Root/query-vectors"
)
if ($Smoke) { $common += '--charades-smoke' }

function Invoke-Evaluation {
    & $Python @common @args | Out-Host
    if ($LASTEXITCODE) { throw "Evaluation failed for $args" }
}

function Get-Report([string]$Pattern) {
    $reports = @(Get-ChildItem -LiteralPath "$out/charades-sta" -Filter $Pattern)
    if ($reports.Count -ne 1) { throw "Expected one report for '$Pattern', found $($reports.Count)" }
    return $reports[0].FullName
}

Invoke-Evaluation --systems 'B2,B3' --visual-config $FrameConfig --visual-config $CaptionConfig --fit-visual
if ($Smoke) {
    Invoke-Evaluation --systems 'B2,B3' --visual-config $FrameConfig --visual-config $CaptionConfig
    $report = Get-Report 'dev_B2,B3_smoke_B2-*_B3-*.json'
    & $Python -B -m scripts.charades_evidence --report $report --labels $label --output "$out/evidence"
    if ($LASTEXITCODE) { throw 'Evidence preparation failed' }
    return
}

Invoke-Evaluation --systems B2 --visual-config $FrameConfig
Invoke-Evaluation --systems B3 --visual-config $CaptionConfig
Invoke-Evaluation --systems 'B0,B2,B3' --visual-config $FrameConfig --visual-config $CaptionConfig
$verifyArgs = @(
    '--root', $Root, '--b0', "$Root/results/charades-sta/dev_B0.json",
    '--b2', (Get-Report 'dev_B2_B2-*.json'), '--b3', (Get-Report 'dev_B3_B3-*.json'),
    '--combined', (Get-Report 'dev_B0,B2,B3_B2-*_B3-*.json'), '--output', "$out/verification.json"
)
& $Python -B -m scripts.verify_charades_results @verifyArgs
if ($LASTEXITCODE) { throw 'Independent verification failed' }
