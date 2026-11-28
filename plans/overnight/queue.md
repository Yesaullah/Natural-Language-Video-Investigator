# Unattended work queue

Created 2026-11-28 (PKT). A scheduled Claude Code task (`vi-overnight-build`, hourly) works through this file while the maintainer is away. This file is the only memory shared between runs. Project root: `D:\AI Engineering\Project`.

## Authorization

The maintainer answered on 2026-11-28, before going to sleep:

- Work: "plan this yourself in a progressive way, such that if possible more and more work gets done."
- Modal: "I approve all the runs right now, if any doc or whatever needs to change, you may change it."
- Git: the maintainer commits manually. Laptop: plugged in, lid open.

The limits under "Rules" were chosen by the planning session. They narrow that approval. A run may not widen them.

## Run protocol

1. If every queue item is `DONE` or `BLOCKED`, write nothing, disable the scheduled task `vi-overnight-build` if a tool for that is available, and stop.
2. Lock: read `index/overnight/lock.json`. If its `heartbeat` is less than 45 minutes old, another run is active: stop at once without reading more files. Otherwise write `{"started": "<ISO time>", "heartbeat": "<ISO time>", "item": "<id>"}`. Refresh `heartbeat` before and after every long command and at least every 20 minutes. Delete the lock when the run ends cleanly.
3. With the lock taken, check for other project Python jobs (`Get-CimInstance Win32_Process -Filter "name='python.exe'"`, showing process id and command line). Tool servers running from the `uv` cache are not project jobs; ignore them. If a project job is running, record it in the log, leave it alone, and continue with work that loads no models (O5, O7, the code parts of O4, document and UI work). Check again before starting any model-loading command.
4. Read `AGENTS.md`, the top of `EXPERIMENTS.md` (through "Next implementation steps" plus the newest two entries), the top section of `video_investigator_plan.md`, this file, and the last 60 lines of `plans/overnight/log.md`. Read other files only as the current item needs them.
5. Before the first edit: run `git log --oneline -1`. If `HEAD` is still `bfa36be`, the maintainer's checkpoint commit did not happen. Copy `vi app tests scripts plans data results ui\src ui-contract` and the root `.md`, `.ps1` and `.gitignore` files into `index/overnight/backup-<timestamp>/` once, then continue.
6. Take the first item marked `TODO` or `IN PROGRESS`. Before editing an existing file, copy it to `index/overnight/snapshots/<item>/` (keeping its relative path) unless a copy is already there.
7. Finish the item, run the full suite (`.\index\pilot-venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider`; baseline 381 passed), record the result, then go to the next item. Keep going until the queue is finished or the session ends.
8. Leave the work resumable at all times. Mark the item `IN PROGRESS` when starting, and write sub-steps and the next step under it as you go.

## Rules

**Never**

- Run any Git write (add, commit, push, checkout, switch, branch, stash, restore, reset, clean, config).
- Open, copy, index or upload the held-out videos: `ac-02-skate-paris`, `ac-08-farm-drive`, `mx-10-whiskers`, `mx-03-desert-painter`, `sp-04-jimmy-wales`, `sp-02-pale-red-dot`. Never glob `index/team-media/`; name each allowed file.
- Open held-out labels, custodian output, or `index/team-final-dev/review-identity-key.json`.
- Change `data/tl/queries_dev.jsonl` or anything already under `index/team-final-dev/`, `index/team-dev-visual/` or `index/public-calibration/`. These are sealed or recorded by hash. Write new outputs to new directories.
- Change the behaviour of the frozen baseline or candidate. New behaviour is a new variant or module.
- Install packages (pip or npm), use Lovable, publish or share anything outside this laptop, or use any paid service other than Modal as bounded below.
- Delete files you did not create in this unattended work. `codes/` stays as it is.
- Wait for a human. Do not ask questions. If a step is denied or needs a person, mark it `BLOCKED` with the exact reason and continue.

**Modal** (needed for O1, O4, O6 only)

- Setup: `$env:PYTHONPATH = (Resolve-Path index/charades-sta-dev/modal-deps).Path`, `$env:PYTHONUTF8 = '1'`, then `.\index\pilot-venv\Scripts\python.exe -B -m modal run ...`. Add the repo root to `PYTHONPATH` if a script needs it.
- T4 GPU only. No `modal deploy`, no `min_containers`, no keep-warm, short `scaledown_window`, a function timeout on every call, at most 3 workers.
- Cap: 3 GPU-hours total across all runs. Keep the ledger below. When the estimate for a run would pass the cap, do not start it.
- Send only video or audio bytes and index settings. Never labels, queries, transcripts or label hashes. Queries run on the laptop.
- After a run, check `modal app list` shows nothing left running that you started. If the same run fails twice for the same reason, mark the item `BLOCKED`.

**Machine** (7.8 GB RAM)

