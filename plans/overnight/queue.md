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

- One model-loading process at a time. No parallel subagents (O10 uses one at a time). Stop every server you start.
- Never reboot, sleep, or change system settings.
- No call that can open an approval prompt. The 15:35 run waited from 17:32 to 23:47 on `preview_start`. Do not use the browser pane, dev servers started through it, or `.claude/launch.json`; start servers from the shell and check pages with HTTP requests and tests. If something can only be checked in a browser, record it as not checked.
- 2026-11-28 23:48: the maintainer asked the interactive session to carry on ("keep working"). It stopped the stuck run, disabled the scheduled task and holds the lock.

**Evaluation honesty**

- Dev videos only. Write each new method's rule, constants and success criterion in `EXPERIMENTS.md` **before** scoring it on the 32 dev rows. Tune nothing after seeing scores without recording it as a new, separately named attempt.
- Report raw hits, accepted hits, false answers and false abstentions together where they apply, and every loss against the comparison arm.
- Since 2026-11-28 15:39 the runs do the reviews, decisions and freeze themselves (see "Delegation" below, which replaces any older wording in this file that leaves them to a person). Label who did the work: write "AI check" or "AI review, not independent" wherever an AI stands in for the human annotator, listener or blind reviewer the plan describes, and say what was not covered (for example, "frames and transcript checked, audio not heard"). Never present AI output as a human label or judgment.

## Delegation

The maintainer wrote on 2026-11-28 at about 15:39: "do not put anything under me except for the commits, I will only review the work you will do." Give the maintainer no tasks other than Git commits. Make decisions yourself, record the reason, and make each one easy to reverse for the person reviewing it. All "Never" rules still apply.

## Queue

### O1. Search ten videos in the demo — `DONE`
Done 2026-11-28 16:25 (run of 15:35): see the O1 entry in `EXPERIMENTS.md`. Parity was extended to the four new videos rather than restricted.
Plan days 3-4. Index the four unused dev videos: `ac-01-bmx`, `mx-08-outreach-dashboard`, `sp-03-alyssa-wright` (.ogv), `sp-06-david-suzuki`. Reuse the pinned builders and settings (`scripts/modal_charades_captions.py`, `scripts/team_final_inputs.py`, `vi/transcript_pilot.py`); new scripts instead of edits to frozen ones. Outputs under a new `index/demo-extra/`. Add playback proxies, catalog entries, sentence-vector caches and tests. Do not write answers or labels for these videos.
Done when: ten videos load in `app.engine`, one invented query per new video returns playable results, parity and demo tests pass.

### O2. More complete spoken answers — `DONE`
Done 16:33: `candidate-complete` added (default unchanged); 8/24 vs candidate 9/24; packet at `index/overnight/packets/o2/`, key `index/overnight/keys/o2-arm-key.json`.
Plan days 5-7. Among existing speech candidates, prefer one that includes the neighbouring sentence holding the reason or requested terms. See "Root-cause code review", the ranking audit (`plans/final-retrieval-ranking-audit.md`) and the completeness result in `EXPERIMENTS.md`. New variant, selectable in the demo, default unchanged.
Done when: paired comparison with candidate and baseline on the same 32 dev rows is recorded (hits, mean IoU, per-query gains and losses, window lengths), and a new blinded A/B packet for completeness is ready in a new directory with a blank judgments sheet. O10 fills it.

### O3. Search speech and frames together when the route is uncertain — `DONE`
Done 16:37: `candidate-both` 7/24 vs candidate 9/24; recommendation: do not adopt; packet at `index/overnight/packets/o3/`, key `index/overnight/keys/o3-arm-key.json`.
Plan days 7-9. Define "uncertain" from the query text and available indexes only. Each path keeps its own playback window. New variant; compare with the current router on the same 32 dev rows, with the same report as O2.
Done when: the paired result and a recommendation are recorded, with a blinded packet for O10. O11 picks the arm.

### O4. Live upload path — `DONE`
Done 17:05: a 90 s dev clip indexed through Modal in 101 s and was searchable; local fallback tested on a 20 s clip (170 s). Gate off by default. See the O4 entry in `EXPERIMENTS.md`.

