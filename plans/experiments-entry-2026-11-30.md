Proposed entry for `EXPERIMENTS.md`, to be pasted by the maintainer under "Experiment history". It is
kept in this separate file because the log was left unchanged. Delete this file once pasted.

### Added metrics, fresh-copy setup test, browser check and backup recording (2026-11-30)

No search code, frozen file, index, label or held-out result changed. No Modal run.

**Added metrics.** `python -B experiments/report/extra_metrics.py` reads the saved predictions and
labels, checks that it reproduces the recorded hit counts, and writes aggregate numbers to
`results/report/extra-metrics.json`. IoU cutoff 0.5, no abstention threshold. Computed after the
held-out result was known.

| Questions, system | Recall@1 | Recall@3 | Recall@5 | MRR@5 | Median start-time error | Routed to the labeled route |
|---|---:|---:|---:|---:|---:|---:|
| Dev, baseline | 6/24 | 6/24 | 6/24 | 0.250 | 4.3 s (16) | 15/17 |
| Dev, candidate | 9/24 | 14/24 | 14/24 | 0.465 | 2.3 s (15) | 15/17 |
| Held-out, baseline | 0/24 | 2/24 | 2/24 | 0.042 | 9.0 s (11) | 13/22 |

Held-out mean first-result IoU 0.107; 7 of 10 visual questions went to speech. Why the misses
happened was not tested.

**Fresh-copy setup test.** Repository files copied to a temporary folder on the project laptop,
without ignored folders; download caches reused in part. `npm ci`, the page build, 8 interface tests
and the type check passed. A new Python environment installed from `requirements-lock.txt`, passed
`pip check`, and listed the same packages as the project environment. Python tests: 473 passed, 12
failed because local videos, indexes or settings files were absent. The freeze check could not run
there, and the demo was not started. The temporary folder was deleted. A second machine remains
untested.

Two things found: plain `pytest` also collects 3 third-party tests under `index/` (use
`pytest -q -p no:cacheprovider tests`), and the freeze check compares exact bytes, so a new Git
checkout would report differences from line endings.

**Browser check and recording.** `experiments/demo_check/browser_check.js`, headless Chrome,
1440x900, started with 2.28 GB free; server ready after 86.25 s. Record:
`results/demo-rehearsal/browser-check-2026-11-30.json`. The run was stopped part way because the
laptop was critically low on memory.

- Finished: all 10 videos played from the start; 30 questions on the six checklist videos with the
  first result played (start offset 0 to 0.02 s, stop offset -0.07 to -0.03 s); 30/30 thumbnails
  and Diagnostics panels; 2/2 route notes; no failure, page error or outside request; search median
  651 ms, maximum 4,618 ms.
- Finished: video-only recording of the six demo steps, 238 s, in
  `index/demo-recording/backup-demo-2026-11-30.webm` (local, untracked). No person has watched it.
- Not run: 20 questions on the four added videos, and the kill-and-restart check.

**Documents.** Updated `README.md`, `report/draft.md`, `report/demo-script.md`,
`requirements-lock.txt` (header comment only), the results page and the review guide wording.
Rebuilt files are in `report/build/`.

**Tests on the project laptop.** 485 Python tests passed under `tests/`; 8 interface tests and the
type check passed; freeze check 0 differences; `git diff --check` clean.

**Open.** A person plays the demo with sound and watches the recording; team review of the report;
setup on a second machine; the unfinished browser checks; commits.