- One model-loading process at a time. No parallel subagents. Stop every server you start.
- Never reboot, sleep, or change system settings.

**Evaluation honesty**

- Dev videos only. Write each new method's rule, constants and success criterion in `EXPERIMENTS.md` **before** scoring it on the 32 dev rows. Tune nothing after seeing scores without recording it as a new, separately named attempt.
- Report raw hits, accepted hits, false answers and false abstentions together where they apply, and every loss against the comparison arm.
- Blinded completeness review, watching clips, promoting a variant, freezing a configuration and the held-out run belong to people. Prepare material for them and leave the decision open.

## Queue

### O1. Search ten videos in the demo — `TODO`
Plan days 3-4. Index the four unused dev videos: `ac-01-bmx`, `mx-08-outreach-dashboard`, `sp-03-alyssa-wright` (.ogv), `sp-06-david-suzuki`. Reuse the pinned builders and settings (`scripts/modal_charades_captions.py`, `scripts/team_final_inputs.py`, `vi/transcript_pilot.py`); new scripts instead of edits to frozen ones. Outputs under a new `index/demo-extra/`. Add playback proxies, catalog entries, sentence-vector caches and tests. Do not write answers or labels for these videos.
Done when: ten videos load in `app.engine`, one invented query per new video returns playable results, parity and demo tests pass.

### O2. More complete spoken answers — `TODO`
Plan days 5-7. Among existing speech candidates, prefer one that includes the neighbouring sentence holding the reason or requested terms. See "Root-cause code review", the ranking audit (`plans/final-retrieval-ranking-audit.md`) and the completeness result in `EXPERIMENTS.md`. New variant, selectable in the demo, default unchanged.
Done when: paired comparison with candidate and baseline on the same 32 dev rows is recorded (hits, mean IoU, per-query gains and losses, window lengths), and a new blinded A/B packet for completeness is ready in a new directory with a blank judgments sheet.

### O3. Search speech and frames together when the route is uncertain — `TODO`
Plan days 7-9. Define "uncertain" from the query text and available indexes only. Each path keeps its own playback window. New variant; compare with the current router on the same 32 dev rows, with the same report as O2.
Done when: the paired result and a recommendation are recorded. The maintainer picks the arm.

### O4. Live upload path — `TODO`
Task 9 in `plans/demo-app.md` section 7. `scripts/modal_demo_index.py`, `app/uploads.py`, the single `("demo","upload")` provenance source (maintainer approved this change) with a test that it cannot reach the reserved/held-out path, local CPU fallback, `DEMO_ALLOW_MODAL` gate default off, UI states in `ui/src`, rebuild `ui/dist` with the installed packages.
Done when: tests pass and one clip cut from a dev video, 90 s or shorter, indexes through Modal and is searchable. Record the timing.

### O5. Report and demo script draft — `TODO`
`report/draft.md` and `report/demo-script.md`, built only from saved results with links to their artifacts. Include the corrections to the proposal (20 GB GPU, not 24 GB), limits of the evidence, and clearly marked gaps for the held-out numbers. Invent no result.
Done when: every number in the draft traces to a named artifact or `EXPERIMENTS.md` entry.

### O6. Caption comparison — `TODO`
Plan days 9-10, on `mx-02-motion-capture`, `mx-09-fantasy-art`, `mx-08-outreach-dashboard`. Compare a higher token cap, higher input resolution, and an on-screen-text prompt (use OCR only if an OCR tool is already installed or in a pinned Modal image you can build without new local packages). Measure truncation rate and time. Prepare a side-by-side page for a human to judge. No re-captioning of sealed indexes.
Done when: the comparison and the page exist, with a recommendation.

### O7. Abstention proposal and freeze checklist — `TODO`
Plan days 11-12. Document the options (one threshold per source, or never-abstain primary with calibrated secondary) using dev and the existing public calibration only. State the seven-question limit. Draft the freeze checklist and hashing script. Write no freeze file.
Done when: `plans/abstention-proposal.md` is ready for a decision.

### O8. Robustness and polish — `TODO`
In this order: fix the React #418 hydration error; make the nested-duplicate behaviour clear in the UI; rehearse the 30 demo questions again on all variants and record anomalies; add tests for gaps found. Then review the unattended diff for bugs.
Done when: recorded in `EXPERIMENTS.md`.

## After each item

Append to `plans/overnight/log.md` (time, item, what changed, test count, Modal minutes). Add an `EXPERIMENTS.md` entry as `AGENTS.md` requires. Rewrite `plans/overnight/MORNING.md`: what is done, results in plain numbers, what is blocked, what only the maintainer can do, files changed, and the exact Git commands to commit the new work. List any edit to `vi/search/visual_provenance.py` or another frozen-path file under "please review". The GitHub repository is public, so say so next to any command that would push.

## Modal ledger

| Date and time | Item | Command | GPU minutes | Cumulative | Outcome |
|---|---|---|---:|---:|---|