Sub-steps: (a) provenance line and tests; (b) Modal script; (c) app/uploads.py, server routes, contract; (d) UI and rebuild; (e) tests; (f) one real 90 s dev clip through the app.
Task 9 in `plans/demo-app.md` section 7. `scripts/modal_demo_index.py`, `app/uploads.py`, the single `("demo","upload")` provenance source (maintainer approved this change) with a test that it cannot reach the reserved/held-out path, local CPU fallback, `DEMO_ALLOW_MODAL` gate default off, UI states in `ui/src`, rebuild `ui/dist` with the installed packages.
Done when: tests pass and one clip cut from a dev video, 90 s or shorter, indexes through Modal and is searchable. Record the timing.

### O5. Report and demo script draft — `DONE`
Done 17:08: `report/draft.md` and `report/demo-script.md`. Pending sections are marked in the draft; O6, O7 and O9-O12 update it when they finish.
`report/draft.md` and `report/demo-script.md`, built only from saved results with links to their artifacts. Include the corrections to the proposal (20 GB GPU, not 24 GB), limits of the evidence, and clearly marked gaps for the held-out numbers. Invent no result. List every protocol deviation, including AI checks used in place of human ones; update the draft after O9-O12.
Done when: every number in the draft traces to a named artifact or `EXPERIMENTS.md` entry.

### O6. Caption comparison — `DONE`
Done 00:01 (11-29): no arm passes the rule; keep the current setting. AI check of 24 windows, details in `EXPERIMENTS.md`. Page for a human: `index/overnight/o6/page.html`. No more Modal runs.
Sub-steps: rule written in `EXPERIMENTS.md`; probe; full run; side-by-side page; AI check; record. Outputs: `index/overnight/o6/` (frames, captions, page, key; not for Git), `results/o6-caption-compare/` (counts only).
Plan days 9-10, on `mx-02-motion-capture`, `mx-09-fantasy-art`, `mx-08-outreach-dashboard`. Compare a higher token cap, higher input resolution, and an on-screen-text prompt (use OCR only if an OCR tool is already installed or in a pinned Modal image you can build without new local packages). Measure truncation rate and time. Prepare a side-by-side page for a human to judge. No re-captioning of sealed indexes.
Done when: the comparison and the page exist, with a recommendation.

### O7. Abstention proposal and freeze checklist — `DONE`
Done 17:32: `plans/abstention-proposal.md` (choice: never-abstain primary, frozen threshold secondary), `scripts/freeze_record.py` for O12.
Sub-steps: options and rule in `EXPERIMENTS.md`; dev counts per option; `plans/abstention-proposal.md`; freeze checklist and hashing script. Started while O6 ran on Modal.
Plan days 11-12. Document the options (one threshold per source, or never-abstain primary with calibrated secondary) using dev and the existing public calibration only. State the seven-question limit. Draft the freeze checklist and hashing script. Choose one option and record why; O12 writes the freeze record.
Done when: `plans/abstention-proposal.md` states the options and the choice.

### O8. Robustness and polish — `DONE`
Done 00:20 on 11-29: #418 fixed, repeat note, 300 rehearsal searches with 0 errors and 0 rule breaches, upload clean-up fix; details and known issues in `EXPERIMENTS.md`.
In this order: fix the React #418 hydration error; make the nested-duplicate behaviour clear in the UI; rehearse the 30 demo questions again on all variants and record anomalies; add tests for gaps found. Then review the unattended diff for bugs.
Done when: recorded in `EXPERIMENTS.md`.

### O9. Check the demo answers — `DONE`
Done 00:34 on 11-29: AI check in `results/o9-answer-check/` (30 questions: 7 correct, 8 partly, 8 wrong, 6 correctly weak, 1 false confident); one question replaced; demo script revised. Not independent, audio not heard.
For the 30 rehearsal questions in `plans/demo-app.md`, compare each returned top window with frames sampled from it and its transcript. Mark correct, partly correct, wrong or cannot tell. Replace questions the footage does not support, keeping the originals on record.
Done when: an "AI check" table is saved under `results/` and the demo script uses it.

### O10. Completeness review of the O2 and O3 packets — `DONE`
Done 00:38 on 11-29: `results/o10-completeness/` (O2 3 complete against 3; O3 candidate 3 against `candidate-both` 0). AI review, not independent, audio not heard; reviewed by the main session, not a subagent.
Use one fresh subagent at a time, given only the packet, its media and the blank sheet: no arm key, predictions or scores. This is the only subagent use allowed.
Done when: filled sheets and counts are recorded as "AI review, not independent, audio not heard".

### O11. Choose the variants — `DONE`
Done 00:40 on 11-29: default stays `candidate`; see `EXPERIMENTS.md`.
Apply the success criteria written before scoring. Keep the current default when a criterion is not met or the evidence is inconclusive. Settle `candidate-compact` as default or not the same way. Frozen baseline and candidate behaviour stays unchanged and selectable.
Done when: the choice, its evidence and the one-line change that reverses it are in `EXPERIMENTS.md`.

### O12. Freeze record — `DONE`
Write a new freeze record under `index/overnight/freeze/` with the chosen configuration, thresholds, model revisions, index and code hashes. Put a readable copy in `plans/freeze-record.md`. Leave the held-out label hash as pending.
Done when: the hashing script reproduces the record.

Done 00:40 on 11-29: `index/overnight/freeze/freeze-2026-11-29.json`, readable copy `plans/freeze-record.md`; `--check` reported 0 differences.

### O13. Held-out evaluation — `BLOCKED`
No held-out labels file is recorded in this workspace, and the runs must not search for one. The run is one-time and cannot be undone, so no unattended run starts it. The report states that held-out results are absent and gives dev results only.

## After each item

Append to `plans/overnight/log.md` (time, item, what changed, test count, Modal minutes). Add an `EXPERIMENTS.md` entry as `AGENTS.md` requires. Rewrite `plans/overnight/MORNING.md`: what is done, results in plain numbers, what is blocked and why, decisions made and what to review, protocol deviations (AI work standing in for human work), files changed, and the exact Git commands to commit the new work. List any edit to `vi/search/visual_provenance.py` or another frozen-path file under "please review". The GitHub repository is public, so say so next to any command that would push.

## Modal ledger

| Date and time | Item | Command | GPU minutes | Cumulative | Outcome |
|---|---|---|---:|---:|---|
| 2026-11-28 15:40 | O1 | `modal run -m scripts.demo_extra_modal::build_demo_extra --system B2` (estimate 8) | 8 | 8 | failed after 3.2 min wall: sp-03 `.ogv` strict decode; ac-01 and mx-08 results saved |
| 2026-11-28 15:47 | O1 | same command, resume (sp-03 derived copy, sp-06) (estimate 6) | 6.5 | 14.5 | all four B2 indexes published (minutes estimated from worker wall time plus idle) |
| 2026-11-28 15:52 | O1 | `modal run -m scripts.demo_extra_modal::build_demo_extra --system B3` (estimate 18) | 14.5 | 29 | all four B3 indexes published; app stopped (minutes estimated from per-call wall time plus 40 s idle per worker) |
| 2026-11-28 16:50 | O4 | `modal run -m scripts.modal_demo_index::index_clip` (estimate 4) | 0.7 | 29.7 | failed: frame image lacks a package the clip writer imported; app `ap-Abt3uMZoMUte1ASBGnttYt` stopped (app lifetime as upper bound) |
| 2026-11-28 16:51 | O4 | same, after the import fix (estimate 4) | 1.3 | 31 | 90 s clip indexed; app `ap-z3JimuQQF4FhkorfHPa2zY` stopped (app lifetime as upper bound; T4 used for frames only; the CPU speech worker, about 64 s, is billed but outside the GPU cap) |
| 2026-11-28 17:16 | O6 | `modal run -m scripts.modal_caption_compare::probe` (estimate 7) | 11.4 | 42.4 | 12 windows per arm; C and E out of memory at batch 12, ran at 6; app `ap-fdpqzqt2gO9edOkYDmmwwh` stopped (228 s wall times 3 containers as upper bound) |
| 2026-11-28 17:22 | O6 | `modal run -m scripts.modal_caption_compare::full` (estimate 85; C and E every other window) | 92.3 | 134.7 | all 15 outputs saved by 17:50; app `ap-cf66U55jbvyTCCuSbonZ2A` completed, `modal app list` empty (1845 s wall times 3 containers as upper bound) |
