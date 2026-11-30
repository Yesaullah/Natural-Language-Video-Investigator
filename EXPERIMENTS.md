# Experiment log and session handoff

Last updated 2026-12-01.

Follow the [active project strategy](video_investigator_plan.md) and [labeling assignments](plans/team-video-labeling.md).

**Next work (updated 2026-11-30):** queue items O1 to O12 are done; see the [morning report](plans/overnight/MORNING.md). O13, [the one held-out run, is done](#held-out-evaluation-run-once-no-first-result-hit-on-24-answerable-questions-2026-11-29-about-2349-pkt): the frozen baseline hit 0 of 24 answerable questions at rank one. Open: the maintainer reviews and commits; the team reviews the report; a person plays the demo steps with sound. The held-out result is final. [Reranker attempt 1](#reranker-attempt-1-result-candidate-rerank-fails-criterion-a-default-stays-candidate-2026-11-29) is scored: 12/24 against 9/24 with one candidate hit lost, so it fails its rule and the demo default stays `candidate`.

**Earlier next work (2026-11-27, superseded where it differs):** follow the [two-week plan](video_investigator_plan.md) at the top of the project plan. Build the demo app first, then improve spoken-answer completeness and speech-plus-frame search on dev only, re-freeze, and run the held-out evaluation once. The earlier instruction to run the held-out evaluation with the current baseline and its 0.9908 threshold is withdrawn. The [custodian handoff](plans/final-retrieval-heldout-handoff.md) still governs how the one run is done. The active demo-app plan is [plans/demo-app.md](plans/demo-app.md); its status is in the [implementation milestones entry](#demo-app-implementation-milestones-2026-11-27): the backend, UI and tests are built, confidence bands are being recalibrated, and the next step is the browser end-to-end check and rehearsal (Task 8), then Tasks 9-10 after approval.

The [four-video team transfer plan](plans/team-dev-real-visual-retrieval.md) has a completed first comparison. Eight-second B2 hit 5/16 answerable queries and B3 hit 1/16. Both returned results for all eight verified negatives.

## Current state

- On 2026-12-01: a 20-slide [evaluation deck](#evaluation-slide-deck-published-2026-12-01) is published privately. The team has not yet reviewed or rehearsed it.
- On 2026-11-30: the [one held-out run](#held-out-evaluation-run-once-no-first-result-hit-on-24-answerable-questions-2026-11-29-about-2349-pkt) is done. The frozen baseline hit 0/24 answerable questions at rank one, gave 12/12 false answers when never abstaining, and accepted nothing at its frozen threshold.
- On 2026-11-29, before the held-out run: the demo searches ten dev videos with five selectable variants (default `candidate`), upload is off by default, the [freeze record](plans/freeze-record.md) names the frozen baseline for the held-out run, the held-out evaluation has not been run, and the full suite passed 472 tests (488 after the reranker attempt, which was not adopted). The bullets below describe earlier states.
- The team roster contains 30 videos. The saved [manifest](data/tl/manifest.json) splits them into 10 dev, 8 calibration, and 12 test videos. Local media live in `index/team-media/`. The [dev labels](data/tl/queries_dev.jsonl) contain 32 rows. Eight are the original interview judgments on SP-01 and SP-07. The other 24 are the reviewed, AI-assisted labels in the [frozen four-video snapshot](index/team-dev-visual/frozen-queries-dev.jsonl).
- The spoken-search pilot can return an answer highlight and a longer playback window. On SP-01, the best tested playback pipeline hit 3 of 4 labels at IoU 0.5, versus 0 of 4 for B1 alone. The team used SP-01 to design and inspect the refinements, so this result is exploratory. SP-07 tested the same playback rules on a second interview and also reached 3 of 4 versus 0 of 4 for B1 alone. The revised speech comparison uses the public NMSQA evidence below.
- A local role-and-name playback experiment improved SP-07 q04 to 0.592 IoU and preserved the seven other windows. It reached 3/4 on SP-01 and 4/4 on SP-07. The candidate awaits a fresh dev check.
- On 191 questions across 12 fresh NMSQA dev passages, baseline B1 scored 0% versus 1.760% for B0 at rank one and IoU ≥ 0.5. B1 returned a window for every question, and window length alone precluded a hit on all 191. The inputs and combined report are under `index/nmsqa-dev-comparison/`.
- On the same frozen sample, B1's top-ranked indexed passage contained a full reference span for 164/191 questions and supported a possible timed-word hit at IoU ≥ 0.5 for 169/191.
- Fixed DistilBERT extraction reached 136/191 from B1's top passage and 141/191 from its top three at IoU ≥ 0.5. Both variants beat the saved public diagnostic baselines. The paired top-three gain was 2.62 percentage points with a 95% interval of 0.00 to 5.13 points.
- The frozen top-three extractor with existing playback rules hit 2/4 on SP-01 and 4/4 on SP-07. SP-01's first-reason-for-hope question regressed when the original B1 candidates omitted the passage containing the short answer. SP-03 is outside the selected label set.
- The human-recorded NMSQA test split is downloaded and validated under `index/nmsqa-human-test/`. The frozen manifest contains 171 questions, 171 full recordings and 267 answer spans.
- Human-test evaluation completed locally on all 171 questions. At rank one and IoU ≥ 0.5, B0 scored 0.684%, B1 scored 1.170% and B1 with frozen top-three DistilBERT extraction scored 60.819%.
- B2 frame search and synthetic dev evaluation are implemented. The controlled query for the 8-second frame returned `[8, 9)` with the correct JPEG. B2 predictions agreed across the three fixture CLI runs.
- B3 caption search and synthetic dev evaluation are implemented. The controlled sanding query returned `[10, 18)` with the sanding caption, and the three CLI runs reproduced all nine ordered B3 predictions.
- Revised M4 evaluated B0, real B2 and real B3 on all 70 Charades-STA dev queries across 30 videos. Raw rank-one recall at IoU ≥ 0.5 was 12.70%, 1.43% and 21.43%, respectively. The first full run, paired bootstrap and playback audit are linked below.
- The B2 playback follow-up reproduced the M4 frame scores and predictions. Grouped out-of-fold fixed-width playback hit 36/70, compared with 21/70 for neighbor-aware growth and 1/70 for original B2. Eight-second fixed width is the development playback choice.
- Normal B2 search and evaluation now support `fixed-8s`. Standalone and combined real CLI runs each exactly reproduced all 70 saved fixed-width predictions. Classical remains the default.
- Baseline retrieval is implemented under [vi/search](vi/search/README.md). Word-timed indexing is in `scripts/modal_transcript_pilot.py` and `vi/transcript_pilot.py`. The experimental word-span ranker is in `vi/search/word_spans.py`. The SP-01 and SP-07 QA and playback scripts live under the local artifact directory listed below.
- A fresh checkout needs the maintainer's saved changes and local artifacts to reproduce the exact runs. At this update, some source and dataset files were still in the working tree. Git writes belong to the maintainer.

## Resume in a new chat

Start in `D:\AI Engineering\Project` and read `AGENTS.md` and this log. Inspect the working tree with read-only Git commands. The full regression command is `python -B -m pytest -q -p no:cacheprovider`.

The [paired release report](index/team-final-dev/paired-report.json) and [blinded packet](index/team-final-dev/review/index.html) are ready. The follow-up full suite passed **228 tests**. The local identity-playback comparison below is historical.

## Next implementation steps

Have an independent reviewer fill the [blinded judgments sheet](index/team-final-dev/review/judgments.csv). The [calibration audit](plans/final-retrieval-calibration-audit.md) records exact public data gaps, route counts and the verified-media handoff. The [ranking audit](plans/final-retrieval-ranking-audit.md) records the five recoverable misses for future diagnostic work. The 30 Charades-STA calibration IDs and 60 test IDs remain reserved.

## Experiment history

### Evaluation slide deck published, 2026-12-01

**Request.** A slide deck for the project evaluation, for a 15-minute slot with a demo, with title-slide
names and student IDs, speaker notes with a suggested speaker split, and a look unlike a standard
AI-made deck. The AI session chose the content.

**Inputs.** The local, Git-ignored `evaluation-pack/files/` (study guide, demo script, report PDF),
[the report draft](report/draft.md), [held-out counts](results/heldout/aggregate.json),
[ranking and type values](results/report/extra-metrics.json) and
[the manifest](data/tl/manifest.json). No search, evaluation or model run was performed. Held-out
material in the deck is aggregate counts only.

**Result.** Twenty slides, 12 main and 8 backup, in a private
[slide artifact](https://claude.ai/artifact/WBzQ6zbVns4TDxB588YXMy) (version 11). The owner shares it
from its Share menu. Speaker names and timings are suggestions. Headline numbers were checked against
the saved result files; many backup figures come from the study guide and report draft.

**Checks.** All 20 slides were rendered once locally in headless Chromium and viewed. Overflow and
wording problems on `testing`, `b-types`, `b-dev`, `b-qa` and `next` were then fixed, and `next` had two
later note edits; these fixes were not rendered again. The deck has not been presented or rehearsed.
No project code changed and no tests were run.

**Local-only files.** Slide sources and preview scripts (`deck/`, `preview/`, `img/`) are in the AI
session's temporary scratch folder, which cleanup can remove. The published artifact holds the slide
files.

**Next open step.** The team reviews the slides, confirms the speaker split, checks them against any
course rubric or template (none was found in the project), and rehearses with the demo.

### Held-out evaluation run once: no first-result hit on 24 answerable questions, 2026-11-29 (about 23:49 PKT)

**Run.** The maintainer ran `experiments/heldout/run_heldout.py` and pasted its counts line into the
AI session; recorded on 2026-11-30. The runner writes the release freeze only after `RUN` is typed at
a prompt listing three conditions (originals checked with sound by a second person, no search yet run
with these questions, labels final). No separate statement that no search had been run is recorded.
Frozen system: baseline, threshold 0.9908270025851997, rank-one IoU at least 0.5, six videos,
36 questions.

**Counts, as printed:**

```json
{"primary_never_abstain": {"positives": 24, "negatives": 12, "false_answers": 12, "false_abstentions": 0, "raw_hits": 0, "accepted_hits": 0}, "secondary_at_frozen_threshold": {"false_answers": 0, "false_abstentions": 24, "accepted_correct_hits": 0, "positives": 24, "negatives": 12, "raw_hits": 0}}
```

| Operating point | First-result hits | Correct answers kept | False answers | False abstentions |
|---|---:|---:|---:|---:|
| Primary: never abstain | 0/24 | 0/24 | 12/12 | 0/24 |
| Secondary: frozen threshold | 0/24 | 0/24 | 0/12 | 24/24 |

**Reading.** The first result matched no answerable question. The 12 false answers and 0 false
abstentions follow from never abstaining, since every question received a result. The threshold
accepted none of the 36. The exact 95% interval on 0/24 is 0 to 14% and ignores that questions cluster
in six videos. For description only, the same system hit 6/24 on dev (6/16 on the four newer videos,
0/8 on the two interviews). The cause on held-out data has not been examined. Only the baseline was
scored, so this says nothing measured about the candidate, the demo default or the reranker.

**Final.** One run. No rerun, retuning or label change.

**Artifacts** in `%USERPROFILE%\Documents\vi-heldout\out` (private; the AI session read file hashes,
sizes and times only):

| File | Saved (PKT) | SHA-256 |
|---|---|---|
| `heldout-inputs.json` | 29 Nov, about 23:09 | `4f6ea1ce2ced0c17e5f5ff57eb67fc77293a5e7e254444809191cebae2e7f991` |
| `release-freeze.json` | 29 Nov 23:47:45 | `949d1c3323d55a77cdddd2b970e00f22a695989bef64f7bc78a776c16c76c6ee` |
| `heldout-report.json` | 29 Nov 23:49:21 | `ae397c080dce6c4ae25a3172684bc14a72cade1ffbebe812eabc96cc1a9464e6` |

The labels hash is inside `release-freeze.json` and stays with the custodian. The counts are saved in
`results/heldout/aggregate.json`.

**Next.** Review and commit. Optional: the custodian may print only the route-by-label counts, which
the handoff lists as shareable, from the private report. Any further diagnosis that reads the report or
labels needs the maintainer's approval and cannot change this result.

### Held-out prepare finished after a media path mismatch, 2026-11-29 (about 23:09 PKT)

**Failure.** The 15:26 prepare run published the `sp-02` and `sp-04` frame indexes and the `ac-02`
transcript, then exited 1 at 16:03 with `Visual media or split provenance mismatch` on the `ac-02`
frame index (`index/overnight/heldout-prepare/prepare-20261129-152639.err.log`).

**Cause.** The frozen check compares the whole video record, path included. The frame indexes for
`ac-02`, `ac-08` and `mx-03` store `D:/AI Engineering/Project/index/team-media/...` (built by the
first run); `mx-10`, `sp-02` and `sp-04` store `index/team-media/...`. A read-only comparison of the
six stored records with current ones showed `path` as the only difference, so media hashes and
durations match. No single `--media` value fits all six.

**Decision and deviation.** The new `experiments/heldout/prepare_recorded_paths.py` replaced the
documented `scripts.team_final_holdout prepare` command. It calls the same frozen `build_inputs`
with `dataset=team`, `split=test` and protocol `index/team-final-dev/protocol.json`, and passes each
video the path its index recorded. Before writing the write-once file it repeats the scoring stage's
artifact comparison for B1 and B2. No frozen file or published index was edited, and no frame index
was rebuilt. The `ac-02` transcript stores the relative path while its frame index stores the
absolute one; the transcript check compares media hash and duration only. Rebuilding three indexes
with one path form (about an hour) was the alternative.
`index/overnight/heldout-prepare/run_prepare.ps1` now launches the new script, so it no longer runs
the documented command.

**Result.** The run from 22:55:15 to 23:09:07 PKT exited 0, was not stopped by the watchdog (lowest
logged free commit 2.02 GB), verified B1 and B2 for all six videos and wrote
`%USERPROFILE%\Documents\vi-heldout\out\heldout-inputs.json`, SHA-256
`4f6ea1ce2ced0c17e5f5ff57eb67fc77293a5e7e254444809191cebae2e7f991`. Logs:
`index/overnight/heldout-prepare/prepare-20261129-225515.*.log`. The old `.building-*` directories
are left in place.

**Checks.** `python -B experiments/heldout/run_heldout.py --check-only` exited 0: 0 differences from
the freeze record, labels OK (36 rows; the runner reads the file and prints counts only), all six
media reserved before calibration and unused in it, and the rehearsal reached the model load without
searching. No release freeze or report exists.

**Next.** The one-time run. The custodian confirms that no search has been run with these questions
(still missing from the record), then runs `python -B experiments/heldout/run_heldout.py` from the
repository root in their own terminal and types `RUN`. Record the printed counts here.

### Setup guide, results page and report copies, 2026-11-29 (about 14:50 PKT)

Done while held-out preparation ran. No model was loaded and nothing under `vi/`, `scripts/` or
`app/` changed.

- `README.md`: setup, data needed, run and test commands. It says a clean-machine setup is untested.
- `requirements-lock.txt`: 60 packages read from the `index/pilot-venv` metadata; a fresh install is
  untested.
- `experiments/dashboard/build_dashboard.py` writes `report/dashboard.html` from `results/` and from
  report tables 4.1 and 4.2. Aggregate numbers only. Its held-out section reads
  `results/heldout/aggregate.json` if present. Palette check passed in light and dark. The page has not
  yet been rendered and viewed.
- `experiments/report/build_report.py` writes `report/build/report.docx` and `report.html` (run with
  the base Python, which already has python-docx and markdown-it; nothing installed).
- Open: render checks, report corrections from the running fact check, PDF copy.

### Held-out prepare restarted, custodian statements and Modal approval, 2026-11-29

**Requests.** The maintainer asked the AI session to finish the remaining work unattended, to run the held-out evaluation itself, allowed Modal runs ("modal runs are allowed for you"), and asked for scheduled reminders if a usage limit interrupts.

**Decision, prepare runs on the laptop.** `scripts/team_final_holdout.py prepare` has no remote path, the frozen frame configuration is CPU (a GPU build changes its hash; GPU reuse is limited to the public calibration set), and the protocol says to build missing frames on CPU. The Modal approval was therefore not used for held-out media.

**Launch, 14:39:42 PKT.** The frozen `prepare` command (protocol `index/team-final-dev/protocol.json`, output `%USERPROFILE%\Documents\vi-heldout\out`, media `index/team-media`) started as a hidden background process through the new local script `index/overnight/heldout-prepare/run_prepare.ps1`, which logs there and stops the job if free commit memory falls below 0.25 GB, or below 0.5 GB on three checks. It opens no labels. A first launch a few seconds earlier was stopped and relaunched so the job does not depend on the AI session's shell. At launch: 7.2 GB free commit, battery 51% and not charging; Windows hibernates at 5%. Published video indexes are skipped, so a rerun is safe. The old `.building-*` directory for `mx-10` is left in place.

**Custodian statements, from chat.** The verifier is Shahzain. The maintainer states that Shahzain watched the original videos with sound and that the labels are final. The maintainer's earlier statements: Shahzain did not work on the project, and the maintainer sat with them during the check. The "yes" answered a question that also named q05, q06 and one answerable question per video. **Still missing:** a statement that no search has been run with these questions. The scoring run waits for it.

**Reminders.** Two session-only one-shot jobs, 29 November 19:37 and 30 November 00:43; they are lost if the app closes.

**Next.** Wait for `heldout-inputs.json`; check it and the media reservation; then the one-time run, only after the missing statement.

### Held-out prepare stopped by an unclean restart, 2026-11-29

**State, checked about 14:25 PKT.** No `prepare` process is running. Windows logged low virtual memory at 10:02 and 10:07 (the prepare process at about 7.9 GB), an unclean shutdown at 11:23:42 and a boot at 11:35 (Kernel-Power 41, bugcheck code 0). The cause is not established. Under `%USERPROFILE%\Documents\vi-heldout\out`, by file names only: frame index directories are published for `ac-02-skate-paris`, `ac-08-farm-drive` and `mx-03-desert-painter`; `mx-10-whiskers` has only a `.building-*` directory; nothing yet for `sp-02` or `sp-04`; no `transcripts` folder, `heldout-inputs.json`, release freeze or report. The published directories were not opened or verified. The label file exists at its default path and was not opened.

**Checks.** The freeze check reported 0 differences. Free then: 1.85 GB RAM, 6.7 GB commit; the battery was discharging at 55%.

**Next.** With the maintainer's approval, restart `prepare` on the laptop CPU as the only heavy process, on mains power with other large applications closed. It keeps published indexes. Then the custodian runs `experiments/heldout/run_heldout.py` once.

### Frozen code committed; prepare still running, 2026-11-29

**Commit.** The maintainer committed the code at 09:34 PKT as `9f52422`. A read-only comparison found all 83 hashed code files, the catalog, the manifest and `run_demo.ps1` in it with the frozen text: 64 byte-identical, 18 differing only in line endings, 4 frozen with mixed line endings (one CRLF line each). The working files of those 4 match the [freeze record](plans/freeze-record.md), which now notes this. Run the held-out evaluation from the current working files, without a new checkout. The records commit (`EXPERIMENTS.md`, `plans`, `report`, `results`) was not yet made.

**Prepare at 09:37.** Still running since 08:57. One frame index published (`ac-02-skate-paris`); `ac-08-farm-drive` building since 09:18. Free commit 0.56 GB, free RAM 0.48 GB; the process held 7.3 GB private with 0.4 GB resident, so it is paging heavily. Next: when it exits, run `experiments/heldout/run_heldout.py --check-only`.

### Held-out label verification: custodian statement, 2026-11-29

**Statement.** The custodian said in chat: the person who verified the labels did not work on this project, and the custodian sat with that person and verified the labels. This is the evidence for the independent verifier in the [handoff](plans/final-retrieval-heldout-handoff.md); no AI session saw the verification. For the report: the custodian, who is also the project lead, took part in it. The statement does not say whether the originals were played with sound; the runner asks the custodian to confirm that before scoring.

**Order of events.** The label file's last save time is 08:26 PKT (file metadata only), after the [freeze record](plans/freeze-record.md) of 00:40, and later freeze checks reported 0 differences.

**Prepare progress at 09:32.** The first video's frame index was published (253 rows; image embedding 1,164 s). Memory was nearly exhausted: 24.0 of 24.7 GB committed, the prepare process holding 7.4 GB. At that rate the six frame indexes alone need about two hours, and transcription follows. A run that stops can be started again and keeps published indexes.

### Held-out labels pass the format check; custodian runner written, 2026-11-29

**Labels.** The custodian ran the session's `check_labels.py` on `%USERPROFILE%\Documents\vi-heldout\queries_test.jsonl` and pasted the output `OK: 36 labels` (durations from `data/tl/videos.csv`). The check covers the format, the time ranges, the question assignment and differing author and verifier names. It cannot show that the verifier watched the originals or had no tuning access. No AI session has opened the file.

**Runner.** [experiments/heldout/run_heldout.py](experiments/heldout/run_heldout.py) replaces the handoff's freeze and run commands, which need PowerShell 7 (not installed). It is outside the frozen folders. Order: refuse if a report exists; freeze-record check; label check; media check; lock check; pass the proposed release freeze to the real run stage and stop before any model loads; ask the custodian to type `RUN`; write `release-freeze.json` once; run `scripts.team_final_holdout run` (baseline, threshold 0.9908270025851997); print counts with `scripts.abstention_options`. `--check-only` stops before the confirmation. Reconciliation: the handoff and the [freeze record](plans/freeze-record.md) agree on system and threshold; the never-abstain counts come from the saved report without a second search.

**Media check.** `index/public-calibration/ytcommentqa/reserved-inventory.json` matches the calibration report's `reserved_sha256` and its scope says it fingerprinted all six held-out originals. The runner requires each prepared file hash to be in that list and absent from the calibration videos. It has not yet run on the real files.

**Dry run.** 19 cases, 0 failures, on invented labels and an invented input attestation in a temporary folder, with the search stage never reached and the scoring and count commands replaced by stubs. The freeze-record check inside it passed. Script: `dry_run_heldout.py` in the session scratchpad.

**Not done.** `prepare` has not started: the maintainer asked that the Python job from another project finish first (it was running at 08:37; about 1.1 GB RAM free). No release freeze or report exists. No full test suite was run this session. Next: `prepare` into `%USERPROFILE%\Documents\vi-heldout\out` from `index/team-media`; the maintainer commits the frozen code and the runner ([commands](plans/overnight/MORNING.md#git-commands-to-commit)); the custodian confirms the verification (or records a deviation) and runs the runner once.

**Prepare started.** The other job had been gone for five one-minute checks at 08:56:51. `scripts.team_final_holdout prepare` started on the laptop CPU at about 08:58 (protocol `index/team-final-dev/protocol.json`, media `index/team-media`, about 28 minutes of video, 0.89 GB RAM free and 4.08 GB commit free at the start). It opens no labels and uses no Modal. It had not finished when this line was written.

### Held-out queries reported received, labels not yet checked, 2026-11-29

The custodian reports having the 36 held-out queries. No AI session has opened or searched for them. The file path, format, timestamps and independent verification have not been reported. A local self-check was written in the session scratchpad (`check_labels.py`): it runs `heldout_labels` with the durations in `data/tl/videos.csv` and hides query text and timestamps in its messages. It was tested only on made-up rows (a valid set passed; missing verification, out-of-range time, bad type, byte-order mark, `late=true` and a missing row failed). The held-out evaluation has not run. Next: the custodian saves the labels outside the repository, gets them verified and passes the check, then the prepare, freeze and single run in the [held-out handoff](plans/final-retrieval-heldout-handoff.md), reconciled with the [freeze record](plans/freeze-record.md).

### Reranker attempt 1 result: `candidate-rerank` fails criterion (a), default stays `candidate`, 2026-11-29

**Verdict.** 12/24 rank-one hits against the candidate's 9/24, with one candidate hit lost (`sp-01-jane-goodall` q02). Criterion (a) of the [rule written before scoring](#reranker-attempt-1-candidate-rerank-rule-and-success-criterion-written-before-scoring-2026-11-29) requires more hits **and** no candidate hit lost, so it fails. The demo default stays `candidate` and the attempt ends: no second model, passage format or score mix, no completeness review of the changed rows (criterion (b) not reviewed), no change under `vi/`, `scripts/` or `app/`, and no new freeze record.

**Download.** The maintainer approved the six files named in the rule ("Yes, download"). `python -B -m experiments.rerank.rerank fetch` downloaded them without an access token into `index/pilot-model-cache/hub` (ignored by Git), 91,815,758 bytes, from `cross-encoder/ms-marco-MiniLM-L6-v2` revision `233902d25c440f23af6f7d6e94d2946bac0bee0a`; the weights matched SHA-256 `821d1aa69520101d6e0737f78a042ae25b19e5cb9160701909d10434f4aeb0ae`.

**Run.** One scored run, 01:22 PKT, `HF_HUB_OFFLINE=1` and `TRANSFORMERS_OFFLINE=1`: `python -B -m experiments.rerank.rerank score results/rerank-attempt1`. Python 3.13.13, torch 2.8.0+cpu, transformers 4.57.1, float32, 4 threads. Model load 1.42 s (including the weight hash); reranking 2.24 s for the 15 spoken rows (median 0.135 s, maximum 0.300 s per row); 75 pairs, 0 truncated.

| 32 dev rows (24 answerable, 8 unanswerable) | Baseline | Candidate | `candidate-rerank` |
|---|---:|---:|---:|
| Rank-one hits at IoU 0.5, of 24 | 6 | 9 | 12 |
| Mean rank-one IoU | 0.251 | 0.320 | 0.406 |
| Top-five hits, of 24 | 6 | 14 | 14 |
| Accepted correct, raw | 6 | 9 | 12 |
| Accepted correct at 0.9908270025851997 | 2 | 2 | 2 |
| False answers, raw / threshold, of 8 | 8 / 0 | 8 / 0 | 8 / 0 |
| False abstentions, raw / threshold, of 24 | 0 / 18 | 0 / 18 | 0 / 18 |
| Rank-one window, all rows, s: mean / median / min / max | 27.8 / 8 / 5 / 199 | 8.03 / 8 / 0.6 / 16.58 | 10.05 / 8 / 5 / 21.77 |
| Rank-one window, 15 spoken rows, s: mean / median / min / max | 50.3 / 29 / 5 / 199 | 8.07 / 9.07 / 0.6 / 16.58 | 12.38 / 13.54 / 5 / 21.77 |

| Compared with | Gained | Lost |
|---|---|---|
| Candidate | `mx-02-motion-capture` q03, `mx-09-fantasy-art` q03, `sp-01-jane-goodall` q03, `sp-07-noam-chomsky` q02 | `sp-01-jane-goodall` q02 |
| Baseline | `mx-02` q03, `mx-09` q02, `mx-09` q03, `sp-01` q03, `sp-07` q01, `sp-07` q02 | none |

**The 11 changed first windows** (seconds; IoU with the labeled interval; "rank" is the new first window's rank under the candidate):

| Row | Gold | Candidate window, IoU | Reranked window, IoU | Rank |
|---|---|---|---|---:|
| `sp-01` q01 | 51–56 | 43.23–53.47, 0.193 | 43.23–56.77, 0.369 | 3 |
| `sp-01` q02 | 60–71 | 60.91–70.47, 0.869 | 60.91–82.68, 0.445 | 3 |
| `sp-01` q03 | 250–261 | 256.90–267.02, 0.241 | 247.28–264.28, 0.647 | 3 |
| `sp-01` q04 | 271–328 | 43.23–56.77, 0 | 39.88–53.47, 0 | 3 |
| `sp-07` q02 | 69–80 | 53.86–62.93, 0 | 65.47–79.22, 0.703 | 2 |
| `sp-07` q03 | 122–129 | 141.21–141.81, 0 | 65.47–73.02, 0 | 3 |
| `sp-07` q04 | 236–241 | 233.74–250.32, 0.302 | 236.68–250.32, 0.302 | 2 |
| `mx-02` q03 | 79–88 | 40.01–44.55, 0 | 76.35–90.73, 0.626 | 5 |
| `mx-02` q05 | unanswerable | 40.01–44.55 | 158.32–169.97 | 4 |
| `mx-09` q03 | 110.3–120.6 | 111.95–114.49, 0.247 | 111.95–120.57, 0.837 | 3 |
| `mx-09` q06 | unanswerable | 271.52–276.62 | 276.67–292.27 | 5 |

**Observations (not grounds for another attempt).** The reranked first windows are longer: of the 15 spoken rows 10 got longer, 1 shorter and 4 kept the same length. All four gains and the loss came with a longer window. In the lost row the new window still contains the whole labeled interval, but at 21.8 s its IoU is 0.445; under the registered measure it is a miss. The two changed unanswerable rows did not alter any false-answer count, since the rule keeps the candidate's confidence. A model that favors fuller passages is a possible cause of the longer windows; this was not tested. As the rule said, the design was chosen after inspecting these rows, so the gain is exploratory, and a difference of one to three questions on this set is within noise.

**Release flag.** `report.json` records `release_localization_gate_against_baseline: true` (hits added, none lost against the baseline). That is one gate of several. The held-out system stays the frozen baseline: the protocol says to stop tuning after the registered comparison, and an AI review cannot settle the completeness gate.

**Checks.** Rank-one hits (9 and 12) and mean IoU (0.3199 and 0.4064) were recomputed from the saved predictions and the dev labels with separate code. The script checked that top-five hits, confidence, abstention, route and each row's window set are unchanged.

**Artifacts.** [report.json](results/rerank-attempt1/report.json) (SHA-256 `53b29be4496a1e843f27a6271399948126fe7577928388606b5c5a87a764524f`), [predictions.json](results/rerank-attempt1/predictions.json) (SHA-256 `c920371eaf66702f7c41fefee30a1bf220a4ab32f506ca5f03fa750d578afe0c`, quotes automatic transcripts of dev videos), [script](experiments/rerank/rerank.py) (SHA-256 `83249c665aef58f0d1e7d8955d32e54d35e2988d11faf791d648e2ea81089494`).

**Next open step:** none for the reranker. The open project steps are the ones in "Next work" at the top.

### Reranker attempt 1, `candidate-rerank`: rule and success criterion, written before scoring, 2026-11-29

Written 01:10 PKT, after the maintainer asked to try the reranker. No reranker model had been downloaded or run.

**Model.** `cross-encoder/ms-marco-MiniLM-L6-v2`, revision `233902d25c440f23af6f7d6e94d2946bac0bee0a` (Apache-2.0, not gated), a passage relevance model trained on MS MARCO. Six files, about 91.8 MB: `config.json`, `model.safetensors` (SHA-256 `821d1aa69520101d6e0737f78a042ae25b19e5cb9160701909d10434f4aeb0ae`), `special_tokens_map.json`, `tokenizer.json`, `tokenizer_config.json`, `vocab.txt`. Chosen for the laptop: 1.22 GB of 7.8 GB RAM was free when checked, so the 1.19 GB weights of `Qwen3-Reranker-0.6B` were judged unsafe to load and the 2.27 GB `bge-reranker-v2-m3` was ruled out. One model, one attempt: no second model, passage format or score mix if it fails.

**Rule.** Only rows whose candidate route is `spoken` (15 of 32). Each of the saved top five is scored as the pair (query text, that window's `evidence.transcript` text, the full text of its word range). Tokenizer pairs with truncation at 512 tokens; score is the single output logit; float32 on CPU. The five windows are sorted by that score alone, highest first, ties by original rank. No constants. All other rows are unchanged. Result confidence, abstention, route and the set of windows stay the candidate's, so top-five hits cannot change. After a reorder the result confidence still belongs to the candidate's first window; a demo variant would have to disclose or handle that.

**Design provenance.** Chosen after the [miss breakdown](#dev-miss-breakdown-for-the-candidate-2026-11-29) below inspected these rows, so any dev gain is exploratory. Of the 12 answerable spoken rows, the candidate hits 4 at rank one (at risk) and 4 more at rank 2 to 5 (the only reachable gains). The best possible result is 13/24 against 9/24, and a difference of one to three questions on this set is within noise. Visual rows are left out: their only text is short automatic frame captions.

**Scoring.** `experiments/rerank/rerank.py` on the saved [candidate predictions](index/team-final-dev/candidate-predictions.json) (SHA-256 `8ef076f1abbd533d57ec0aa516654f65c0ae4bb7a76ab546ce8969e90c414126`) and [dev labels](data/tl/queries_dev.jsonl) (SHA-256 `788255199bfe45da8a45da0317a9f8eba9a1bc3e5db52cdd378924d6f70d535a`), offline, one scored run. Report, for baseline, candidate and `candidate-rerank`: rank-one hits at IoU 0.5 out of 24, mean IoU, top-five hits, accepted hits at the raw operating point and at the public threshold 0.9908270025851997, false answers out of 8, false abstentions out of 24, per-query gains and losses, rank-one window lengths, rows whose first window changed, truncated pairs and reranking time.

**Success criterion to become the demo default.** All of: (a) more rank-one hits than the candidate (above 9/24) and no candidate hit lost; (b) in an AI completeness review of the changed rows, at least as many complete answers as the candidate and no answerable row that is complete for the candidate only. That review would be AI review, not independent, by a session that has seen the labels. (False answers and false abstentions cannot change by construction.) If either fails, the default stays `candidate` and the attempt ends.

**Held-out system.** Stays the frozen baseline whatever this attempt scores. The frozen release rule in `index/team-final-dev/protocol.json` says a failed gate retains the baseline and "Stop tuning after this comparison". Using any later arm on the held-out run would be a recorded team deviation, and at minimum it would have to pass the release gates against the baseline (one or more added raw rank-one hit, every baseline hit kept, no complete answer lost and no fewer complete answers in total, no more false answers or false abstentions); an AI review cannot settle the completeness gate.

**Freeze.** The code lives outside `vi/`, `scripts/` and `app/`, so the [freeze record](plans/freeze-record.md) stays valid. Adopting the variant in the demo would change those folders and need a new record.

**Build status, 2026-11-29.** [`experiments/rerank/rerank.py`](experiments/rerank/rerank.py) and [its tests](tests/test_rerank_attempt.py) are written; tests use stand-in scorers. A dry run on the saved rows with a scorer that keeps the candidate order, no model loaded, reproduced baseline 6/24, candidate 9/24 and 14 top-five hits, with 15 spoken rows passing the alignment checks and no first window changed. Running `score` before the download stops with a missing-file error and writes nothing. Full suite: 488 passed. Freeze check: 0 differences. **No model has been downloaded and `candidate-rerank` has not been scored.**

**Later the same day:** the download was approved and the one run was scored; see the [result](#reranker-attempt-1-result-candidate-rerank-fails-criterion-a-default-stays-candidate-2026-11-29).

### Dev miss breakdown for the candidate, 2026-11-29

Read-only diagnosis; nothing was searched, scored anew or changed. Inputs: [dev labels](data/tl/queries_dev.jsonl) and [saved candidate predictions](index/team-final-dev/candidate-predictions.json), 24 answerable rows. Each row was classed by its first five saved windows, hit meaning temporal IoU of at least 0.5.

| Class | Rows | Questions |
|---|---:|---|
| Hit at rank 1 | 9 | – |
| Hit at rank 2 to 5 | 5 | mx-02 q03, mx-09 q01 and q03, sp-01 q03, sp-07 q02 |
| Some overlap in the top five, no hit | 4 | ac-03 q04 (IoU 0.49), ac-09 q02, sp-01 q01, sp-07 q04 |
| No overlap in the top five | 6 | ac-03 q02, ac-09 q03, mx-02 q01 and q04, sp-01 q04, sp-07 q03 |

Of the last six, four are frame-routed (two action moments, one add-on name shown on screen, and mx-02 q04, whose first window starts where the labeled interval ends) and two are speech-routed (a 57 s labeled answer and a four-word question). Reordering the saved top five perfectly would give at most 14/24. These rows have now been inspected, so a rule designed from them and scored on them again is fitted to them. Untried directions: a learned reranker over the top five; visual search over short multi-frame spans; reading on-screen text. No method was chosen or run.

### Report and handoff update, 2026-11-29

[Report draft](report/draft.md) updated with the caption comparison, the AI answer check, the AI completeness review, the variant choice, the freeze record and the new rehearsal and Modal figures, from saved results only; nothing was searched or scored. [Morning report](plans/overnight/MORNING.md) rewritten with the commit commands. A scan of the changed files found no tokens or email addresses; the six held-out IDs occur only as names in refusal lists, tests and the queue. No file under `vi/`, `scripts/` or `app/` was changed after the freeze record.

### O12: freeze record, 2026-11-29

**Record.** `index/overnight/freeze/freeze-2026-11-29.json` (local, ignored by Git), SHA-256 `85d03662b2f448f2780d21d5193e965f8a67122c15c445430f26af2dbf068ebe`; [readable copy](plans/freeze-record.md). Written 00:40 PKT by [`freeze_record.py`](scripts/freeze_record.py). It holds the choice (held-out system: frozen baseline; primary: never abstain; secondary: public threshold 0.9908270025851997; match IoU at least 0.5; demo default `candidate`), model revisions, settings-file hashes, 83 code files under `vi/`, `scripts/` and `app/`, and 28 dev index directories.

**Check.** `--check` reported 0 differences right after writing and again after the full suite (472 passed). No held-out file was read.

**Limits.** 28 code files were not committed when it was written, so HEAD `e60e7ad` alone does not contain the frozen code. The hashes describe the files as they are on this laptop; a fresh checkout that changes line endings would show differences. A later change to any hashed file needs a new record under a new name. The readable copy's first line was corrected by hand from "unattended" to "interactive"; the JSON was not edited.

**Pending.** Held-out label hash (custodian), held-out input hash (built after the freeze), a commit containing the frozen code (maintainer), independent verification of the held-out labels.

**Next open step:** maintainer review and commit. O13, the held-out run, stays blocked.

### O11: variant choice, 2026-11-29

**Decision.** The demo default stays `candidate`. Criteria written before scoring were applied as they stand; no constant or rule changed.

| Variant | Criterion written before scoring | Result | Choice |
|---|---|---|---|
| `candidate-complete` | (a) more rank-one hits than candidate, none lost; (b) O10 review: no fewer complete answers, none complete for candidate only | (a) not met: 8 against 9, one loss. (b) met: 3 against 3 | not default |
| `candidate-both` | (a) as above; (b) no more false answers at the public threshold; (c) O10 review as (b) above | (a) not met: 7 against 9, two losses. (b) met: 0 against 0. (c) not met: 0 complete against 3 | not default |
| `candidate-compact` | none was written | It never changes rank one and only removes returned results (27 of 50 rehearsal questions; fewer than three left on 7 of the first 30 in the 27 November offline count), so it cannot add a hit. Its benefit, less repetition, has no measure here | not default (inconclusive) |

Frozen baseline and candidate behaviour is unchanged, and all five variants stay selectable in the demo. The held-out system is a separate choice and stays the frozen baseline under the release rule.

**To reverse.** Pick any variant per search in the interface, with no code change. To change the default, move `default=True` in [`app/variants.py`](app/variants.py) from `candidate` to the chosen entry (the flag set to `True` there and `False` on `candidate`; the app refuses to start unless exactly one is set).

**Next open step:** O12, freeze record.

### O10: AI completeness review of the O2 and O3 packets, 2026-11-29

**AI review, not independent, audio not heard.** 16 rows, 32 clips, judged from the packet words, four sampled frames per clip and the whole-video transcripts. [Rules](results/o10-completeness/rules.md) were written before the arm keys were opened; the SHA-256 of both filled sheets is in [the overnight log](plans/overnight/log.md).

| Packet (8 changed rows) | Candidate complete | New arm complete | Complete for candidate only | Complete for new arm only |
|---|---:|---:|---|---|
| O2, `candidate-complete` | 3 | 3 | none | none |
| O3, `candidate-both` | 3 | 0 | `sp-01-jane-goodall q02`, `sp-07-noam-chomsky q01`, `sp-07-noam-chomsky q04` | none |

No clip was marked uncertain. On O2 the longer windows changed no judgment; `sp-07-noam-chomsky q01`, the candidate's lost IoU hit under `candidate-complete`, was complete in both clips. On O3 the frame windows moved to rank one did not hold the spoken answers.

**Deviations and limits.** The queue asked for one fresh subagent per packet; this session reviewed both itself because it may start subagents only at the user's request. It had already seen the aggregate scores and the O9 answers, knows the window rules (clip length can give an arm away), and four clips appear in both packets. One reading choice: clips ending at "protecting chimpanzees and" were marked incomplete (both arms on O2 and one candidate clip on O3; the lenient reading would raise the O3 candidate count to 4 and leave the choice unchanged).

**Artifacts.** [`results/o10-completeness/`](results/o10-completeness/): `rules.md`, both judgment sheets, `summary.json`. Scripts and contact sheets are local under `index/overnight/o10/`.

### O9: AI check of the demo answers, 2026-11-29

**AI check, not independent, audio not heard.** Rank-one window of the frozen `candidate` for the 30 rehearsal questions, judged from frames of the playback copies and the automatic transcripts, under [rules written first](results/o9-answer-check/convention.md). The reviewer had seen the windows, badges and aggregate dev scores. No labels or query files were opened. This is not an evaluation: the questions are demo examples, many written by AI.

| group | questions | correct | partly | wrong | correctly weak | false confident |
|---|---|---|---|---|---|---|
| all 30 | 30 | 7 | 8 | 8 | 6 | 1 |
| four videos not used in design | 20 | 3 | 4 | 8 | 4 | 1 |
| `sp-01`, `sp-07` (design; not evidence) | 10 | 4 | 4 | 0 | 2 | 0 |

By badge: strong 2 correct and 4 partly of 6, all on the design videos, so nothing is shown about strong badges on new videos; possible 3/3/1 plus 1 false confident of 8; weak 2/1/7 plus 6 correctly weak of 16. Frames route 11 questions: 2/2/4, 2 correctly weak, 1 false confident. The Discord picture question was routed to speech. Several short speech windows end before the answer.

**Changes.** The `ac-03` cheese question had a false premise (no cheese in the video). Replaced by "When does she cut the threads with scissors?" in [`build_catalog.py`](app/build_catalog.py), [`catalog.json`](app/catalog.json) and the [demo plan](plans/demo-app.md); the original stays in the table. The replacement, chosen from frames already seen and judged by a rule written before searching, is correct (311-319 s) with a weak badge, same first window in all five variants. Demo-script step 3 returned the wrong moment and now uses the lace question, picked because it is correct; the [script](report/demo-script.md) says so and gives the picture-question totals.

**Artifacts.** [`results/o9-answer-check/`](results/o9-answer-check/): `convention.md`, `replacements.md`, `replacement-search.json`, `replacement-badge.json`, `ai-check.csv`, `ai-check.md`. Contact sheets and scripts are local under `index/overnight/o9/`. `tests/test_demo_catalog.py` 10 passed. **Next open step:** O10, completeness review of the O2 and O3 packets.

### O8: page error fixed, 50-question rehearsal on all variants, 2026-11-29

Unattended-queue item O8, finished interactively. No labels or evaluation queries were read. **Answer correctness was not checked here**; that is O9.

**Page changes.** React error #418 came from the prerendered shell holding an empty Suspense boundary that the router could replace during hydration; the page route now renders on the client only ([`index.tsx`](ui/src/routes/index.tsx)). A result that overlaps a higher one by more than 80% of the shorter now says so ([`overlap.ts`](ui/src/lib/overlap.ts)); display only, ranking unchanged. Both are in the rebuilt `ui/dist` and listed in [`LOCAL_CHANGES.md`](ui/LOCAL_CHANGES.md).

**Rehearsal.** [`demo_rehearsal.py`](scripts/demo_rehearsal.py) against a local server started offline with uploads off: 30 original plus 20 added-video questions, one first pass on each of five variants and a warm candidate pass (300 searches). 0 errors, 0 empty answers, 321 frame URLs served, 12/12 failure behaviours as expected, 0 breaches of the compact, complete or both rules, and all 60 candidate and baseline responses on the original 30 identical to the 11-27 rehearsal (timings excluded). Free memory before start 2.35 GB (11-27: 3.5); READY took at least 54 s (11-27: about 32 s). Candidate first pass on the 30: median 479 ms, slowest 5.55 s (second question), next 2.66 s; low memory is the likely cause, not verified. Counts: [report](results/demo-rehearsal/rehearsal-2026-11-29.md).

| On the original 30 (first pass) | candidate | baseline | compact | complete | both |
|---|---|---|---|---|---|
| Rank 1 strong / possible / weak | 6 / 8 / 16 | 3 / 7 / 20 | 6 / 8 / 16 | 5 / 9 / 16 | 4 / 8 / 18 |
| Questions with every result weak | 16 | 20 | 16 | 16 | 15 |
| Result pairs overlapping > 80% | 54 | 18 | 0 | 54 | 47 |
| Questions with a window over 40 s | 0 | 15 | 0 | 0 | 0 |

Across all 50: compact removed results on 27; complete moved a different window to rank 1 on 13; both searched speech and frames for 9 questions (all among the original 30) and changed rank 1 on 2. Those 2 are speech questions whose wording lacks the speech cue (Goodall, 1960 chimpanzees; Chomsky, NATO agreement): a "strong" speech window at rank 1 became a frame window. "When does a Discord chat window appear?" is routed to speech by the frozen router.

**Real-page check.** Headless Edge against the real server, three loads: one Goodall question picked from its chip, three expanded cards with thumbnails, the repeat note on rank 2, playback running at 5:27 from `/api/media/`, no console errors, requests to 127.0.0.1 only. The frame on screen shows the interviewer; frames of the playback copy and the original match at four times and both file hashes match the catalog. **Deviation:** the queue says to record browser-only checks as not checked; this one used headless Edge launched from the shell (throwaway profile, 90 s hard limit, no approval prompt, not the browser pane). Its script is temporary and not saved here. No person has looked at the page, and the upload tile was not exercised with a real upload in this item.

**Diff review (AI, same author as most of the code).** No blocking bug found. The one frozen-path edit, [`visual_provenance.py`](vi/search/visual_provenance.py), is the single line approved in [plan task 9](plans/demo-app.md) and has guard tests. Fixed: an upload that failed with an unexpected error (for example an ffmpeg time-out) kept the original file; it is now removed. Left as known issues: (1) registering a finished upload holds the search lock during its warm-up, so other searches wait (the lock also keeps model use one at a time); (2) when an upload becomes ready the page selects it, cancelling a running search and resetting the player, although the tile says other videos stay searchable; (3) the parity check's 150/0 shows the frozen search is unchanged, while the added variants are compared with themselves there and rest on unit tests and the rule checks above.

**Tests.** Full suite 472 passed; UI 8 passed; `tsc` exit 0. After stopping the background task the server process itself was still listening; it was stopped by its process ID and port 8000 confirmed free.

**Artifacts.** `results/demo-rehearsal/rehearsal-2026-11-29.json` and `.md`, [`test_demo_rehearsal.py`](tests/test_demo_rehearsal.py). **Next open step:** O9, check the 30 rehearsal answers against the footage.

### O6 result: no caption arm passes the rule, current setting kept, 2026-11-28

Unattended work, queue item O6, finished interactively about 00:00 PKT on 11-29. Rule and arms are in the entry below, written before any run.

**Run.** Modal T4 probe and full run, 103.7 GPU-minutes (upper bounds), cumulative 134.7 of 180; no app left running. C and E ran every other window (270 of 538) at batch 6 after running out of memory at batch 12. Arm A reproduced all 538 sealed captions exactly (133/133, 234/234, 171/171). OCR reference: Tesseract 5.5.0.

| Arm | Truncated | s per window | Peak GiB | OCR word recall | Correct detail / 24 | Invented text / 24 | Correct and nothing invented / 24 | Rule |
|---|---|---|---|---|---|---|---|---|
| A (current) | 297/538 | 0.941 | 9.76 | 0.079 | 19 | 13 | 9 | reference |
| B | 0/538 | 1.092 | 9.77 | 0.082 | 19 | 14 | 8 | fails detail, invented |
| C | 0/270 | 3.343 | 11.8 | 0.133 | 24 | 12 | 12 | fails time |
| D | 93/538 | 1.516 | 9.97 | 0.107 | 14 | 10 | 5 | fails truncation, detail |
| E | 165/270 | 4.84 | 11.99 | 0.242 | 22 | 14 | 8 | fails truncation, time, detail, invented |

No arm passes, so the recommendation is to keep A. Nothing was re-captioned or adopted. B removes truncation for about 0.15 s more per window but showed no more correct on-screen text in this sample. C had the most correct detail and costs about 3.6 times A's time. The strict count (last count column; declared before the key was opened, does not decide) also passes no arm. It differs on one condition: C gains only 3 windows over A there, so it would fail the detail condition as well as time.

**Limits and deviations.** This is an AI check (Claude) of 24 windows from four frames each, not independent and not the plan's two-member rating of 50 captions. The judging wording was first written during the first video, and edge cases (everyday words, years and generic label words, brand names) were settled during the second and third; all of that was before the key was opened, and the first video's eight windows were rechecked against the final wording with no change. Per-arm truncation and timing figures had been seen before judging. Blinding is weaker than "shuffled" suggests: many A, D and E captions end mid-sentence and D and E add a `Text:` line. Any misspelled quote counts as invented, which keeps that column high for every arm. Locally extracted frames sit 7 ms from the Modal frame times, so sheets match frames within 20 ms. Whether the described actions happen was not judged.

**Artifacts.** [Counts](results/o6-caption-compare/summary.json), [`caption_compare.py`](scripts/caption_compare.py), [`modal_caption_compare.py`](scripts/modal_caption_compare.py). Local only: comparison page for a human to judge at `index/overnight/o6/page.html`, flags in `index/overnight/o6/ai-check.json`, shuffle key in `key.json`, raw captions in `raw/`. **Next open step:** a human can judge the page; adopting any arm would need a new config hash, new index directories and a new evaluation.

### O7: abstention options, rule written before applying any new threshold to dev, 2026-11-28

Unattended work, queue item O7. This was written after reading the seven public calibration confidences by route and already knowing the dev confidence ranges, so it is not blind.

**Options.** (0) Current: one threshold 0.9908270025851997. (1) One threshold per source from the same seven public questions: speech threshold is the next number above the highest confidence of a spoken-route unanswerable question; frame threshold (visual and mixed routes, which use the frame score) is the next number above the lowest confidence that keeps at most 20% of frame-route unanswerable questions answered. (2) Never abstain as the primary result, with option 0 reported as the secondary result.

**Choice rule.** Adopt per-source thresholds only if every source has at least 5 verified public unanswerable questions, the fewest at which the plan's 20% rule allows any false answer. Otherwise choose option 2. Dev counts for all three are reported for description and do not decide the choice. No threshold is fitted on dev.

**Result.** Public unanswerable questions by source: speech 1, frames 2, so option 2 is chosen: never-abstain primary, frozen threshold 0.9908270025851997 secondary. Dev counts (24 answerable, 8 unanswerable; raw hits / accepted hits / false answers / false abstentions): baseline option 0 6/2/0/18, option 1 6/3/3/6, option 2 6/6/8/0; candidate option 0 9/2/0/18, option 1 9/6/1/6, option 2 9/9/8/0. Per-source speech thresholds differ between systems (0.5564, 0.5840) and rest on one question each. The frozen protocol already says to report raw results and call rejection unvalidated when calibration data are inadequate. **Cost of the choice:** on the 12 held-out unanswerable questions the primary result is expected to answer all of them, so the one-in-five promise is not met.

**Artifacts.** [Proposal and freeze checklist](plans/abstention-proposal.md), [dev counts](results/o7-abstention/dev-options.json), [`abstention_options.py`](scripts/abstention_options.py) (also reads primary counts from a private held-out report), [`freeze_record.py`](scripts/freeze_record.py). Suite 464 passed.

### O6: caption comparison, rule written before any run, 2026-11-28

Unattended work, queue item O6 (plan days 9-10). Videos: `mx-02-motion-capture` (133 windows), `mx-09-fantasy-art` (234), `mx-08-outreach-dashboard` (171). No labels, queries or transcripts are used. Sealed indexes are read only and not re-captioned. Already on disk: the frozen setting reached its 48-token cap in 297 of these 538 windows (55%).

**Arms.** Frozen B3 settings except as listed; Qwen3-VL-4B-Instruct revision `ebb281ec70b05090aa6165b016eac8ec08e71b17`, float16, T4, 3 s windows, 1.5 s stride, 4 frames, batch 12, greedy.

| Arm | Long side | Token cap | Prompt |
|---|---|---|---|
| A (current) | 336 | 48 | current |
| B | 336 | 128 | current |
| C | 672 | 128 | current |
| D | 336 | 128 | text-copying |
| E | 672 | 128 | text-copying |

Text-copying prompt, fixed now: "These frames are consecutive moments from a video, in order. In one sentence, describe what happens: who or what is present, what they do, and what changes. Then write \"Text:\" and copy the readable on-screen words exactly as shown, such as titles, menu items and button labels. If no words are readable, write \"Text: none\". Do not guess words you cannot read."

**Run.** A probe of 12 windows per arm on `mx-08` estimates the full run. All 538 windows per arm; if the estimate is over 90 GPU-minutes, C and E use every other window. An arm that runs out of memory at batch 12 is repeated at batch 6, recorded next to its time. A's texts are compared with the stored captions as a harness check. Tesseract (CPU, Modal, apt `5.5.*`) reads the same frames at source resolution as a reference; if its image does not build once, OCR is dropped.

**Judging sample.** 8 windows per video at indices `floor((i+0.5)*n/8)`, i=0..7. The AI reads a sheet with the five captions shuffled per window and no arm names, then opens the key. Blinding is weak because caption length and the Text: line hint at the arm. Per caption: correct on-screen detail (names at least one word or phrase visible in the four frames), invented text (states on-screen text not visible in any of the four frames), unverifiable.

**Recommendation rule.** An arm passes only if all hold: fewer than 2% of its windows reach the cap; no empty caption; mean generation time at most 2.0 s per window on the T4 (the plan's fallback step 5; its 1.0 s gate was set for another card); peak allocated GPU memory at most 15 GiB; in the sample, at least 4 more windows than A with correct on-screen detail and no more windows than A with invented text. Recommend the passing arm with the lowest mean time. If none passes, keep the current setting. OCR word recall is reported but does not enter the rule. The result is a recommendation only: adopting it needs a new config hash, new index directories and a new evaluation. This is an AI check from frames, not the plan's two-member rating of 50 captions.

### O5: report and demo script drafts, 2026-11-28

Unattended work, queue item O5. [Report draft](report/draft.md) and [demo script](report/demo-script.md), written by an AI run from saved results only. [`report_tables.py`](scripts/report_tables.py) counts the saved paired report by labeled question type into [by-query-type.json](results/report/by-query-type.json); nothing was searched or scored again.

**New facts surfaced while writing.** All 64 blinded completeness judgments carry one reviewer name, the team lead, so independence is not established. By question type, the candidate's gain over the baseline is entirely in spoken questions (4/11 against 1/11), and the public threshold abstains on all 11 of them. The router chose the mixed route for none of the 32 rows. Proposal items not delivered: evaluation dashboard, recorded demo backup, full clean-environment setup.

**Checks.** 36 relative links resolve; the draft's numbers were matched against the cited files by a text search, which does not prove each is cited correctly. Full suite 445 passed. Held-out results are marked absent. **Next open step:** O6, caption comparison.

### O4: live upload path, Modal and local fallback, 2026-11-28

Unattended work, queue item O4 (task 9 of [the demo plan](plans/demo-app.md)). Upload is **off by default**. `.\run_demo.ps1 -AllowModal` indexes on Modal; `-LocalUpload` indexes on the laptop. The first 2 minutes of a file are used.

**Built.** [Modal worker](scripts/modal_demo_index.py), [shared guard](scripts/demo_upload_shared.py), [upload manager](app/uploads.py), `POST`/`GET /api/uploads` in [the server](app/server.py), upload tile in the UI, [38 tests](tests/test_demo_uploads.py). One line in the frozen-path file [`visual_provenance.py`](vi/search/visual_provenance.py) adds the single source `("demo","upload")`; a test shows it cannot satisfy the reserved or held-out path.

**Inputs** (cut from the dev video `mx-02-motion-capture`, local under `index/overnight/o4/`):

```powershell
ffmpeg -nostdin -v error -y -i app/media/mx-02-motion-capture.mp4 -t 90 -c:v libx264 -preset veryfast -crf 20 -c:a aac -threads 2 index/overnight/o4/motion-capture-90s.mp4
```

```powershell
ffmpeg -nostdin -v error -y -ss 40 -i app/media/mx-02-motion-capture.mp4 -t 20 -c:v libx264 -preset veryfast -crf 20 -c:a aac -threads 2 index/overnight/o4/motion-capture-20s.mp4
```

**Timings** through the real API, in seconds:

| Run | Clip | Prepare | Index | Open | Total |
|---|---|---:|---:|---:|---:|
| Modal, `upload-28aa88efd099` | 90 s | 10.6 | 80.9 | 9.9 | 101.4 |
| Local, `upload-bd5d2264bbbe` | 20 s | 2.4 | 163.1 | 4.8 | 170.3 |

- Modal frames: 48.3 s wall for 90 rows (model load 12.4, decode 2.65, image embedding 15.0, parity 0.69). Modal speech on a CPU worker: 63.3 s wall (model load 18.2, index 27.9).
- Local: speech about 27 s; frames 96.8 s of image embedding for 20 frames plus 33.2 s parity. Extrapolated, a 120 s clip takes about 10 minutes or more locally, longer than the plan's 5-8 minute estimate. The UI text now says so.
- First Modal attempt (`upload-47afc1a36e16`) failed because the frame image lacks `bm25s`, which an import in the clip writer pulled in. Fixed by importing the hash function from `vi.search.index`; the retry succeeded.

**Searches on the Modal upload (not scored; correctness not evaluated).** "What does the narrator say about the armature?" routed to speech, 0.40 s, top window 54.01-65.27 s. "When does a node tree appear on screen?" routed to frames, 5.66 s, top window 71-79 s. The local upload's visual search returned windows (12,20), (6,14), (2,10).

**AI check of the UI in the browser; audio not heard.** The tile showed, an uploaded video could be selected, searched and played (position about 56 s, no media error). A non-video file gave "This file could not be read as a video." A file named like a held-out video was refused. The console showed the known React #418 error (O8) and the expected 422 responses.

**Decisions and limits.**
- Speech indexing on Modal runs on CPU int8, not the plan's T4 fp16 Whisper, to match the dev indexes and the fitted speech thresholds.
- Held-out videos are refused **by file name only**. The app has no held-out hashes, so a renamed copy would be accepted. Do not enable upload for anyone who holds those files.
- A Modal failure does not fall back to local indexing; local mode is chosen explicitly.
- Uploads require a custom header and a local host name, to block requests from other web pages.
- Uploads get no captions and are never added to `app/catalog.json`. Finished uploads reload at start only when upload is on.
- Modal receives the normalized clip, its technical metadata and the frame settings.

**Artifacts (local, ignored by Git).** `app/uploads/` holds the two finished uploads, the failed one, and an empty folder left by the refused non-video file. `index/overnight/o4/` holds the clips and server logs. `ui/dist` was rebuilt with the real API:

```powershell
Set-Location ui; $env:VITE_USE_MOCK = 'false'; npx --no-install vite build; node scripts/make-static.mjs dist; Set-Location ..
```

Full suite 443 passed; 5 UI tests passed; type check clean. Modal about 2 GPU-minutes, cumulative about 31 of 180; no app left running. **Next open step:** O5, report and demo script draft.

### O3 result: searching both when unsure loses two hits, 2026-11-28

[Report](results/o3-candidate-both/report.json) and [predictions](results/o3-candidate-both/predictions.json). The engine's candidate matched the saved candidate on all 32 rows. 11 of 32 rows were uncertain and 8 changed rank one.

| Measure (32 dev rows, IoU 0.5) | Baseline | Candidate | `candidate-both` |
|---|---:|---:|---:|
| Rank-one hits (24 positives) | 6 | 9 | 7 |
| Mean rank-one IoU | 0.251 | 0.320 | 0.236 |
| Top-five hits | 6 | 14 | 13 |
| Accepted correct, raw | 6 | 9 | 7 |
| Accepted correct, threshold 0.9908 | 2 | 2 | 2 |
| False answers, raw / threshold (of 8) | 8 / 0 | 8 / 0 | 8 / 0 |
| False abstentions, raw / threshold (of 24) | 0 / 18 | 0 / 18 | 0 / 18 |
| Rank-one window, median / mean s | 8.0 / 27.8 | 8.0 / 8.0 | 8.0 / 7.6 |

Against the candidate: no gain, two losses (`sp-01-jane-goodall q02`, `sp-07-noam-chomsky q01`). Against the baseline: one gain (`mx-09-fantasy-art q02`), no loss. All six changed answerable rows are interview questions about speech, and each moved to an 8-second frame window with zero overlap with the labels. The combiner gives both rank-one results the same vote and then prefers the shorter window, so the frame result usually goes first.

**Recommendation and decision.** Do not adopt. Criterion (a) is not met, so the default stays `candidate`. No second attempt was run. The router's speech default is right for these interviews, and a better mixed mode would need a way to compare speech and frame scores, which this project does not have. The variant stays selectable.

**Review packet for O10.** `index/overnight/packets/o3/` (local), arm key `index/overnight/keys/o3-arm-key.json`.

Full suite: 405 passed. **Next open step:** O4, upload path.

### O3 attempt 1, `candidate-both`: rule and success criterion, written before scoring, 2026-11-28

**Rule.** A query is uncertain when it matches neither the router's speech cue nor its visual cue (`SPEECH` and `VISUAL` in `vi/search/release.py`) and the video has both speech passages and frames. For an uncertain query, run the candidate speech search and the candidate frame search and combine them with the existing `mix_candidates` function, which keeps each path's own playback window. All other queries use the candidate unchanged. No new constants. The test uses only the query text and which indexes exist.

**Design provenance.** Motivated by the root-cause review (the router sends cue-less queries to speech) and the label-derived ranking audit (Motion Capture q03 is a misrouted installation question), so any dev gain is exploratory. Known property of the reused combiner: when speech and frame rank one do not overlap, both get the same vote and the shorter window is placed first.

**Scoring.** Run the 32 dev queries through the demo engine, after checking on every row that the engine's candidate matches the saved candidate. Report the same measures as O2, plus the number of uncertain rows.

**Success criterion to become the demo default (applied in O11).** All of: (a) more rank-one hits than the candidate and no candidate hit lost; (b) no more false answers than the candidate at the public threshold 0.9908270025851997; (c) in the O10 AI completeness review of changed rows, at least as many complete answers as the candidate and no answerable row that is complete for the candidate only. Otherwise the default stays `candidate`.

### O2 result: `candidate-complete` fails its rank-one criterion, 2026-11-28

[Report](results/o2-candidate-complete/report.json) and [predictions](results/o2-candidate-complete/predictions.json), built by `scripts/dev_arm_report.py`. The demo engine returned the same candidate windows as the saved predictions on all 32 rows, and the engine's `candidate-complete` windows matched post-processing of the saved rows.

| Measure (32 dev rows, IoU 0.5) | Baseline | Candidate | `candidate-complete` |
|---|---:|---:|---:|
| Rank-one hits (24 positives) | 6 | 9 | 8 |
| Mean rank-one IoU | 0.251 | 0.320 | 0.295 |
| Top-five hits | 6 | 14 | 14 |
| Accepted correct, raw | 6 | 9 | 8 |
| Accepted correct, threshold 0.9908 | 2 | 2 | 2 |
| False answers, raw / threshold (of 8) | 8 / 0 | 8 / 0 | 8 / 0 |
| False abstentions, raw / threshold (of 24) | 0 / 18 | 0 / 18 | 0 / 18 |
| Speech rank-one window, median s (15 rows) | 29.0 | 9.1 | 13.4 |
| Speech rank-one window, mean s | 50.3 | 8.1 | 11.1 |

Against the candidate: no gain, one loss (`sp-07-noam-chomsky q01`, IoU 0.639 to 0.443). Against the baseline: gains `mx-09-fantasy-art q02` and `sp-01-jane-goodall q02`, no loss. Eight rows changed rank one, seven of them answerable. On Fantasy Art q03, the one audited miss the rule could reach, it promoted rank two (110.45-114.49 s, IoU 0.247 to 0.392), which stops at the same question as rank one. The answer-bearing window was rank three, so the miss was not recovered.

**Decision.** Criterion (a) is not met, so the default stays `candidate` whatever O10 finds. No second attempt was run: choosing a different container after seeing these scores would be tuning on the dev labels. The variant stays selectable in the demo.

**Review packet for O10.** `index/overnight/packets/o2/` (local): 8 rows, 16 clips, transcript words, 4 frames per clip, whole-video transcript for context, blank `judgments.csv`. Arm key: `index/overnight/keys/o2-arm-key.json`. Blinding is weak: in every row the new arm's window contains the candidate's, so a reviewer can infer which is longer and new. The reviewer will have frames and machine transcript, not audio.

Full suite: 402 passed. **Next open step:** O3.

### O2 attempt 1, `candidate-complete`: rule and success criterion, written before scoring, 2026-11-28

**Rule.** Post-processor on the candidate's returned results. If rank one is a transcript window, move to rank one the best-ranked other transcript window among the same results whose playback interval contains it (start at or before, end at or after). All other windows keep their relative order. Otherwise nothing changes. No constants. Candidate speech windows are single sentences and adjacent sentence pairs, so a container adds the neighbouring sentence before or after. Result confidence, abstention, route and the set of windows stay those of the candidate.

**Design provenance.** Written after reading the label-derived [ranking audit](plans/final-retrieval-ranking-audit.md), so any dev gain is exploratory. From the audit's bounds, only Fantasy Art q03 is reachable. Jane Goodall q03 (the better window ends earlier than rank one), Noam Chomsky q02 and Motion Capture q03 (disjoint windows) are not, and no rule was added to reach them.

**Scoring.** Apply the registered post-processor to the saved [candidate predictions](index/team-final-dev/candidate-predictions.json), read only, on the 32 dev rows. Check that the demo engine returns the same candidate and `candidate-complete` windows. Report, for baseline, candidate and `candidate-complete`: rank-one hits at IoU 0.5 out of 24, mean IoU, accepted hits at the raw operating point and at the public threshold 0.9908270025851997, false answers out of 8, false abstentions out of 24, per-query gains and losses, and rank-one window lengths.

**Success criterion to become the demo default (applied in O11).** All of: (a) more rank-one hits than the candidate and no candidate hit lost; (b) in the O10 AI completeness review of changed rows, `candidate-complete` has at least as many complete answers as the candidate and no answerable row that is complete for the candidate and not for the new arm. Otherwise the default stays `candidate`.

### Bounded query caches in the demo engine, 2026-11-28

An automated commit security review (a harness hook, not a person) reported that both query-embedding caches in `app/engine.py` were unbounded and keyed on request text. Both are now capped at 1,024 entries (`QUERY_CACHE_SIZE`); queries were already limited to 500 characters. Search results are unaffected. No per-client rate limit was added: the demo server is a local, single-user tool. Demo tests: 75 passed. Reverse by restoring `maxsize=None`. Snapshot: `index/overnight/snapshots/security-cache/app/engine.py`.

### O1: ten searchable demo videos, 2026-11-28

**Inputs.** The four dev videos not yet in the demo: `ac-01-bmx`, `mx-08-outreach-dashboard`, `sp-03-alyssa-wright`, `sp-06-david-suzuki`. All are `dev` in `data/tl/manifest.json` and none is in the human labeling assignment. No labels or queries were read or written.

**Settings.** The frozen team dev B2 and B3 configurations (`index/team-dev-visual/selection.json`, hashes `47e36134...` and `0e837fb4...`) ran on Modal T4 through the pinned worker (`scripts/demo_extra_modal.py`). Only video bytes, video metadata and index settings were sent, so caption embeddings were computed on the laptop CPU. B1 used the pinned builder on the laptop, one video per process (`scripts/demo_extra_index.py`).

**Derived media (decision).** The pinned strict decoder (`-xerror`) rejects `sp-03-alyssa-wright.ogv` because of midstream Theora header packets. All three indexes and playback use one derived copy, `index/demo-extra/media/sp-03-alyssa-wright.mkv`: H.264 CRF 14, audio stream copied, 6050 frames, 251.453 s. Source SHA-256 `1d03ffaba1895b92633ade9f17cf5137664d075bc05d828c9a3fe2c792569ace`, derived `42b4e1ce84ebf6bc98ddfbe24b10f25a3113e1cd2c0bf444fe2eaae9387204f0`. Reverse by removing the id from the demo lists and rebuilding the catalog.

| Video | B1 speech index | B2 frames | B3 captions |
|---|---|---:|---:|
| `ac-01-bmx` | no speech detected | 250 | 166 |
| `mx-08-outreach-dashboard` | 673 words, 19 passages | 258 | 171 |
| `sp-03-alyssa-wright` | 567 words, 13 passages | 250 | 167 |
| `sp-06-david-suzuki` | 465 words, 8 passages | 185 | 123 |

**Results.** The demo catalog lists ten videos and `app.engine` loads them. [Smoke searches](results/demo-extra/smoke-2026-11-28.json): 4 videos x 5 invented questions x 3 variants = 60 searches, each with playable windows inside the video, 0 problems. Parity with the frozen search code: 150 comparisons, 0 mismatches. The parity check now also loads the four extra indexes and applies each variant's post-processor to the frozen side. `app/fits.json` is byte-for-byte unchanged. Full suite: 393 passed (381 before, plus 12 new). A first suite run also collected snapshot copies under `index/overnight/` (now excluded by `index/overnight/conftest.py`) and caught one real failure: the new catalog note contained the word "labels", which an existing leak test forbids. The note was reworded and the test left as it was.

**Limits.** The smoke check does not judge answers. AI check from contact sheets (frames only, audio not heard): the top windows for the two on-screen questions on `sp-03-alyssa-wright` (53-61 s and 61-69 s) do not match where the name caption (about 20 s) and question card (about 30 s) were seen, so they are probably wrong. The questions were written by AI after viewing frames and transcripts, and they were not changed after seeing results. These four videos are now demo-exposed and should not later serve as fresh evaluation videos.

**Modal.** Three runs, about 29 GPU-minutes estimated from worker wall times (cap 180). The first B2 run failed on the `.ogv` decode; two videos' results were saved and reused. No app was left running.

**Next open step.** O2, spoken-answer completeness.

### Unattended build setup, 2026-11-28

**Decision (maintainer).** Work continues unattended on this laptop through an hourly scheduled Claude Code task, `vi-overnight-build`. The maintainer approved the Modal runs in advance and allowed the needed document changes. Git writes remain manual. The planning session bounded Modal to T4 and 3 GPU-hours, with no held-out media, labels or queries sent.

**Inputs and settings.** Queue, rules and ledger in [plans/overnight/queue.md](plans/overnight/queue.md): O1 ten searchable videos, O2 spoken completeness, O3 speech-plus-frame search, O4 upload path, O5 report draft, O6 caption comparison, O7 abstention proposal, O8 polish. `.gitignore` now excludes `app/media/`, `app/uploads/`, `ui/dist-real/` and `.playwright-mcp/`.

**Results.** Full suite 381 passed in 113.31 s before any unattended work. Modal CLI 1.6.4 (from `index/charades-sta-dev/modal-deps`) is logged in; no apps were running. Constraints seen: 7.8 GB RAM with 0.9 GB free at check time, lid close puts the laptop to sleep, Pro plan weekly usage 71% with reset about 01:00 PKT on 29 November.

**Next open step.** The maintainer commits the current tree, then the scheduled task starts O1. Results appear in `plans/overnight/MORNING.md`.

**Update, 15:39 PKT.** The maintainer committed (`e60e7ad`, not pushed) and the first run started O1. The maintainer then decided: "do not put anything under me except for the commits, I will only review the work you will do." Reviews, answer checks, variant choice and the freeze record moved into the queue (O9-O12). This replaces the earlier statements that those wait for people. AI work standing in for human work must be labelled as such and listed as a protocol deviation. The held-out evaluation (O13) stays blocked: no labels file is recorded in this workspace, the runs may not search for one, and the one-time run is not started unattended.

### Demo app verification and rehearsal, 2026-11-27

**Decision.** Keep the re-derived confidence bands as a development heuristic. Keep `candidate` as the default variant. Add a non-default `candidate-compact` variant (done, wo-variant) to address nested duplicate transcript windows.

**Inputs and settings.** `app/fits.json` bands from saved dev candidate predictions only (labels, judgments and query text not used). Rehearsal: 30 example questions x candidate cold, baseline cold and candidate warm (90 searches) on the six dev videos, server started with `run_demo.ps1`. Browser end-to-end on the real API.

**Results.**

- Bands verified (wo-bands2): transcript strong >= 0.55, possible >= 0.45; frame strong >= 9.4, possible >= 5.0, kept. Rank-1 strong/possible/weak: transcript 5/5/5 of 15, frame 7/6/4 of 17. Rank-5 transcript 0/3/12 of 15. Frame z saturates near 9.54, so 4 of 17 rank-5 frame results are still strong. Baseline speech z runs lower, so baseline skews weak. Dev-only, includes the exposed sp-01 and sp-07; a development heuristic, not a calibrated probability.
- UI patches (wo-wire2), recorded in `ui/LOCAL_CHANGES.md`: duplicate no-speech banner removed, raw error code hidden, 500-character input cap with counter, compact empty player strip so Play is above the fold at 1280x800. React #418 hydration error remains unresolved and cosmetic. The Developer menu duplicate was a false alarm.
- Browser end-to-end on the real API passed: Play started at the target start (20.82 s) and paused 0.05 s before the end (31.17 vs 31.22), only host 127.0.0.1, no Google Fonts requests.
- Rehearsal: 90 searches, no errors, no zero-result queries. `run_demo.ps1` printed READY about 32 s after launch with 3.5 GB free (the script warns below 6 GB). Cold candidate took_ms min/median/max 2/382/1172, warm 1/2/6, cold baseline 3/7/16. Rank-1 bands for candidate: 6 strong, 8 possible, 16 weak. All 186 frame URLs returned 200 image/jpeg. Failure statuses 404/400/422/206/416 behaved as designed. Correctness was not verified (no labels, videos not watched).
- Latency difference: the 3-10 s first-query times in the milestones entry were taken while the machine was low on memory; the rehearsal run was much faster. Memory pressure or first-use effects are the likely cause; this is not proven.
- Anomalies: candidate returns nested near-duplicate transcript windows (54 of about 300 within-query pairs overlap more than 80%, for example Goodall "second reason for hope" ranks 1-3). Baseline windows reach 54 s. 16 of 30 candidate queries are all-weak, including all five origami questions; none is all-strong.
- Server change: `index.html` and the SPA fallback are sent with `Cache-Control: no-cache` to avoid a stale UI after rebuild; hashed assets keep default caching. Test added in `tests/test_demo_api.py`.

**Artifacts.** `results/demo-rehearsal/rehearsal-2026-11-27.json` and `.md`, "Band calibration" and "Rehearsal results" in [plans/demo-app.md](plans/demo-app.md), `app/fits.json`, `ui/LOCAL_CHANGES.md`.

**Blockers.** Tasks 9-10 need maintainer approval for each Modal run and a review of the `("demo","upload")` provenance line. `candidate-compact` is done: it runs the unchanged candidate search, then drops any window overlapping an already-kept window by more than 0.8 of the shorter duration (temporal rule only, strict >). Measured offline on the saved rehearsal: of 30 queries, 10 keep 5 results, 4 keep 4, 9 keep 3, 7 keep 2 (7 of 30 fall below 3 results, on mx-09, sp-01, sp-07). Default and baseline outputs are unchanged. Full suite 381 passed (one existing variants test updated to expect three variants).

**Next open step.** Maintainer review of `candidate-compact` as the demo default; manual verification of the 30 rehearsal questions by watching the clips (Day 3); Tasks 9-10 after approval; maintainer Git actions listed in plans/demo-app.md.

### Demo app implementation milestones, 2026-11-27

**Decision.** Sonnet work orders implemented the demo app and the lead reviewed each result. Confidence bands were found wrong on live output and were re-derived from saved dev predictions (Task 8a); the result is recorded in the verification entry above.

**Inputs and settings.**

- Package install into `index/pilot-venv` (maintainer approved): fastapi 0.165.0, uvicorn 0.54.0, starlette 1.10.0, python-multipart 0.0.34.
- Lovable: one `create_project` call. The initial message carried only the UI spec, API contract shapes and invented sample data (no real transcripts, captions, queries, frames or labels). The first build cost 16.6 credits.
- Parity check `app.parity_check`: Engine against frozen LocalSearches, 6 videos x 5 example questions x 2 variants = 60 cases, float tolerance 1e-9.
- Latency probe on laptop CPU, 4 torch threads. Live server run through uvicorn.

**Results.**

- Parity: 60/60 identical, 0 sentence-vector cache misses, route counts per variant spoken 18, visual 11, mixed 1. The first two attempts failed with OSError 1455 (paging file too small) while loading SigLIP beside another large Python job. After the maintainer closed that job the run passed without `use_pread`.
- Cold start (peak working set 3404 MB): process start to both models loaded 38.7 s (Qwen 16.4 s, SigLIP 13.5 s); opening six videos 8.2 s.
- Candidate query first / new-text / repeat in ms: lacemaking 10748/2475/10, origami 1773/1326/6, motion-capture 9385/6661/2, fantasy-art 755/677/3, goodall 708/999/3, chomsky 813/689/5. Baseline numbers (9-35 ms) are not cold latencies because candidate ran first and warmed the query caches. The slow candidate rows were first frame-path queries and were not profiled.
- Live server: ready about 60 s after launch. Uncached queries took 4.6 s (sp-01 speech), 3.0 s (mx-02 visual) and 1.1 s (ac-09 frames).
- Live checks: `/api/videos` lists the six dev videos. A speech question on frame-only ac-09-origami returns route requested=spoken used=visual with the no-speech notice. Baseline frame ranks 2-5 are about 1-2 s wide against 8 s for candidate, which supports candidate as the default.
- Tests: `tests/test_demo_*` pass (121 in the four non-engine files at 15:30). The full suite had 367 passed at the Task 4 hand-off.
- Finding: the placeholder confidence bands (transcript 2.0/1.0, frame 3.0/1.5) were wrong on live output. A correct sp-01 answer was labelled weak and all five mx-02 frame results were strong. Task 8a re-derived cut-offs from saved dev candidate predictions with labels unused: `app/fits.json` bands transcript 0.55/0.45, frame 9.4/5.0, since verified (see the verification entry above). See "Band calibration" in [plans/demo-app.md](plans/demo-app.md).
- Lovable UI: the static output works with `ui/dist`. Remote Google Fonts were replaced with bundled @fontsource-variable fonts. React hydration error #418 is cosmetic. ESLint reports 288 prettier-format errors (`npm run lint` hangs; use `eslint src`). `npm audit` reports 0 vulnerabilities. No Supabase or analytics.
- Incident: the maintainer rebooted the laptop at 15:28 and killed two running Sonnet work orders (wo-bands, wo-wire). They were relaunched after verifying disk state.

**Artifacts.** `app/dto_models.py`, `ui-contract/` (`openapi.json`, 15 synthetic mocks, `validate_mocks.py`), `app/build_catalog.py`, `app/make_proxies.py`, `app/catalog.json`, `app/fits.json`, `app/media/<id>.mp4` (six H.264 proxies), `app/engine.py`, `app/variants.py`, `app/parity_check.py`, `app/confidence.py`, `app/media.py`, `app/dto.py`, `app/server.py`, `run_demo.ps1`, `tests/asgi_client.py`, `tests/test_demo_{contract,catalog,engine,dto,api}.py`, and `ui/` (Lovable project 259e75ff-581b-4421-8df7-bd827cb0033a, commit ff4db1d25c0fc43a19aad8d20e53ab001a3f688b, TanStack Start built to static files in SPA mode; see `ui/LOCAL_CHANGES.md`).

**Blockers.** Tasks 9 and 10 (Modal live upload, indexing more videos) need the maintainer's approval for each Modal run and a review of the proposed `("demo","upload")` provenance line in `vi/search/visual_provenance.py`. Not started. The browser end-to-end check and rehearsal checklist (Task 8) are in progress.

**Next open step.** Finish the Task 6b browser end-to-end and the Task 8 rehearsal, then Tasks 9-10 after approval.

### Demo app plan, 2026-11-27

**Decision.** Build the demo as a FastAPI backend plus a Lovable-built React UI, served as static `ui/dist` by FastAPI. The `candidate` variant is the default and `baseline` stays selectable. The app uses an explicit six-video allow-list for the dev videos and never globs `index/` or `index/team-media/`, which also hold the held-out videos. All six videos play through H.264 playback proxies. Confidence shows as per-route bands (Strong, Possible, Weak) from each route's standardized score, not as probabilities, and not through the 0.9908 threshold. Sonnet subagents implement the work and the lead reviews each result.

**Corrections found during planning.**

- Only 4 of the 6 dev videos have speech. `ac-03` is `no_audio` and `ac-09` is `no_speech`, so speech-style questions on them route to frames and the UI must say so.
- `sp-01` and `sp-07` have no caption index, so their cards show no caption.
- `scripts/modal_transcript_pilot.py` uses an L4, a hard-coded `input.webm` and a single `VIDEO_ID`. It cannot take an arbitrary upload as is.
- The pinned frame config is float32. Live-upload SigLIP indexing must stay float32; fp16 applies to Whisper only.
- `check_real_video` in `vi/search/visual_provenance.py` accepts only `team/dev` and `charades-sta/dev`. Uploads need a reviewed `("demo","upload")` source.
- No latency measurements exist yet. The plan's timings are estimates.

**Inputs.** Read-only review of `vi/search/release.py`, `scripts/team_final_dev.py`, `scripts/team_final_inputs.py`, `index/team-final-dev/inputs.json`, and caption and transcript samples of the four dev videos. No code, labels or indexes changed; held-out data not opened.

**Blockers and approvals.** Installing `fastapi`, `uvicorn` and `python-multipart` into `index/pilot-venv` needs maintainer approval. The `("demo","upload")` provenance line needs maintainer review. Every Modal run and the Lovable project creation need maintainer approval.

**Artifact.** [plans/demo-app.md](plans/demo-app.md).

**Next open step.** Task 1, environment and latency probe: measure cold load, first-query and warm-query times for SigLIP and Qwen on laptop CPU.

### Root-cause code review of retrieval quality, 2026-11-27

Read-only review of `vi/search/` and the saved `index/team-final-dev/*-predictions.json`. No code or labels changed; held-out data not opened. Findings, in priority order:

1. **Window growth is scale-dependent.** `extract_windows` grows while `bin >= alpha * peak` on z-scored bins. A synthetic check gave a 1 s window for a negative peak `[-1.2,-0.9,-0.5,-0.6,-1.0,-1.1]` and a 4 s window for a flat weak-positive timeline. This single mechanism accounts for the 1/70 result for classical B2, 0/191 for B1 on NMSQA, the 3 s median fused window and baseline speech windows of 81 s and 199 s. Fixed-8s B2 sidesteps it by coincidence: the Charades mean gold length is 8 s.
2. **Confidence is not comparable across routes.** In the saved baseline predictions, every speech confidence (`expit(z)`) lies in 0.567–0.679 for both positives and negatives, while frame confidence spans 0.0009–1.0. The single public threshold of 0.9908 therefore rejects every spoken answer unconditionally. That is the cause of 18/24 false abstentions.
3. **The router defaults to speech.** `spoken or (not visual and speech)` sends every query without a visual keyword to the transcript when audio exists. The baseline uses one modality per query and never fuses. Captions serve only as evidence text.
4. **Captions are truncated.** 296/840 team B3 captions hit the 48-token cap; plan gate Y6 is under 2%.
5. **Several misses are boundary near-misses.** Lacemaking q04 scored IoU 0.49. Motion Capture q04 returned a window adjacent to gold.
6. **No demo app or GPU benchmark exists.** There is no `vi/api`, `vi/ui`, `results/env.json` or `bench.json`. Everything ran on CPU int8 or Modal T4.

Next step: the maintainer chooses which fixes to implement (window extraction, router, per-route confidence, re-captioning, demo UI).

**Corrections after a second review.** The 8-second frame result is real development evidence. The frame was inside gold for 39/70 queries, fixed width recovered 35 of them, and all five folds selected 8 s; it is not a coincidence. Of the 18 false abstentions, 12 were transcript winners, which the threshold can never accept, and 6 were frame winners below it. The 70/76 Charades routing count came from a simulation. Motion Capture q04 playback starts just after gold ends. The blinded completeness review (baseline 14/24 complete, candidate 11/24) shows the main speech problem is answer completeness, not only window length.

**Decision, 2026-11-27 (maintainer).** Do not run the held-out evaluation with the current frozen baseline. Improve on dev only, freeze a new configuration, then the custodian runs the six held-out videos once. Timeline is two weeks. Compute is Modal T4 for indexing and live demo indexing, with laptop CPU query-time search over pre-indexed videos as the offline fallback. Do not send label files to Modal. Order of work: (1) demo app over the indexed dev and unlabeled videos; (2) prefer speech candidates that contain the complete reason or terms; (3) search speech and frames together when the route is uncertain, keeping each path's own playback windows, and compare against the current router on the 32 dev rows; (4) small caption comparison on T4 (token cap vs resolution vs OCR); (5) decide abstention, re-freeze, then run the held-out evaluation once.

### Frozen public thresholds fitted and verified, 2026-11-27

The seven reviewed YTCommentQA originals supplied all six effective route and answerability cells after indexing, with four positives and three negatives. Fitting separately under the frozen pooled false-answer rule produced the same threshold for both systems, `0.9908270025851997`. On the public pilot both systems rejected all three negatives and all four positives, and both had zero raw and zero accepted rank-one IoU ≥ 0.5 hits. Applying the locked thresholds to the saved team dev predictions rejected all eight negatives, abstained on 18 of 24 positives and retained two correctly localized answers for each system. Before thresholding, baseline and candidate had 6/24 and 9/24 raw hits. The pilot is sparse and this operating point trades substantial coverage for rejection.

The [calibration report](index/public-calibration/ytcommentqa/calibration.json) has SHA-256 `25a7a8b092027e6e1decf78670d5504ed001403f543e14689183eae813629b4e`. The [independent check](index/public-calibration/ytcommentqa/calibration-check.json) has SHA-256 `34616bc88326b8f68720e093a43ddc6abfee53fb041d910471137cabfff7b139`. It recomputed both operating points, verified that the previous representable threshold fails the public rule, and matched both frozen dev prediction hashes. `git diff --check` passed. Retain the baseline because the candidate failed completeness. Hand the exact threshold to Yesaullah for the private freeze and one held-out run. Held-out questions and labels were not opened.

### Full public calibration indexes, 2026-11-27

The original local CPU yogurt job completed in 7,867.95 s. Its full B1/B2 artifacts reopened with 1,674 timed words and 662 frames, and row 1659 routed to mixed. Indexed the remaining six reviewed public originals on the existing private Modal workers using the pinned B2 float32 models on T4 and the pinned CPU int8 Whisper and Qwen settings for B1. Remote calls received public media and index configuration. Labels, queries and threshold fitting stayed local. An initial Modal attempt failed because dependency installation followed the local source mount. Reordering the image steps resolved that error. The completed run published six B1 and six B2 indexes. The full local suite passed 232 tests in 205.54 s. The local frozen fit reused all seven built index pairs.

### Verified reserved-source disjointness, 2026-11-27

Verified the seven reviewed calibration videos against the workspace reservation. Rehashed all 60 local reserved videos, confirmed that all six assigned held-out originals are present, and checked exact IDs and hashes. Fingerprinted 420 pairs using three-second grayscale frame samples. Inspected the sole flagged pair and found different title cards, Liquor.com and Blender Animation Studio. An initial multithreaded Theora pass emitted decoder errors. Reran all six Theora files with one decoder thread and checked sample counts against duration. The rerun found zero flags. The [reserved inventory](index/public-calibration/ytcommentqa/reserved-inventory.json) records the checks, coverage limits and hashes. Reserved Charades clips outside the workspace were compared through their declared source IDs and documented recording provenance. Held-out questions and labels were not opened. Full indexing and threshold fitting remain pending.

### Completed public calibration review intake, 2026-11-27

Recorded Yesaullah's absence judgments on YTCommentQA rows 1757 and 777. The actual preflight accepted seven rows and returned provisional counts of 1/1 mixed, 2/1 spoken and 1/1 visual positives/negatives. Compared the seven sources against 333 workspace reserved identifiers and 243 distinct recorded media hashes, including hashes from 60 local video files. No exact overlap. The [draft inventory](index/public-calibration/ytcommentqa/reserved-inventory-draft.json) lists its scope and awaits the custodian's source and content disjointness confirmation. Full yogurt indexing was still running at the last check. No thresholds were fitted.

### Additional public calibration judgments, 2026-11-27

Recorded Yesaullah's positive reviews of rows 148, 1299 and 1252 in the public review CSV. Used the released 14.54–31.14 s caption bounds for row 148, which encloses the word confirmed around 20 s. Used 59–72 s and 243–259 s for rows 1299 and 1252 as supplied. Row 532 moved to answer found because the user screenshot shows both settings. Matched the screenshot to the local MP4 and checked legible sampled frames within 254–258 s. Row 1757 remains ambiguous pending full-with-sound confirmation. Downloaded and hash-attested spoken backup 777, exact source ID `AcU-mqeFzzY`, 138.994 s. Preflight accepted five reviewed rows and found two missing cells, spoken and visual negatives. Full yogurt indexing and custodian disjointness verification remain open. No threshold was fitted.

### Local calibration intake and fitter, 2026-11-27

Retrieved 11 shortlisted public YTCommentQA originals using the same downloader as the yogurt media. FFprobe confirmed audio and video in all 11, and each duration matched the source metadata within one second. The [media inventory](index/public-calibration/ytcommentqa/shortlist-media.json) records parent IDs, exact local paths, durations and hashes. The [review sheet](index/public-calibration/ytcommentqa/verified-review.csv) carries Yesaullah's prior absence judgment for row 1659. The [five-check queue](plans/final-retrieval-calibration-audit.md#local-calibration-review-queue) prioritizes the remaining route and class combinations and gives targeted playback bounds for the positives.

Added `scripts/team_public_calibration.py` to check review and media inputs, require matching original query text and a custodian-supplied reserved identity inventory, check route coverage on pinned indexes, and use the existing per-system threshold fitter. Added YTCommentQA to the explicit public source list and tested the intake and report contract. Real preflight accepted one provisionally mixed negative and found five missing route and class cells. The baseline retains its frozen selection. No threshold or held-out result was produced. The full yogurt index resumed on the local CPU using the reproducible command in the route probe section. Full publication must be confirmed before treating it as attested.

Decoded both audio and video from a midpoint seek on all 11 local originals. The focused handoff, frozen dev and visual retrieval suites passed 28 tests in 73.53 s. The real fit command rejected the incomplete review at preflight before entering index building or publishing a calibration report. `git diff --check` exited zero.

### Local yogurt calibration input, 2026-11-27

Recorded Yesaullah as verifier of YTCommentQA negative row 1659. Downloaded the release's exact YouTube ID `fdeb-Zswehs` to `index/public-calibration/ytcommentqa/fdeb-Zswehs.mp4`. FFprobe found 640×360 VP9 video and Opus audio over 661.214 s. The downloaded file has SHA-256 `fe5a4d5d23ae469288927f86d78a70e9c9025913e473023c4c53aa05f121561c`. Enabled exact-match reserved B2 index validation for `ytcommentqa/cal`. The focused handoff and visual provenance suite passed 7 tests in 30.74 s. The pinned route reproduction script and media metadata are beside the download. Threshold fitting still requires verified positives and negatives on all three effective routes.

Checked the frozen route on the exact local original with `probe-yogurt-modalities.py` in the download directory. The pinned Whisper processed the first 25 seconds and found two passages and 72 timed words. The pinned SigLIP embedded the first sampled frame. The original source question routed to mixed. The [probe report](index/public-calibration/ytcommentqa/yogurt-route-probe-1659.json) records the protocol, media and annotation hashes. The initial concurrent probe exhausted memory and the full-length build was interrupted. The sequential probe passed. Checked the downloaded SHA-256 against 60 local team and Charades video files and found zero exact matches. Full-length indexes, final source disjointness and threshold fitting remain open.

### Public calibration dataset follow-up, 2026-11-27

Recorded the project user's human confirmation for YTCommentQA row 1659 as `absent verified` in the calibration audit. The video shows a single boil and supplies no explanation for an unexpected second boil after cooling. Verifier name, local media identity, disjointness and actual indexed route remain to be attested before fitting.

Screened the six shortlisted YTCommentQA negative proposals against the released caption tracks. Removed row 589 from the proposed negative pool because its transcript explicitly covers unlisted toilet models. Set mixed row 1957 aside because it describes added adhesion and demonstrates tool withdrawal with the plug in place. Mixed row 1659 is the first remaining verification priority. Logged candidate-specific checks in the calibration audit. Whole-video human verification remains required and no threshold was fitted.

Screened the official YTCommentQA release and checked CoMET-Bench and VirtueBench methodology. The downloaded YTCommentQA JSON contains 2,332 questions across 2,004 videos. With both indexes assumed usable, the frozen router assigned 1,848/308 spoken, 133/15 visual and 25/3 mixed positives/negative proposals. YTCommentQA crowd verification covered timestamp-centered excerpts, so this did not establish absence across each complete recording. CoMET-Bench media are gated and VirtueBench labels apply to frame-sampled inputs. Prepared a [13-video shortlist with positive windows and six negative proposals](plans/final-retrieval-calibration-audit.md#ytcommentqa-verification-shortlist). YouTube oEmbed returned 200 for every shortlisted ID. Actual playback, authorized local copies, disjointness, and verified whole-video negatives remain open. No thresholds were fitted. Next, verify the mixed shortlist first and count effective routes on the indexed originals.

### Completed blinded playback review, 2026-11-27

Normalized judgment capitalization and removed one empty record in the [submitted CSV](index/team-final-dev/review/judgments.csv). Preserved the reviewer names and evidence notes. Ran `python -B -m scripts.team_final_review` against the frozen packet. The verifier exited successfully and counted 64 judgments across 32 pairs with no blank, uncertain or unresolved pairs. The completeness gate failed. The baseline included a complete answer for 14/24 positives and the candidate for 11/24. The candidate gained one complete answer and lost four. The raw localization gate passed. Retain the baseline under the frozen rule. The custodian still confirms reviewer independence, and public calibration remains open. The A/B mapping and arm-specific results stay private.

### Blinded review guide, 2026-11-26

Prepared the [reviewer guide](plans/blinded-playback-review-guide.docx) for the existing 32-pair packet and 64-row judgment sheet. Checked the rubric and CSV rules against the packet and verifier, confirmed both pages in a local Word render, and ran `git diff --check`. The next step is for an independent reviewer to watch the clips and return the completed CSV when ready.
### Release follow-up and custodian handoff, 2026-11-26

Inspected official Charades-STA, TVR, QVHighlights, NMSQA, Moment of Untruth, Charades/ActivityNet-RF, VidHalluc, AVHBench and HARD-TIME documentation and releases. Replayed the frozen query-only router on the local public annotations under both-indexed, frames-only and speech-only assumptions. With both indexes, the 76 Charades reserved positives route 70 spoken, six visual and zero mixed. The 10,895 TVR positives route 9,715 spoken, 1,163 visual and 17 mixed. No eligible public source was established with both labels and actual coverage in all three routes. Local shell HEAD probes to the pinned Charades archive and GitHub raw host failed at DNS resolution. The [calibration audit](plans/final-retrieval-calibration-audit.md) records methodology, provenance, negative-verification gaps and exact next inputs. Neither threshold was fitted. Both systems remain at 8/8 false answers and 0/24 false abstentions at the raw dev operating point, with 6/24 and 9/24 accepted correct hits.

Recomputed best-reference IoU against the saved candidate's ordered windows. Exactly five positives missed at rank one and had a hit at ranks two through five. The [ranking audit](plans/final-retrieval-ranking-audit.md) records bounds, ranks, scores and the saved transcript or frame evidence for each. Three spoken questions favor setup or wording over the already-retrieved answer-bearing sentence pair. One visual frame favors the written prompt over the generated output, and one under-specified temporal sequence falls back to speech. The frozen comparison remains the release record.

Ran `python -B -m scripts.team_final_review` to regenerate the 32 A/B rows in memory, compare packet bounds and links with predictions, check the private arm mapping and verify all six media hashes and durations. The playback script parsed with `node --check`, and FFmpeg decoded one frame after a packet-window seek on each of the six playback files. The [local review status](index/team-release-followup/review-status.json) shows 64/64 blank entries. The next action is a blind human review and reconciliation before any completeness gate decision. Keep the identity key with the evaluator.

Added the [custodian runner](scripts/team_final_holdout.py), [review verifier](scripts/team_final_review.py), [handoff tests](tests/test_team_release_handoff.py) and [private runbook](plans/final-retrieval-heldout-handoff.md). The custodian runner seals original-media and pinned-index identities, checks private label and calibration hashes, applies an inclusive threshold, and publishes a single report in the private directory. A synthetic real-artifact attempt exposed the frame loader's dev-only check. Reserved frame loading now requires an explicit opt-in and matching expected identity. Subsequent attempts hit a Windows access violation while mapping SigLIP tensors, so the reserved Windows path uses the pinned local safetensors with positional reads. Fixture coverage includes threshold equality, empty results, counters, label mutation and repeat rejection, and review gates. The fitter handles empty predictions as abstentions. In the synthetic fit, the smallest qualifying cutoff was the next representable float above 0.7, accepting one of five negatives and two of three positives at rank-one IoU ≥ 0.5. Verified the frozen protocol, both predictions and paired report SHA-256 values against the earlier records. No Git writes or actual held-out scoring.

`python -B -m pytest -q -p no:cacheprovider` passed **228 tests**. The focused command with `tests/test_team_release_handoff.py tests/test_team_final_dev.py tests/test_visual_real_retrieval.py` passed **24 tests in 19.80 s** after aligning the positional-read loader with the checkpoint's `siglip` architecture. `git diff --check` passed with existing line-ending notices. The 13 changed files also passed trailing-whitespace checks, and every changed Python file compiled.

The pinned offline [media smoke](index/team-release-followup/fixture/smoke.py) built three B2 anchors with direct SigLIP parity and a B1 `no_audio` artifact from a three-second, video-only FFmpeg color-bar fixture. Both systems reopened the indexes with reserved provenance and returned the visual window `[0, 3)` at confidence `0.9114349228794411`. Run from the root with the offline cache settings below. The [fixture directory](index/team-release-followup/fixture/) retains the media, indexes and smoke script.

```powershell
$env:HF_HOME = (Resolve-Path 'index/pilot-model-cache').Path
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$env:PYTHONPATH = (Get-Location).Path
& '.\index\pilot-venv\Scripts\python.exe' -B -u -X faulthandler 'index/team-release-followup/fixture/smoke.py'
```

**Decision: pending.** Keep the baseline active until public calibration and independent completeness judgments resolve the gates. Yesaullah retains custody and runs the six-video evaluation after the release configuration and thresholds are locked.

### Final paired retrieval results and stopping decision, 2026-11-26

Ran the frozen baseline and candidate on all 32 dev queries across the six sealed originals. Saved the [baseline predictions](index/team-final-dev/baseline-predictions.json) before candidate prediction and published the [candidate predictions](index/team-final-dev/candidate-predictions.json), [baseline report](index/team-final-dev/baseline-report.json), [candidate report](index/team-final-dev/candidate-report.json) and [paired report](index/team-final-dev/paired-report.json). The paired report SHA-256 is `b6bf979851d06afe2b1a13a0e25e6636aa331faf0d458c641d9645baec19f59a`. Independently verified query keys, prediction hashes, media bounds, nonempty evidence, IoUs, and answer and abstention counts.

| Subset | Baseline raw hits | Candidate raw hits | Baseline mean IoU | Candidate mean IoU |
|---|---:|---:|---:|---:|
| All answerable | 6/24 | 9/24 | 0.251 | 0.320 |
| Historical interviews | 0/8 | 2/8 | 0.202 | 0.280 |
| Four new dev videos | 6/16 | 7/16 | 0.275 | 0.340 |
| Five new labeled spoken or mixed questions | 2/5 | 3/5 | 0.311 | 0.518 |
| Lacemaking | 2/4 | 2/4 | 0.400 | 0.400 |
| Origami | 2/4 | 2/4 | 0.310 | 0.310 |
| Motion Capture | 1/4 | 1/4 | 0.146 | 0.239 |
| Fantasy Art | 1/4 | 2/4 | 0.243 | 0.409 |
| Jane Goodall | 0/4 | 1/4 | 0.123 | 0.326 |
| Noam Chomsky | 0/4 | 1/4 | 0.281 | 0.235 |

The paired gain at IoU ≥ 0.5 was 12.5 percentage points, with a 95% interval of 4.2 to 20.8 points from 10,000 whole-video draws at seed 42. The candidate added Fantasy Art q02, Jane Goodall q02 and Noam Chomsky q01, and preserved all six baseline hits. IoU decreased on Fantasy Art q03 (0.360 to 0.247) and Noam Chomsky q02 (0.379 to 0) and q03 (0.233 to 0). The separate gold-informed top-five ceiling was 6/24 for the baseline and 14/24 for the candidate. Both systems routed 15 rows to speech and 17 to visual, so the mixed ranking was exercised in fixtures and had no effective mixed route in this dev comparison.

At the unthresholded operating point, both systems returned false answers on 8/8 negatives and had 0/24 false abstentions. Accepted correct hits were 6/24 and 9/24. Rejection is unvalidated. Charades-STA supplies 76 annotated positives across 30 reserved calibration IDs, disjoint by ID from its dev and test subsets. Those IDs have no local original media or release indexes and there are no verified negatives. The local TVR validation annotations supply 10,895 positives without paired media, indexes or verified negatives. The local NMSQA samples are dev and test, with 191 and 171 positives and no verified negatives. The paired report pins the public files and records the missing provenance and route coverage. No team rows entered threshold fitting.

The [blinded review packet](index/team-final-dev/review/index.html) contains 32 A/B pairs with original links and exact playback bounds, randomized with seed `20261126`. Two Theora originals use H.264/AAC playback copies with checked durations and links to the unchanged originals. The [media manifest](index/team-final-dev/review-media.json) records their hashes. Verified all 64 bounds against the predictions, all local links, an FFmpeg seek and video decode on each source, and the playback script syntax. The automated Chromium playback check timed out. Keep [the identity key](index/team-final-dev/review-identity-key.json) separate from the reviewer. All 64 judgment fields are blank and any disagreement or uncertainty awaits review.

**Decision: pending review.** Raw localization gates passed. Completeness and calibrated rejection still block promotion. Keep the baseline in use, stop tuning and keep the held-out evaluation pending. Both label-free CLI smoke queries returned five visual windows. The full regression run passed **224 tests in 201.09 s**. `git diff --check` exited zero, with line-ending notices from existing tracked files. The five release Python files also compiled and passed a trailing-whitespace check. No Git writes were performed.

### Final retrieval input seal and implementation checks, 2026-11-26

Completed the two missing interview B2 indexes with the pinned visual builder on CPU. Built the two remaining B1 artifacts. Lacemaking has no audio stream, and pinned Whisper detected no speech in the Origami audio stream. Both indexes explicitly mark empty speech. The two interview caption indexes are unavailable. [Sealed inputs](index/team-final-dev/inputs.json) have SHA-256 `83e773eaba29cba7b443205a13016d43ccafe4190abbeed475feec2c399df316` and attest the shared modalities and full labeled dev snapshot. Both standalone historical [B2 and B3 replays](index/team-final-dev/historical-replay/team/) matched their saved four-video reports apart from CPU timings.

The [release search](vi/search/release.py), [input inventory and builders](scripts/team_final_inputs.py), [comparison runner](scripts/team_final_dev.py) and [focused tests](tests/test_team_final_dev.py) implement the preregistered comparison. Two pre-prediction attempts exposed a Windows hard-link permission error and a frame logit metadata equality check that rejected a `7.63e-6` difference. The runner now uses an atomic non-overwriting rename on Windows and the same tolerance as the historical visual evaluator, with scoring still using the exact frozen reference logits. The protocol and labels retain their original hashes. The initial full suite passed 223 tests. The next step is the single scored comparison and playback packet verification.

Use the following PowerShell commands from the repository root with the existing offline model cache, frozen protocol and initial inventory. The build commands validate and reuse matching local artifacts. Preserve the existing sealed index files for byte-identical reproduction. Predictions and scores are published without replacing existing files.

```powershell
$finalPython = '.\index\pilot-venv\Scripts\python.exe'
$finalProtocol = 'index/team-final-dev/protocol.json'
$env:HF_HOME = (Resolve-Path 'index/pilot-model-cache').Path
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$env:PYTHONUTF8 = '1'
foreach ($modality in @('speech', 'frames')) {
    & $finalPython -B -u -m scripts.team_final_inputs $modality
    if ($LASTEXITCODE -ne 0) { throw "Index build failed for $modality" }
}
foreach ($stage in @('seal', 'predict', 'score', 'review-packet')) {
    & $finalPython -B -u -m scripts.team_final_dev --protocol $finalProtocol --stage $stage
    if ($LASTEXITCODE -ne 0) { throw "Final retrieval stage failed for $stage" }
}
foreach ($variant in @('baseline', 'candidate')) {
    & $finalPython -B -m scripts.team_final_dev --protocol $finalProtocol --stage query `
        --variant $variant --video-id 'ac-09-origami' --query 'Where does the paper move?'
    if ($LASTEXITCODE -ne 0) { throw "Single-video query failed for $variant" }
}
python -B -m pytest -q -p no:cacheprovider
git diff --check
```

### Final retrieval protocol and initial inventory, 2026-11-26

Verified all 32 dev rows (24 answerable, 8 negatives) against the three byte-preserved label snapshots and validated the six originals against the manifest and saved media identities. The [initial inventory](index/team-final-dev/initial-inventory.json) includes the four existing B2 and B3 pairs, the two mixed transcript indexes, and both pilot-ID interview transcripts with matching original media hashes and durations. Lacemaking has no audio stream. Origami has an audio stream and requires pinned ASR. The interviews need new B2 frame indexes. Their existing caption inventory is empty.

Preregistered the one comparison in [protocol.json](index/team-final-dev/protocol.json) with SHA-256 984c525144c1ec1ef0e5b79ff555056708e267082944f71cc30e70f6e5a3b46c. Offline index builds supply the remaining hashes before prediction. Historical results remain available at their original paths. Next step is to complete the index inventory and implement the frozen search and evaluator.


### Execution handoff for the final comparison, 2026-11-26

The [Sol execution plan](plans/final-retrieval-execution.md) translates the research recommendation into a proposed baseline, query-only router, candidate construction and ranking rules, calibration and blinded review gates, regression checks and the promotion decision. Its numerical defaults are design choices awaiting preregistration. This handoff changes documentation only. Next step: inventory the six dev videos and freeze the comparison protocol before scoring.

### Root-cause review and research recommendation, 2026-11-26

Counted candidate coverage on all 16 answerable frozen four-video dev queries using the saved combined B2/B3 report. At rank limits 1, 3 and 5, an oracle selecting either system's saved windows hit 5, 6 and 6 queries at IoU ≥ 0.5. Thus 10 positives have no hit anywhere in the two top-five lists. Replayed the unchanged NMSQA top-three DistilBERT reader locally using the five ranked B1 query records and reopened indexes under `index/team-dev-visual/diagnostics/`. Selected the highest-scoring extracted span as in the NMSQA run. Its five raw IoUs in video/qid order were 0.120, 0, 0, 0 and 0.410, giving 0/5 versus 2/5 for raw B1 playback. The [reader report](index/team-dev-visual/diagnostics/frozen-reader-check.json) preserves all candidates. This diagnostic tests the raw answer span only. The proposed sentence and frame system has yet to be evaluated.

The [research and release recommendation](plans/final-retrieval-recommendation.md) links primary research to the observed failures, gives the proposed candidate-generation and calibration procedures and defines a one-comparison stopping rule. The next open step is to freeze the baseline, routing and scoring details for that comparison. Focused tests passed 10/10 in 22.03 s with `python -B -m pytest -q -p no:cacheprovider tests/test_word_spans.py tests/test_b2_playback.py`.

### Frozen team-dev transcript and caption diagnostics, 2026-11-26

Built local word-timed B1 indexes from the frozen Motion Capture and Fantasy Art WebMs. The frozen media hashes and durations matched the selection. No label rows were loaded until both speech indexes reopened. Motion Capture produced 19 passages and 456 timed words in 659.76 s including model load. Fantasy Art produced 16 passages and 1,166 timed words in 1,049.28 s with the recognizer already loaded. Reused the NMSQA dev settings and identity standardization, with CPU int8 Whisper turbo at `0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf`, English, word timestamps, four CPU threads and batch size eight. Used CPU Qwen text embeddings at `97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3`, BM25 and dense weights of 0.5 each, and peak growth alpha 0.7. The NMSQA report SHA-256 is `ab1b83f80fc110e4381453ed2e14d65e90baed45065845df0f2a1d8906015ebc`.

B1 hit 2/5 at rank one and IoU ≥ 0.5 (mean IoU 0.393), versus 1/5 for eight-second B2 and 0/5 for B3 on the same five questions. B1 hit 1/3 spoken and 1/2 mixed. The canvas-clear window scored 0.583 and ended before the answer, which was in passage rank 7. The demo-mode window scored 0.731 with the relevant explanation at passage rank 1. Fantasy Art's three rank-one windows were 199, 26 and 49 seconds long. All three lengths precluded an IoU hit. The aspect-ratio choice and parameter appeared at passage rank 3 after a generic mention at rank 1. The prompt-confirmation explanation and remix substitution were both in their top passages. The frozen B2 remix window reached 0.576, and the B1 remix passage supplied the artist substitution. Check playback boundaries and answer coverage before weighting the modalities. Use B3 as supporting evidence where its captions describe the action.

Reopened the attested B3 Charades fit, the four real team-dev B3 indexes and existing offline query vectors. The caption replay exactly matched all 24 frozen predictions and exported the ordered raw caption scores, sample times, truncation flags and playback windows for all 16 positives. Independently recalculated B1 and B3 IoUs and checked score ordering. All 10 visual or temporal B3 misses had source samples within gold. Five top windows were too short to reach 0.5 IoU at any placement. Lacemaking q04 was the only rank-one miss with a top-five playback hit, at rank 3. Motion Capture source stills showed the file picker and add-on listing at recorded sample times. The stored captions omitted those details. The relative effects of screen resolution and the token cap remain open.

Outputs are under `index/team-dev-visual/diagnostics/`. The [B1 ranked evidence](index/team-dev-visual/diagnostics/b1.json) has SHA-256 `3a9c0eb00e8745321a95c37ac864d5ade1f69ea3b6f485df7fede9a56b98b4e0`. The [B3 ranked evidence](index/team-dev-visual/diagnostics/b3.json) has SHA-256 `f93d746e030f1bff106953c18ae98e205f372f1d5f00f3e15d303597d6b13d5f`. See the [per-query audit](index/team-dev-visual/diagnostics/audit.md) and [Motion Capture source stills](index/team-dev-visual/diagnostics/motion-source-stills.jpg). The replay script and indexes live beside the reports. With `PYTHONPATH` set to the repo root, `HF_HOME` set to the local pilot model cache and `HF_HUB_OFFLINE=1`, run `& 'index/pilot-venv/Scripts/python.exe' -B 'index/team-dev-visual/diagnostics/replay.py' b1` and repeat with `b3`. The focused regression command `python -B -m pytest -q -p no:cacheprovider tests/test_transcript_pilot.py tests/test_transcript_search.py tests/test_caption_search.py tests/test_team_visual_transfer.py` passed 66 tests in 92.11 s.

### Charades evaluator and label-freeze fixes, 2026-11-26

Fixed bootstrap initialization in `vi/eval/run_eval.py` for real Charades runs that request B2 or B3 alongside an inapplicable B1. Added two cases in `tests/test_transcript_eval.py` that run the CLI with empty transcripts on 30 dev videos, no B0, 10 bootstrap draws and deterministic visual results. Both cases reproduced the original `UnboundLocalError` before the fix. They check that the report marks B1 inapplicable and includes the visual path's 30/30 recall and bootstrap comparison.

Both cases passed after the fix. The full regression command `python -B -m pytest -q -p no:cacheprovider` passed **206 tests in 138.00 s**. `git diff --check` found no whitespace errors.

Corrected the snapshot command below to use `index/team-dev-visual/dev-labels-24-attributed.jsonl`, the source recorded in the existing audit. Ran the command from the repository root with the pilot environment. It verified 24 frozen labels across four development videos. Before-and-after SHA-256 values matched for the source, snapshot, audit and merged dev labels. The snapshot still has SHA-256 `7abc347df2158c2c27f5d29bdc54d692e0297cb8b395b5867d49be6f9672471d`. The next retrieval steps are the spoken and mixed B1 checks and the B3 miss audit.

### Working-tree review, 2026-11-26

Reviewed the current workspace at `bfa36be` with 14 modified tracked paths and 47 untracked status entries before this log update. `git diff --check` reported no whitespace errors. The full suite passed **204 tests in 277.89 s** with `python -B -m pytest -q -p no:cacheprovider`. The team manifest integrity check passed. The 24 selected rows in the merged dev file exactly matched the snapshot and its SHA-256, and the eight historical interview rows matched their original label snapshots byte for byte. This checked schema, provenance and row preservation. Original-video annotation judgments and independent reviewer timestamps were outside the verification performed here.

Replayed the standalone and combined team visual CLI with the four frozen dev videos, existing cached query vectors, attested Charades fits, fixed-eight-second B2 and offline model settings. All 24 keys, ranked intervals and evidence matched the historical reports, with a maximum B2 score difference of `8.88e-16` under the system Python environment. Standalone and combined predictions matched exactly within the rerun. The combined rerun in the original pilot environment matched the complete saved report apart from CPU timings. Its output is in `index/repo-review-2026-11-26/team-pilot-rerun/`. Independent IoU scoring reproduced B2 5/16 and B3 1/16, and both returned results for all eight negatives. Outputs are in `index/repo-review-2026-11-26/team-rerun/`. Recomputed the 70-query Charades benchmark and 10,000 paired whole-video draws from the saved reports and verified saved fixed-width and classical B2 prediction parity. Checks are in `index/repo-review-2026-11-26/charades.json` and `index/repo-review-2026-11-26/charades-playback/verification.json`. Independently rescored the saved NMSQA dev and human-test windows and checked sample hashes and human-test prediction checkpoints. Dev hits were 0/191 for B1, 136/191 for top-one extraction and 141/191 for top-three extraction. Human-test hits were 2/171 for B1 and 104/171 for top-three extraction. B0 trial aggregates matched both reports.

The review found two issues. A real Charades B1+B2 run with speech-empty transcript inputs and no B0 raised `UnboundLocalError` because B1 inapplicability prevented initialization of the shared bootstrap draws. The reproduction used the frozen Charades visual inputs and stubbed the transcript loader to provide empty indexes, since the saved visual indexes lack transcript artifacts. B3 used the same uninitialized variable in the analogous combination. The snapshot command originally named the merged dev file. The existing audit pins the full source hash of `index/team-dev-visual/dev-labels-24-attributed.jsonl`, so a retry with the merged source failed even though it selected the exact frozen bytes. The fixes are recorded above. Review outputs and the continuity log were the only files produced by the review.

### Frozen team-dev visual transfer evaluation, 2026-11-26

Ran the three CLI evaluations from the pre-freeze handoff on the frozen 24-question snapshot and four selected team-dev videos. Used the fixed-eight-second B2 option, standalone B3 and the pinned Charades score fits. The offline local cache used `read_query_vectors(config, texts, root / "query-vectors", persist=True)` once per path with the pinned models in `index/pilot-model-cache` and `HF_HUB_OFFLINE=1`. Both caches verified 24 vectors. Automatic approval review rejected sending frozen query texts to the external Modal worker, citing lack of explicit authorization for that data transfer. Local encoding completed the needed work.

The three reports are under `index/team-dev-visual/results/team/`. The [combined report](index/team-dev-visual/results/team/dev_B2%2CB3_subset-63302697e5454296_playback-fixed-8s-f8169453e58a8026_B2-4698ae309084cf8a_B3-c3a95da72982b73e_target-07edf7ce36ca5498.json) preserves exact inputs, source and target provenance, and ranked evidence. Independent scoring on the frozen labels verified complete coverage of the 24 keys and exact standalone/combined prediction agreement for both paths. At rank one and IoU ≥ 0.5, B2 hit 5/16 (mean IoU 0.220) and B3 1/16 (mean IoU 0.100). Four hits were unique to B2 and zero to B3. Both answered all 8 negatives. B2's supporting frame fell inside gold for 6/16. No answerable question had a length-only IoU ceiling below 0.5 for eight-second B2. Both paths missed all three spoken questions and all four answerable motion-capture questions. Keep B2 as a development candidate and investigate B3 coverage and ranking before promotion. Focused transfer tests passed, 3 in 27.41 s. Gold and held-out labels were not used for tuning in this run.

### Draft dev label intake, 2026-11-26

The maintainer confirmed all 24 labels were reviewed and frozen. The snapshot command used `index/team-dev-visual/dev-labels-24-attributed.jsonl` and published `frozen-queries-dev.jsonl` with SHA-256 `7abc347df2158c2c27f5d29bdc54d692e0297cb8b395b5867d49be6f9672471d`. Appended those 24 validated rows to `data/tl/queries_dev.jsonl` and verified byte-for-byte preservation of the eight original rows. The 32 combined query keys are unique.

Created an [attributed copy](index/team-dev-visual/dev-labels-24-attributed.jsonl) with the maintainer-supplied values `author="Murtaza"` and `verifier="Yesaullah"` on all 24 rows. The source was the Claude-attributed draft documented below. All other fields match that draft. Schema and snapshot-validator checks passed in memory. This records the requested metadata assignment. Review against the original videos, merge and explicit freeze remain pending.

Validated the supplied `dev_labels_24.jsonl` draft (SHA-256 `fce781c2488b848eafc9f4a234203061756ec012b13666d4b9102ce9a796e966`) using the project schema and frozen selection. All 24 keys are unique and cover the four assigned videos with four positives and two negatives each. All intervals are in bounds and all rows carry `late=true`. The draft names Claude as author and has no verifier entries. The snapshot validator rejects the draft at the review gate. The next step is independent human review against the original videos and an explicit decision to use AI-assisted labels for this dev comparison before merge and freeze. No predictions or snapshot were produced.

### Teammate annotation handoff, 2026-11-25

Updated the [standalone labeling guide](plans/team-video-labeling.md) for the four dev and six held-out assignments. The teammate can return a simple table per batch. The guide supplies exact filenames, video cues, metadata definitions and example JSONL for conversion after review. New dev questions written after indexing carry the late flag. The next evaluation still awaits explicit confirmation that the 24 reviewed dev labels are frozen.

### Team dev visual transfer pre-freeze, 2026-11-24

Froze four dev media inputs in [selection.json](index/team-dev-visual/selection.json), SHA-256 `2b845ecb0c023f34cb98a17835c6df1bd981e992c940e41164571b79b7366ac1`. The full 30-video manifest SHA-256 is `783da7f15fabd4880b66598632608a828d65b252a1383f42712b4bc2332c571f`. All four paths below are relative to `index/team-media/`. The selection records source, roster hash, codec, stream starts and formats from FFprobe. Lacemaking’s container and video start at 0.080 s, which the existing FFmpeg sampler normalizes to the playback timeline. The historical word-timed B1 test used this silent clip before annotation. Its exact prior publication time was not recovered. Follow the assignment rule and mark its six labels `late=true`.

| Manifest ID | Local filename | Duration (s) | Video time base | Media SHA-256 |
|---|---|---:|---|---|
| ac-09-origami | ac-09-origami.ogv | 335.000 | 1001/30000 | `4489d37966da1be348742b9cb8f0e99abda7553078bfce2e7abe94062f32b485` |
| ac-03-lacemaking | ac-03-lacemaking.webm | 375.080 | 1/1000 | `b6df2dd08a66c1b222b9a417112887cfbdeaf5df8595d71c85bf03cdad70b387` |
| mx-02-motion-capture | mx-02-motion-capture.webm | 199.815 | 1/1000 | `e529d2099a17ebfa71a627855c9b478eb350d2023d39bc56f13ed1b83a424c05` |
| mx-09-fantasy-art | mx-09-fantasy-art.webm | 351.929 | 1/1000 | `75146c37f50f0e1998e80ca0b7c8d5793979350dd6c1e8450d5ee721a71b1d5d` |

The CUDA model weights match the Charades revisions. B2 config file SHA-256 is `8c48622d52fb5ba93f777ae3d26aed7599653244e948325e87178005bf57aa24`. B3 config file SHA-256 is `a7f93ea7d0b3a210b26429f8235b82e6ed4fd27bd8896129e29e34795ce560ec`. B3 retains the 336 px, four-frame pixel-only configuration, greedy generation, a 48-token cap and CPU float32 Qwen text embedding. Wikimedia returned HTTP 429 when the worker attempted to fetch the originals. The resumed worker accepts the public original bytes temporarily and rechecks the frozen hash. Origami B2 published 335 rows and independently replayed the direct scores. Origami B3 generation completed on the T4, then the local CPU embedding stage ran out of memory. The resumed build passes pixel-derived captions to the existing private compute environment for CPU float32 embedding using the same model revision and Sentence Transformers 5.1.2. The neutral SigLIP probe also used that environment’s CPU encoder after the local Windows process failed to load the checkpoint. The build and both encoder probes accessed no team labels.

The CLI selects each requested dev ID against the full manifest and filters labels before coverage checks. The attested source report hash is `43eb4f8d3ba1df71dd51390918d4ec25ecde8938b8d40536f2fc1e753f127f9d`. B2 and B3 source fit SHA-256 values are `4698ae309084cf8a31c8fe545942159d6fa1d84024b0222d7de7f4969820f96c` and `c3a95da72982b73e5b219461bccd7832b6f508032285132f948422462ba7bac3`. Transfer checks the config, scoring and query encoder and reports target input hashes and query keys separately from source fitting provenance. The normal same-population check remains in use for Charades.

| Manifest ID | Path | Rows | Truncated | Tail samples | Published by (PKT) | Recorded stages (s) | GPU peak allocated / reserved (MiB) | CPU embed worker peak RSS (MiB) |
|---|---|---:|---:|---:|---|---:|---:|---:|
| ac-09-origami | B2 | 335 | — | — | 06:34:11.261 | 69.04 | 4590.6 / 5130 | — |
| ac-09-origami | B3 | 223 | 1 | 4 | 06:45:46.678 | 234.00 | 10111.8 / 10480 | 8034.8 |
| ac-03-lacemaking | B2 | 375 | — | — | 06:48:21.530 | 94.01 | 4590.6 / 5130 | — |
| ac-03-lacemaking | B3 | 250 | 95 | 3 | 06:56:18.307 | 325.97 | 9870.6 / 10266 | 8034.8 |
| mx-02-motion-capture | B2 | 200 | — | — | 06:48:33.591 | 71.10 | 4590.6 / 5130 | — |
| mx-02-motion-capture | B3 | 133 | 76 | 4 | 06:56:54.212 | 170.32 | 9870.6 / 10308 | 10384.0 |
| mx-09-fantasy-art | B2 | 352 | — | — | 06:49:58.684 | 94.15 | 4590.6 / 5130 | — |
| mx-09-fantasy-art | B3 | 234 | 124 | 4 | 06:57:50.272 | 287.71 | 9870.6 / 10266 | 12720.0 |

Publication times use the index parent directory’s last update after the atomic rename and staging cleanup on 2026-11-24. The timing column sums measured stages and includes the B3 embedding call. Worker RSS is the process lifetime maximum. All four B3 tails clip at the media end without repeated frames. Lacemaking’s fractional last second has no source frame or B2 bin. The build used FFmpeg 7.1.5. Local FFmpeg 9.0.2 used a different clock origin on the two Opus WebMs. Their first audio packets have PTS −0.007 s, and the saved build assigns each selected video frame 0.007 s later than the local replay. The verifier reconciles exactly those two source-backed origins and checks every stored timestamp for both modalities. The B3 model takes only decoded images as content input.

```powershell
$py = 'index/pilot-venv/Scripts/python.exe'
$base = 'index/charades-sta-dev'
$team = 'index/team-dev-visual'
$env:PYTHONUTF8 = '1'
$env:PYTHONPATH = (Resolve-Path "$base/modal-deps").Path
$env:HF_HOME = (Resolve-Path 'index/pilot-model-cache').Path
$env:HF_HUB_OFFLINE = '1'
& $py -B -m scripts.team_dev_visual freeze
& $py -B -m modal run -m scripts.modal_charades_captions::team --workers 3 2>&1 |
    Tee-Object -FilePath "$team/build.log"
& $py -B -m modal run -m scripts.modal_charades_captions::team_query_cache --probe-only
& $py -B -m scripts.team_dev_visual verify --origami-only --independent-parity
& $py -B -m scripts.team_dev_visual verify --independent-parity
& $py -B -m scripts.team_dev_visual retry
python -B -m scripts.verify_charades_b2_playback_cli
python -B -m pytest -q -p no:cacheprovider
```

**Ready to evaluate.** All eight indexes passed independent validation. The reopened artifacts contain 1,262 B2 frame/vector rows and 840 B3 caption/vector rows, including 296 truncated captions and four clipped tails. The largest independent SigLIP probability error was 0.000000328 against the 0.00002 tolerance. The retry reopened all eight without invoking either builder model and preserved the artifact hashes and publication times. See [verification](index/team-dev-visual/verification.json), SHA-256 `66a11f92fc049a90b84a057d029d20f1c04f808f8d372fa774468da27e74c3ee`, and [retry](index/team-dev-visual/retry.json), SHA-256 `3c737781135636147b0be97e74e404b974d54e3069a6f50346755822bef8eaaa`. Each entry records its exact index directory and hashes for SQLite, the vector matrix and metadata. B2 metadata also pins each JPEG hash. The [build log](index/team-dev-visual/build.log) preserves the build output.

The focused transfer and publication tests cover wrong or stale artifacts and interrupted publication plus retry on disposable B2 and B3 indexes. The saved Charades playback verifier passed all four 70-query comparisons and the baseline and fixture parity checks. A fresh CLI rerun passed the same verifier in [charades-cli-check](index/team-dev-visual/charades-cli-check/verification.json). Use the [normal playback commands below](#normal-b2-playback-search-and-cli-2026-11-23) with `$out = 'index/team-dev-visual/charades-cli-check'` and `python -B -m scripts.verify_charades_b2_playback_cli --output-dir $out`. An intermediate attempt with `OMP_NUM_THREADS=2` changed several B3 serialized scores by up to 0.00000143. The default-thread rerun matched exactly. The full regression suite passed **204 tests in 124.51 s** with `python -B -m pytest -q -p no:cacheprovider`. Both PowerShell command blocks below and above passed parsing. The next step is to record explicit label freeze confirmation and snapshot the selected labels. Team-dev predictions and scores are pending.

The maintainer confirmed the four label sets were frozen on 2026-11-26 PKT. Run the snapshot command from the repository root with the environment above to verify the existing freeze. Use the original attributed file because the audit records its full source hash. The snapshot command checks the 24 selected keys, review fields and bounds against the saved snapshot and audit. The remaining commands preserve the pre-freeze recipe. The completed run used the offline cache procedure described in the frozen transfer entry above.

```powershell
& $py -B -m scripts.team_dev_visual snapshot --confirm-frozen --label-source 'index/team-dev-visual/dev-labels-24-attributed.jsonl'
if ($LASTEXITCODE -ne 0) { throw 'Frozen snapshot validation failed' }
& $py -B -m modal run -m scripts.modal_charades_captions::team_query_cache
if ($LASTEXITCODE -ne 0) { throw 'Frozen query cache validation failed' }
$reference = "$base/results/full-8c48622d52fb5ba9-a7f93ea7d0b3a210/charades-sta/dev_B0,B2,B3_B2-4698ae309084cf8a_B3-c3a95da72982b73e.json"
$b2 = @('--visual-config', "$base/config-47e36134ae570a28.json")
$b3 = @('--visual-config', "$base/config-0e837fb426ee865b.json")
$common = @(
    '-B', '-m', 'vi.eval.run_eval', '--mode', 'real', '--split', 'dev',
    '--manifest', 'data/tl/manifest.json', '--visual-input-selection', "$team/selection.json",
    '--label-file', "$team/frozen-queries-dev.jsonl", '--index-root', "$team/indexes",
    '--video-id', 'ac-09-origami', '--video-id', 'ac-03-lacemaking',
    '--video-id', 'mx-02-motion-capture', '--video-id', 'mx-09-fantasy-art',
    '--visual-fit-dir', "$base/fits/full", '--visual-transfer-reference', $reference,
    '--visual-query-cache', "$team/query-vectors", '--output-dir', "$team/results"
)
& $py @common @b2 --systems B2 --b2-playback fixed-8s
& $py @common @b3 --systems B3
& $py @common @b2 @b3 --systems 'B2,B3' --b2-playback fixed-8s
```

Compare the standalone reports with the matching paths in the combined report and independently recompute IoUs from the saved windows after scoring. The [transfer plan](plans/team-dev-real-visual-retrieval.md) defines the remaining analyses. Source files touched are `scripts/charades_indexes.py`, `scripts/modal_charades_captions.py`, `scripts/team_dev_visual.py`, `vi/eval/run_eval.py`, `vi/eval/visual_eval.py`, `vi/search/visual_provenance.py`, `vi/search/frame_index.py`, `vi/search/caption_index.py` and `tests/test_team_visual_transfer.py`. Documentation is in this log. Artifacts stay under `index/team-dev-visual/`.

### Equal-weight visual fusion on Charades dev, 2026-11-23

Reopened the frozen Charades dev indexes and fits for 30 videos and 70 queries. The experiment runner verifies label, manifest, index and fit provenance and reproduces every standalone rank-one B2 fixed-8s and B3 result from the combined CLI reference. It averages the frozen standardized B2 and B3 scores where both paths cover a one-second bin, uses the available path where only one covers it, and keeps joint gaps uncovered. Extracted fused windows use standard peak growth and suppression. No weights were fitted.

B2 fixed-8s hit 36/70 (mean IoU 0.410), B3 hit 15/70 (0.226), and fusion hit 8/70 (0.167). Fusion gained one and lost eight against B3 with matched window extraction, a paired change of −10.00 points (95% interval −20.00 to −1.64). Against fixed-8s B2, fusion gained five and lost 33, a change of −40.00 points (−58.75 to −20.29) including the effect of different playback rules. B3 minus B2 was −30.00 points (−47.62 to −11.43). Intervals use 10,000 whole-video draws with seed 42. Independent scoring from the saved intervals reproduced the hit totals. Median fused duration was 3 seconds, and length alone precluded a hit for 45/70 fused windows, versus 27/70 for B3 and 7/70 for fixed-8s B2.

Retain the standalone paths for development. This fusion configuration does not earn promotion. Check transfer as soon as the four new dev assignments are frozen. At this run, the team dev label file still contained the eight original interview queries. The full regression suite passed 201 tests in 48.82 s.

Reproduce from the repository root using the saved artifacts and model cache:

```powershell
$env:HF_HOME = (Resolve-Path 'index/pilot-model-cache').Path
$env:HF_HUB_OFFLINE = '1'
& 'index/pilot-venv/Scripts/python.exe' -B -m scripts.charades_visual_fusion
```

The [report](index/charades-sta-dev/visual-fusion-dev/report.json) records inputs, settings, matched predictions, evidence and paired statistics.

### Normal B2 playback search and CLI, 2026-11-23

Integrated the frozen eight-second window using the same helper as the experiment. Classical ranking, suppression, and evidence selection complete before the policy changes rank-one bounds. The selected JPEG provides the exact timestamp. Fixed playback shifts at a media edge to preserve width and uses the full duration for videos shorter than eight seconds. The API accepts `FrameSearch.search(query, playback="fixed-8s")`. The CLI accepts `--b2-playback fixed-8s` and `--b2-playback classical`. Omission selects classical. Fixed-width real reports include the policy settings and a configuration digest that combines those settings with the unchanged B2 scoring fit hash.

Used the same 30-video manifest, 70 unique audited labels including the 12 clipped ends, real indexes, model revisions, B2 query cache and frozen scoring fits as the saved experiment. Both new fixed-width CLI runs matched **70/70** exactly, including both serialized scores, all rank-one bounds, supporting JPEG, confidence, and classical ranks two through five. The verifier joined each CLI evidence JPEG to its real index frame row to check the saved anchor ID, actual timestamp and relative JPEG. Independently recomputed **36/70 (51.43%)** rank-one hits at IoU ≥ 0.5, **35/39** on in-gold anchors, and mean rank-one IoU **0.4102182544**. Standalone and combined B2 predictions were identical. Explicit and default classical each matched **70/70** published predictions and reproduced **1/70**. Combined B0 and B3 matched their published system reports excluding CPU timings, and the default synthetic B0/B1/B2/B3 run reproduced the saved fixture after the same exclusion. [Verification and artifact hashes](index/charades-sta-dev/b2-playback-cli-verification/verification.json)

The new files are under `index/charades-sta-dev/b2-playback-cli-verification/`. The two fixed-width reports are [standalone](index/charades-sta-dev/b2-playback-cli-verification/charades-sta/dev_B2_playback-fixed-8s-f8169453e58a8026_B2-4698ae309084cf8a.json) and [combined](index/charades-sta-dev/b2-playback-cli-verification/charades-sta/dev_B0%2CB2%2CB3_playback-fixed-8s-f8169453e58a8026_B2-4698ae309084cf8a_B3-c3a95da72982b73e.json). The explicit classical report coexists in the same `charades-sta` directory. The omitted-option run and fixture are under `classical-default/` and `fixture/`. The original experiment retains its historical source hashes and results. The new verifier checks those frozen prediction artifacts and the new CLI reports.

```powershell
$base = 'index/charades-sta-dev'
$out = "$base/b2-playback-cli-verification"
$py = 'index/pilot-venv/Scripts/python.exe'
$env:HF_HOME = (Resolve-Path 'index/pilot-model-cache').Path
$env:HF_HUB_OFFLINE = '1'
$env:PYTHONUTF8 = '1'
$common = @(
    '-B', '-m', 'vi.eval.run_eval', '--mode', 'real', '--split', 'dev',
    '--manifest', "$base/manifest.json", '--label-file', "$base/queries_dev.jsonl",
    '--index-root', "$base/indexes", '--visual-fit-dir', "$base/fits/full",
    '--visual-query-cache', "$base/query-vectors", '--visual-config', "$base/config-47e36134ae570a28.json"
)
& $py @common --systems B2 --b2-playback fixed-8s --output-dir $out
& $py @common --systems 'B0,B2,B3' --b2-playback fixed-8s --visual-config "$base/config-0e837fb426ee865b.json" --output-dir $out
& $py @common --systems B2 --b2-playback classical --output-dir $out
& $py @common --systems B2 --output-dir "$out/classical-default"
python -B -m vi.eval.run_eval --systems 'B0,B1,B2,B3' --index-root index/b3-fixture/indexes --output-dir "$out/fixture"
python -B -m scripts.verify_charades_b2_playback_cli
python -B -m pytest -q -p no:cacheprovider
```

The full suite passed **201 tests in 113.67 s**, including coverage for policy dispatch, unchanged lower ranks, fractional anchors, media edges, short videos, empty indexes and separate report publication. Use `fixed-8s` for new real-development playback runs. Fresh-video evaluation and fusion remain separate.

### B2 rank-one playback follow-up, 2026-11-23

Reopened the 30 M4 Charades-STA dev videos, their 908 validated frame rows and the pinned CPU SigLIP query vectors. The original 70 audited labels included all 12 media-end corrections. Reconstructed each score timeline once. All original ranked intervals, supporting frames and scores replayed exactly. The one-second median arose chiefly from the population-standardized cutoff. Thirty-one nonpositive peaks could never grow, and the cutoff terminated 135 of 140 endpoints. Two uncovered tail bins were preserved. [Reference replay](index/charades-sta-dev/b2-window-growth/replay.json)

Registered fixed widths of 4, 8 and 12 seconds and three-bin smoothed logit-drop margins of 0.75, 1.5 and 3.0 before variant scoring. Five video-grouped folds used seed 42 and picked settings using only their respective 24 fitting videos, maximizing raw hits with ties favoring smaller settings. Every fold selected eight seconds. Neighbor margins were 1.5, 3.0, 1.5, 1.5 and 3.0. There was no all-dev refit. [Specification](index/charades-sta-dev/b2-window-growth/spec.json) · [Fold choices, hashes and per-query predictions](index/charades-sta-dev/b2-window-growth/out-of-fold.json)

| Method | Hits / 70 | Hits within the 39 in-gold anchors | Median duration | Length precludes hit |
|---|---:|---:|---:|---:|
| Original B2 | 1 | 0 | 1 s | 65 |
| Fixed width | 36 | 35 | 8 s | 7 |
| Neighbor-aware | 21 | 19 | 6 s | 24 |

Fixed width gained 36 hits and lost original B2's one closet hit. Neighbor growth gained 20 and retained that hit. Fixed gained 50.00 points over original (95% interval +34.67 to +65.22) and 38.73 over the saved B0 trial means (+23.20 to +53.58). Neighbor trailed fixed by 21.43 points (−35.48 to −8.11) using the same 10,000 whole-video draws as M4, conditional on the out-of-fold development predictions. Neighbor improved DRT60 handwashing boundaries, but centering its own predicted lengths would have recovered four net hits. On 18 queries, keeping the anchor made a hit impossible even with gold-informed bounds. [Full report, examples and exact commands](index/charades-sta-dev/b2-window-growth/report.md)

**Decision. Adopt fixed-width eight-second windows for development playback and carry the frozen frame evidence forward for fusion.** Fresh-video playback and evidence contribution in fusion remain open. The independent verifier reproduced the subgroup recovery, hit counts, and paired intervals and matched both real classical B2 and synthetic B0/B1/B2/B3 reports excluding CPU timings. The full regression suite passed 197 tests in 103.67 s. [Independent verification](index/charades-sta-dev/b2-window-growth/verification.json)

### Revised M4 Charades dev input audit, 2026-11-23

Both TALL annotation download links returned HTTP 404 from the Google Drive download endpoint. The [TimeIT mirror](https://huggingface.co/datasets/ShuhuaiRen/TimeIT/tree/dc1d6b503d0447730f6329e9191790dc1d4d1651/data/temporal_video_grounding/charades/charades_annotation) at `dc1d6b503d0447730f6329e9191790dc1d4d1651` supplied the annotations. The train SHA-256 is `47ec9b6b488fca753373d9cc29b07a959f7237a922cb29463cd088cd6198e805`. It matched the [independent VideoMind copy](https://huggingface.co/datasets/yeliudev/VideoMind-Dataset/tree/3518d8e8c2c7c1ceec4b242afc07162bbafa33d8/charades_sta) byte for byte. The test source SHA-256 is `fab341679c20b0917173dcffffde367a71113fe63f3a645558cef2ebfbfefb55`. Only its 1,334 unique video IDs were retained for sampling. The input directory is `index/charades-sta-dev/source/`.

The existing sampler at seed 20261114 produced disjoint 30 dev, 30 calibration and 60 test IDs in two runs with manifest SHA-256 `ba0820df4470c3ad733d6489fe7e6f01c725b7207e328ecd916a61669c959934`. The lexicographically first two dev IDs are `0G2SC` and `1DGC9`; their membership was saved before inference. Used HTTP byte ranges to extract only the 30 dev MP4s from the original [Ai2 480p archive](https://ai2-public-datasets.s3-us-west-2.amazonaws.com/charades/Charades_v1_480.zip), S3 version `2I0cX8bvsoqLbtsk6mi6Wrb0d0uV1H8E`, ETag `d37c91565b08ce1f432a46e11351751e-1948`. Archive entries passed ZIP CRC checks. The published whole-archive SHA-256 is `6e8325ffe5d9247dc89cdb507f552927836b24c8565b691dee22e3828a8a73c7`. The range extraction verifies each downloaded member independently; it does not recompute the whole-archive hash.

FFmpeg 9.0.2 decoded all 30 video streams. The first strict annotation bounds check found 12 rows across eight videos with released ends 0.632–1.429 s beyond the media duration. The 12 starts are within their respective recordings. Apply the same media-clock rule before scoring: clip ends at the original media duration for intervals that start within the media and extend past it. Keep all released sentences and line-number query IDs. The strict audit is `annotation-audit-unclipped.json`. The corrected audit retains the released and corrected times in `annotation-audit.json`. Both files are under `index/charades-sta-dev/`. This decision was made before retrieval. The next step is B0 with the corrected lengths and then the two-video visual proof.

### Charades dev random baseline, 2026-11-23

The frozen dev slice has 70 answerable temporal queries on 30 original recordings totaling 895.040344 s. All 70 queries passed validation after clipping the recorded media-end overflows. The label SHA-256 is `a6921ab22981e0ac4597010154b73fd806149890b1ab9c7d313dad569935dc55`, and the ID-only test inventory SHA-256 is `478f4325c062f592a616bab041214cd2df52164bed45e5ed9f3fb33745c2157a`. Full media validation took 15.43 s. Per-video hashes and durations are in [inputs.json](index/charades-sta-dev/inputs.json).

```powershell
$base = 'index/charades-sta-dev'
$src = "$base/source"
python -B -u -m scripts.charades_inputs --train "$src/train.txt" --test-ids "$src/test-ids.txt" --sources "$src/sources.json"
python -B -u -m vi.eval.run_eval --mode real --split dev --systems B0 --manifest "$base/manifest.json" --label-file "$base/queries_dev.jsonl" --index-root "$base/indexes" --output-dir "$base/results"
python -B -m scripts.sample_cs_slice --dataset cs --seed 20261114 --train-input "$src/train.txt" --test-input "$src/test-ids.txt" --output "$base/manifest-cli-verification.json"
```

B0 ran before visual indexing. The 70 pooled playable lengths, five candidates per trial, 1,000 trials per query and generation seed 0 yielded **12.6957%** raw R@1 at IoU ≥ 0.5. The run took 22.05 s. The [standalone B0 report](index/charades-sta-dev/results/charades-sta/dev_B0.json) saves all per-query trial means. An independent generator reproduced all 70 means and 8,887 rank-one hits over 70,000 trials. The first verifier attempt used release-row length order; sorting the length pool, as the historical CLI does, gave exact agreement.

### Charades visual smoke proof, 2026-11-23

The local machine exposes Intel UHD 620 and CPU-only PyTorch. A 4.544 GB SigLIP checkpoint exceeded the Windows paging-file limit on the local pilot process. Reused the existing private Modal profile with a T4. The first caption launch raced a worker-class rename and was stopped. The first frame launch tried the NaFlex Transformers architecture and reported a patch-embedding shape mismatch. Reloaded the fixed-resolution checkpoint through its declared model class. Modal reads the same versioned public Ai2 archive, validates each worker input against the frozen media hash, and deletes the transient source at the end of each job. The worker model volume holds public weights. Caption generation receives pixels, timestamps and configuration. The separately launched CPU text job receives only dev query strings and the SigLIP configuration.

B2 uses `google/siglip2-so400m-patch16-384` at `dd658faac399427308559e2c3ac1e99cbe43845d` (same commit for the processor and towers), float32, 1,152-dimensional unit vectors and 1 frame per second on the playback clock. The learned scale and bias were 109.85503387 and −15.93240929. The stored vectors reconstructed the forward sigmoid probabilities on four probes per video to max absolute errors 1.414e−7 on 0G2SC and 7.855e−11 on 1DGC9, versus a 2e−5 tolerance. The two indexes contained 31 and 25 JPEGs. Decode took 0.50 and 0.46 s, image encoding 5.18 and 3.74 s, and direct parity 0.63 and 0.63 s. Peak GPU allocation was 4,591 MiB and peak reservation 5,130 MiB. The first worker load took 15.48 s. The separate SigLIP CPU embedding artifacts are under `query-vectors/`, including the full dev text-vector cache.

Default B3 uses `Qwen/Qwen3-VL-4B-Instruct` at `ebb281ec70b05090aa6165b016eac8ec08e71b17` with its processor from the same commit, T4 float16, 3 s windows at 1.5 s stride, up to six original timestamps per window, 448 px longest side, plan prompt, greedy generation, batch eight and a 48-token cap. The last interval is clipped once to media end and its frames come from within that interval. Qwen text embeddings use `Qwen/Qwen3-Embedding-0.6B` at `97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3`, CPU float32 and 1,024 dimensions. Corpus sentences are embedded without a prompt and search text uses the model's query prompt. Caption generation took 33.68 s for 20 windows and 26.40 s for 16 windows. Local text embedding took 13.78 and 10.87 s. The default inputs exceeded 400 visual tokens and ran at 1.67 s/window, so the smaller-input fallbacks were timed before deciding on the full-run settings.

The [default smoke report](index/charades-sta-dev/results/smoke-8c48622d52fb5ba9-fc1279ba891551f9/charades-sta/dev_B2%2CB3_smoke_B2-1df5dc8c6950ac34_B3-b2eccc7a1b400408.json) used two separate covered-bin fits. Both paths hit 1/5. The [evidence records](index/charades-sta-dev/results/smoke-8c48622d52fb5ba9-fc1279ba891551f9/evidence/records.json) point to clip exports and contact sheets with independent source-frame seeks. On 0G2SC `sta-00210`, the stored B2 frame at 4.004 s matches the source and shows one person by the open door before the second person enters. The default caption describes the visible entrance and blue bag in 13.5–16.5 s, and its scored 13–17 s window falls inside the 9.5–18.8 s gold span but reaches only 0.430 IoU. On 1DGC9 `sta-10719`, the stored B2 frame matches the source at 9.0 s while the returned 0–11 s span covers the actual 0–7.8 s gold waking action. The B3 caption correctly describes the person emerging with a white pillow in 9–12 s. That later action misses the query about waking inside the closet.

The six-frame, 336 px, batch-12 trial took 44.13 s for 36 windows and still peaked at 480 visual tokens. The four-frame, 336 px, batch-12 fallback took 32.37 s for the same 36 windows (0.899 s/window), used at most 320 image tokens and peaked at 10,176 MiB allocated on the T4. The full comparison uses this last configuration. Model revisions, stride, window length, prompt, greedy decoding and the 48-token cap are the same. Short tails use up to four available frames with no repeats. The fallback had six token-capped captions in the 36-window smoke, so truncation is a remaining quality concern. All three smoke index configurations are retained locally. [Cache audit](index/charades-sta-dev/cache-audit.json) records actual stale-media, changed-revision and changed-setting rejection for both real paths. The regression suite also injects an embedding-stage exception and verifies that the retry publishes one valid index.

At smoke throughput, 30-video indexing is estimated at about 250–325 worker-seconds for B2 and 700 worker-seconds for B3, excluding local caption and query embedding. At the listed T4 rate ($0.000164/s) plus the configured four cores and 8 GiB at list prices, this is about $0.22–$0.24 before startup, idle time and credits. The observed local B3 caption-embedding rate is about 0.74 s/window, or roughly seven minutes for the full slice. [Modal pricing](https://modal.com/pricing)

The [compact smoke report](index/charades-sta-dev/results/smoke-8c48622d52fb5ba9-a7f93ea7d0b3a210/charades-sta/dev_B2%2CB3_smoke_B2-1df5dc8c6950ac34_B3-ff84a1177443708c.json) hit 2/5 for B3. Checked the [compact evidence](index/charades-sta-dev/results/smoke-8c48622d52fb5ba9-a7f93ea7d0b3a210/evidence/records.json) against source frames at the recorded times. For 0G2SC `sta-00210`, compact B3 ranked the 1–5 s playback first: its capped caption describes the lone person looking out the doorway, before the labeled entrance action. For 1DGC9 `sta-10719`, compact B3 again found the later 9–12 s closet exit.

### Charades B2 full development pass, 2026-11-23

Published and reopened 908 SigLIP frame rows on all 30 videos, reusing both validated smoke indexes. Separate B2 dev standardization uses 2,142 covered bins, mean 0.02480368113 and population SD 0.10216878431. The [standalone B2 report](index/charades-sta-dev/results/full-8c48622d52fb5ba9-a7f93ea7d0b3a210/charades-sta/dev_B2_B2-4698ae309084cf8a.json) hit **1/70 (1.43%)** at rank one, with all 70 rank-one windows in bounds. Every gold interval had at least one indexed frame. Thirty-nine queries had the top frame inside gold and all 39 still had returned lengths incapable of reaching IoU 0.5. Across the full slice, 65 of 70 returned lengths had a length-only IoU ceiling below 0.5 and the median returned length was one second. For DRT60 `sta-07737` and `sta-07738`, B2 picked the same 6 s frame inside the 2.2–15.4 s handwashing label and returned only 6–7 s (IoU 0.076). The same rule had one rank-one hit on the 1DGC9 closet query (0–11 s against 0–7.8 s). Keep the validated image/text scoring and fix playback window growth before using B2 as a standalone temporal localizer. B3 full indexing and the joint verification are still running.

From the repository root, the visual run uses the previously cached project-local Qwen embedder and Modal 1.6.4 installed into `index/charades-sta-dev/modal-deps`. The pilot environment uses PyTorch 2.8.0+cpu, Transformers 4.57.1, Sentence Transformers 5.1.2, NumPy 2.5.5, SciPy 1.18.1 and BM25S 0.3.16. The Modal image pins PyTorch 2.8.0+cu128, Transformers 4.57.1, TorchVision 0.23.0, NumPy 2.2.6 and Pillow 11.3.0. Per-index metadata records the FFmpeg version, process and GPU peak memory, library versions and individual stage timings. The GPU jobs use the frozen dev media hashes and IDs to fetch and verify the Ai2 bytes on the worker. Use the existing profile for the following commands.

```powershell
$base = 'index/charades-sta-dev'
$py = 'index/pilot-venv/Scripts/python.exe'
$env:PYTHONPATH = (Resolve-Path "$base/modal-deps").Path
$env:HF_HOME = (Resolve-Path 'index/pilot-model-cache').Path
$env:HF_HUB_OFFLINE = '1'
$env:PYTHONUTF8 = '1'
$frame = "$base/config-47e36134ae570a28.json"
$defaultCaption = "$base/config-69fbc82e017bc945.json"
$compactCaption = "$base/config-0e837fb426ee865b.json"
& $py -B -m modal run -m scripts.modal_charades_captions --system B2 --smoke
& $py -B -m modal run -m scripts.modal_charades_captions --system B3 --smoke
& $py -B -m modal run -m scripts.modal_charades_captions --system B2 --queries --smoke
& './scripts/run_charades_evaluation.ps1' -Smoke -FrameConfig $frame -CaptionConfig $defaultCaption
& $py -B -m modal run -m scripts.modal_charades_captions --system B3 --smoke --batch 12 --long-side 336
& $py -B -m modal run -m scripts.modal_charades_captions --system B3 --smoke --batch 12 --compact
& './scripts/run_charades_evaluation.ps1' -Smoke -FrameConfig $frame -CaptionConfig $compactCaption
& $py -B -m modal run -m scripts.modal_charades_captions --system B2 --queries
& $py -B -m modal run -m scripts.modal_charades_captions --system B2 --workers 3
& $py -B -m modal run -m scripts.modal_charades_captions --system B3 --batch 12 --compact --workers 3
& './scripts/run_charades_evaluation.ps1' -FrameConfig $frame -CaptionConfig $compactCaption
python -B -m pytest -q -p no:cacheprovider
```

The PowerShell evaluator calls `-B -m vi.eval.run_eval` with the frozen dev manifest, query file, index root, separate fitted-statistics directory and the two matching visual configuration files. It runs the full B2 and B3 standalone reports followed by B0,B2,B3 with seed 42 and 10,000 whole-video draws, then invokes the independent verifier. Each configuration pair has its own output directory. Repeating an index command reopens valid matching indexes and builds missing videos.

### Charades full visual indexes, 2026-11-23

Both real indexers completed all 30 frozen videos. The B2 configuration SHA-256 is `47e36134ae570a28312bf531b8ac997e6fa90959caef47d72ac55e921e92dfac`. The compact B3 configuration SHA-256 is `0e837fb426ee865b04f5a60a6a44f71a54ed9b444a1f771b557790ac93817ba0`. The frozen input report's file SHA-256 is `910db39cfe63b7b9be0adaa3e06f991e620a72e2954b78597fef5f7e02c3e075`. Each artifact's file hashes are included in its per-path evaluation report.

| Stage across 30 published indexes | B2 seconds | B3 seconds |
|---|---:|---:|
| GPU model loads, summed over workers | 73.13 | 91.90 |
| Fetch and verify source media | 68.15 | 41.83 |
| Decode original video frames | 14.22 | 14.95 |
| Frame embedding | 139.17 | — |
| Direct SigLIP parity check | 19.02 | — |
| Pixel caption generation | — | 470.64 |
| Local caption embedding | — | 451.57 |

B2 stored 908 JPEG/vector rows at 6.52 frames/s over the measured embedding stage. The largest per-video forward parity error was 6.43e−7. B3 stored 581 caption/vector rows at 0.810 s of T4 generation per window. The 30 clipped tail windows used only in-interval samples. There were no empty captions, repeated frames or failed video publications. The token limit cut off 85 of 581 captions (14.63%). The maximum visual-token count was 320. Peak GPU memory allocated/reserved was 4,591/5,130 MiB for B2 and 10,178/10,744 MiB for B3. Peak local working set during caption embedding was 2,967 MiB. Applying the list rates to recorded worker stages gives about $0.073 for B2 and $0.145 for B3 before startup, idle time and credits. Local text embedding is timed separately.

### Verified first full Charades dev comparison, 2026-11-23

The [combined report](index/charades-sta-dev/results/full-8c48622d52fb5ba9-a7f93ea7d0b3a210/charades-sta/dev_B0%2CB2%2CB3_B2-4698ae309084cf8a_B3-c3a95da72982b73e.json) and [independent verification](index/charades-sta-dev/results/full-8c48622d52fb5ba9-a7f93ea7d0b3a210/verification.json) cover the same 30 videos and 70 ordered answerable query keys. All released rows were retained, including repeated text (69 distinct strings). The verifier matched every ordered prediction with the corresponding B2 and B3 standalone reports and reproduced all 70 B0 trial means, rank-one IoUs and hits. It independently reproduced the paired 10,000 whole-video bootstrap draws using seed 42 and query weighting within each resample. Metrics requiring unanswerable examples are inapplicable.

| System | Raw R@1 at IoU ≥ 0.5 | 95% whole-video interval |
|---|---:|---:|
| B0 random windows | 12.70% (8,887/70,000 trials) | 10.22% to 15.41% |
| B2 frame search | 1.43% (1/70) | 0.00% to 4.55% |
| B3 generated-caption search | 21.43% (15/70) | 10.71% to 34.48% |

| Paired difference | Percentage points | 95% whole-video interval |
|---|---:|---:|
| B2 − B0 | −11.27 | −14.86 to −7.57 |
| B3 − B0 | +8.73 | −1.45 to +20.76 |
| B3 − B2 | +20.00 | +10.00 to +32.79 |

B3's separate dev fit used 2,149 covered bins, mean 0.26759388222 and population SD 0.08041354990. Both real paths used the same one-second peak growth and suppression policy as the fixtures. The combined B0 stage took 33.11 s. B2 reopened indexes in 3.70 s and searched in 0.48 s with the pinned CPU query vectors generated in 35.04 s. B3 reopened indexes in 0.78 s, loaded and encoded query text on CPU in 92.29 s, and searched in 0.12 s. The compact B3 standalone timings were 0.72 s, 66.73 s and 0.09 s respectively. These wall-clock timings include cold starts in the encoding stage and vary with concurrency.

The combined report SHA-256 is `43eb4f8d3ba1df71dd51390918d4ec25ecde8938b8d40536f2fc1e753f127f9d`. Standalone B0, B2 and B3 report SHA-256 hashes are `ec7d6e1961c040ee459a19f00b47052515a040043ee524da249254a9427295e5`, `512b39295f77b00e270aefd08280c979facf49da0a18cfea75aa21e26f689051` and `0737d9a6bc906bd27008569d1902f7e1d1194eb85b90e9849be076cb9434e2cb`. The verifier report hash is `e09ff76a22de711fd315f81eef183e3407926c373a442a41dd16f3464a2ac7d8`.

Inspected source-time playback contact sheets for four comparisons. The [evidence records](index/charades-sta-dev/results/full-8c48622d52fb5ba9-a7f93ea7d0b3a210/evidence/records.json) include ranked windows, contributing captions and actual frame times.

```powershell
$out = "$base/results/full-8c48622d52fb5ba9-a7f93ea7d0b3a210"
$report = "$out/charades-sta/dev_B0,B2,B3_B2-4698ae309084cf8a_B3-c3a95da72982b73e.json"
& $py -B -m scripts.charades_evidence --report "$report" --labels "$base/queries_dev.jsonl" --output "$out/evidence" --query-key 'DRT60/sta-07737' --query-key 'J3UKN/sta-10516' --query-key '1DGC9/sta-10719' --query-key 'F082Z/sta-00963'
```

| Query | Gold seconds | B2 seconds and IoU | B3 seconds and IoU | Evidence |
|---|---:|---:|---:|---|
| DRT60 `sta-07737`, washing hands | 2.2–15.4 | 6–7 (0.076) | 1–17 (0.825) | The stored 6 s JPEG shows the person at the sink. Repeated captions identify handwashing across the interval and support a longer B3 window. |
| 1DGC9 `sta-10719`, waking in the closet | 0–7.8 | 0–11 (0.709) | 9–12 (0.000) | B2 covers the earlier scene even though its peak frame comes later. B3 ranks an accurate description of the subsequent exit with the pillow. |
| J3UKN `sta-10516`, walking through a doorway | 23–32.995 | 30–31 (0.100) | 25–29 (0.400) | The B3 contributor at 25.5–28.5 s and its source frames show the doorway crossing. The predicted interval is too short for the released span. |
| F082Z `sta-00963`, taking a picture | 16.9–32.368 | 19–20 (0.065) | 16–21 (0.250) | The returned windows show an ambiguous phone or object interaction. Captions overlapping gold describe phone handling and camera movement without identifying a photo being taken. |

**B2 decision — fix localization.** All gold spans had sampled frames and 39 rank-one support frames fell inside gold. Temporal growth still produced 65 windows whose lengths precluded a hit. Preserve the validated SigLIP scores and test temporal growth before relying on B2 for action localization.

**B3 decision — keep as a dev candidate.** B3 improved by 20.00 points over B2 and its 8.73-point gain over B0 has an interval that includes zero. The examples identify caption omissions, later lookalike actions and insufficient window length. Twenty-seven rank-one lengths precluded a hit. Token truncation is a concrete limitation to address before freezing a final system. This first full comparison is preserved under its configuration-specific result directory.

The final regression run passed **189 tests in 152.09 s**. A separate synthetic run against the saved M4 fixtures exactly matched ordered predictions, query keys and retrieval metrics for B0 through B3. The fixture report is in `index/charades-sta-dev/fixture-regression/`. The working tree was inspected with read-only Git commands.

Files changed for this milestone are `EXPERIMENTS.md`; `scripts/charades_inputs.py`, `scripts/charades_indexes.py`, `scripts/modal_charades_captions.py`, `scripts/run_charades_evaluation.ps1`, `scripts/charades_evidence.py` and `scripts/verify_charades_results.py`; `vi/eval/run_eval.py`, `vi/eval/frame_eval.py`, `vi/eval/caption_eval.py` and `vi/eval/visual_eval.py`; `vi/search/frame_index.py`, `vi/search/frame_search.py`, `vi/search/caption_index.py`, `vi/search/caption_search.py`, `vi/search/visual_models.py` and `vi/search/visual_provenance.py`; and `tests/test_frame_search.py`, `tests/test_caption_search.py` and `tests/test_visual_real_retrieval.py`.

### Course evaluation strategy adopted, 2026-11-23

The maintainer approved 12 labeled videos from the existing 30, including the two previously used interviews. The assignment guide records the seeded draw, per-video instructions and verification budget. The new work is 60 human queries. Prior entries below retain their original protocols and results.


### Public sample and word-timed indexing

- TVR was investigated as a source of annotated speech queries, but a usable copy of the original audio was unavailable for the pilot. The NMSQA dev sample supplied one approximately 42-second clip and five labeled questions. It is a diagnostic sample rather than the team benchmark.
- Original NMSQA B1 returned windows of 0–28 s or 0–42 s. It hit 0/5 at rank one and 0/5 in the top five at IoU 0.5. Mean rank-one IoU was 0.0369.
- Word-timed indexing preserved Whisper word boundaries on the media clock and stopped treating silent gaps as speech coverage. Videos without audio or speech can produce valid empty indexes. Older indexes still load. The work was checked with 137 tests and the real no-audio AC-03 Lacemaking clip.
- A Modal rerun produced 126 timed words in two passages for NMSQA. B1 still returned the same broad windows on the one-second grid. Its scores stayed at 0/5, 0/5, and 0.0369.
- The word-span variant used contiguous spans of 1, 2, 4, 8, 16, or 32 words within retrieved passages. It tested 642 distinct spans per question. All five questions had an eligible span at IoU 0.5, but none reached the top five. The first eligible ranks were 278, 385, 62, 321, and 431. Two targeted word-span tests passed separately from the 137-test run.
- DistilBERT extractive QA received the full NMSQA transcript and reached 3/5 at rank one. It selected the losing team for the winner question. For the color question it selected the later word “gold” while the reference aligned with the earlier “golden.”

### SP-01 Jane Goodall interview

The frozen labels cover the Institute objective (51–56 s), details of the 1991 program (60–71 s), why Goodall developed Roots and Shoots (250–261 s), and her first reason for hope (271–328 s). The Modal T4 job indexed the 373.57-second interview into 18 passages with 868 timed words. The original L4 job was stopped while waiting for capacity.

| Run | Rank-one hits at IoU ≥ 0.5 | Finding |
|---|---:|---|
| B1 baseline | 0/4 | The returned windows were too broad or in the wrong part of the video. |
| Extractive QA on five original passages | 1/4 | The objective was precise. The program answer gave only its name. The reason for starting the program was substantially correct but stopped too early. |
| Sentence playback | 2/4 | Recovered the 10,000 groups and 100 countries and more of the reason for starting the program. Lead-in made the objective clip too broad. |
| QA with neighboring passages, then sentence playback | 2/4 | QA found “the human brain” for the hope question. Its 2.28-second sentence still omitted the supporting explanation. |
| QA with neighboring passages and numbered-explanation playback | 3/4 | The hope clip ran from 282.20 to 327.36 s and scored 0.792 IoU. The other playback windows retained their sentence boundaries. |

Neighbor retrieval rescored each passage with its immediate predecessor and successor. The hope-answer passage moved from rank 14 to rank 9 as a center and appeared inside the fifth expanded context. Returning those expanded windows directly reduced precision for the other three questions. Use expansion to provide context for QA and derive the playable interval from timed words.

Numbered-explanation playback starts at a sentence-initial ordinal cue such as “Firstly” and uses the end of the final word before the next ordinal cue. Only one of the four questions triggered it. Sentence punctuation is also imperfect in ASR, as shown by the boundary after “Dr.” in the Roots and Shoots explanation.

| Question | Final answer or highlight | Final playback in seconds | IoU |
|---|---|---|---:|
| Institute objective | Protecting chimpanzees, their habitats, and other forms of life | 43.23–56.77 | 0.369 |
| 1991 program | Roots and Shoots | 60.91–70.47 | 0.869 |
| Why Roots and Shoots | Young people had lost hope | 247.28–264.28 | 0.647 |
| First reason for hope | The human brain | 282.20–327.36 | 0.792 |

### SP-07 Noam Chomsky interview

On 2026-11-23 the maintainer supplied four spoken questions. The label snapshot was saved before indexing. The original 318.55-second OGV was uploaded unchanged and the downloaded Modal T4 index matched its SHA-256. The first indexing attempt exposed a Whisper fragment with no positive-duration words. The writer now retains such words within a block that has timed speech and excludes isolated blocks with no timed speech. The regression test passed and the T4 retry produced 20 passages with 665 words. The full suite passed 140 tests after the fix.

The comparison reused SP-01 settings, including dense weight 0.5, identity standardization, the same Qwen and DistilBERT revisions, top five contexts, the same 30-token QA limit, and the same sentence and ordinal playback rules. Gold windows were used only for scoring. Neighbor scoring and all QA and playback stages ran locally.

| Question | Gold interval in seconds | Final answer | Final playback in seconds | IoU |
|---|---:|---|---:|---:|
| NATO defensive alliance | 31–37 | potential Soviet aggression | 27.64–36.98 | 0.639 |
| Gorbachev's agreement | 69–80 | let a united Germany join NATO | 73.40–79.22 | 0.529 |
| Gorbachev's proposal | 122–129 | nuclear-free weapons zone in the region | 122.62–129.86 | 0.812 |
| Obama's national security advisor | 236–241 | James Jones | 236.68–252.62 | 0.260 |

B1's returned top window hit 0/4 at IoU 0.5. QA phrase windows hit 0/4 with original contexts and 1/4 with expanded contexts. Sentence playback hit 3/4 with either context method. No sentence triggered the numbered-explanation rule. The assistant checked the transcript text in all four human-labeled intervals for qualitative agreement. These are descriptive results for one fresh dev interview with four questions.

Artifacts are in `index/sp07-diagnostic/`. Inputs and hashes are in `inputs.json` and `labels-before-index.jsonl`. Reports are in `report.json`, `neighbor-retrieval.json`, `expanded-qa-report.json`, and `ordinal-playback-report.json`.

### Shorter playback for factual identity questions, 2026-11-23

Used both saved word-timed indexes, expanded QA predictions and ordinal playback reports. The comparison verified that each interview's current labels matched its pre-index snapshot and the reports' gold windows. Retrieval and QA predictions were reused locally. No Modal job ran.

The candidate applies only to sentence playback for questions beginning with “who is” or “who was.” The word immediately before the predicted name must match the last word of the question and end in a comma. Each answer word must start with a capital letter, and the name must also end in a comma. When these conditions hold, keep the sentence start and end at the final answer word. All other cases retain their prior playback.

| Interview | Query | Previous playback (s) | Candidate playback (s) | Previous IoU | Candidate IoU |
|---|---|---:|---:|---:|---:|
| SP-01 | q01 objective | 43.23–56.77 | 43.23–56.77 | 0.369 | 0.369 |
| SP-01 | q02 program | 60.91–70.47 | 60.91–70.47 | 0.869 | 0.869 |
| SP-01 | q03 motivation | 247.28–264.28 | 247.28–264.28 | 0.647 | 0.647 |
| SP-01 | q04 first reason for hope | 282.20–327.36 | 282.20–327.36 | 0.792 | 0.792 |
| SP-07 | q01 defensive alliance | 27.64–36.98 | 27.64–36.98 | 0.639 | 0.639 |
| SP-07 | q02 agreement | 73.40–79.22 | 73.40–79.22 | 0.529 | 0.529 |
| SP-07 | q03 proposal | 122.62–129.86 | 122.62–129.86 | 0.812 | 0.812 |
| SP-07 | q04 advisor | 236.68–252.62 | 236.68–239.64 | 0.260 | 0.592 |

The 2.96-second clip reads “Obama's national security advisor, James Jones,” in the timed transcript. It gives the requested relationship and full name, cutting 12.98 seconds from the old clip and omitting the subsequent biography and NATO discussion. The fixed label is 236–241 s. The bare QA name at 238.90–239.64 s scored 0.148. This was a transcript-based check of content. Listening quality at the cut remains untested.

Rank-one hits at IoU ≥ 0.5 went from 3/4 to 3/4 on SP-01 and from 3/4 to 4/4 on SP-07. All seven other windows were identical, including the 45.16-second numbered explanation. The rule was designed on the only triggering case, so these are exploratory regression results. Baseline B1 had scored 0/4 on each interview.

Reproduce from the repository root with `& '.\index\pilot-venv\Scripts\python.exe' -B -m scripts.compare_identity_playback`. The script is [compare_identity_playback.py](scripts/compare_identity_playback.py). Per-query outputs are in [SP-01](index/sp01-diagnostic/identity-playback-report.json) and [SP-07](index/sp07-diagnostic/identity-playback-report.json), both local-only reports.

### Public dataset check before further annotation, 2026-11-23

The [official NMSQA release](https://github.com/DanielLin94144/DUAL-textless-SQA) documents question text and audio, full passage audio, and answer start/end times in seconds on the full passage clock. [Release metadata](https://huggingface.co/datasets/voidful/NMSQA/blob/f30a459f14989fdf557fca6c894c26bbdef56926/dataset_infos.json) lists 10,570 dev examples. Dev speech is synthesized and the targets are extractive answer spans. The existing local 42.216-second sample and five labels confirm compatibility on one passage. This check did not download the full split or run a new evaluation.

Suggested next comparison before further manual labeling: freeze a reproducible sample of fresh NMSQA dev passages and all their eligible questions, index each full recording once, and compare B1 with the 1,000-trial B0 on identical keys. Report raw rank-one IoU ≥ 0.5 hits and how often the B1 window lengths could reach that threshold given the gold lengths. Keep the public diagnostic distinct from the formal team-dev gate.

### Fresh NMSQA dev comparison, 2026-11-23

Downloaded the first audio-bearing dev Parquet shard from [NMSQA_audio revision f733eed2](https://huggingface.co/datasets/voidful/NMSQA_audio/tree/f733eed2c8862d0fba8ca78de3a82844c3bf82d4). The shard contains 504 rows and has SHA-256 `bd14805fd5f8fa9773875564bd8699dd63f70f5842f17b4e88e3bb8f644e12e5`. The first validation attempt encountered a missing full-audio field. The final sampling frame excludes the two shard-edge passages, the original pilot passage, and two passages with missing passage or question audio. Seed 20261123 selected 12 of 25 eligible passages containing 191 questions and 507.79 seconds of passage audio. Full recordings were identical across corresponding question rows. FFmpeg decoded every selected passage and question recording. All published full-recording answer spans passed duration checks, and question IDs were unique. The frozen input and file hashes are in `index/nmsqa-dev-comparison/sample.json`.

The comparison uses [scripts/nmsqa_dev_comparison.py](scripts/nmsqa_dev_comparison.py) with the project-local pilot Python. Run it as `-B -m scripts.nmsqa_dev_comparison freeze`, then `-B -m scripts.nmsqa_dev_comparison evaluate` with `HF_HOME` set to the absolute path of `index/pilot-model-cache`. The optional `b0` stage scores the frozen sample independently. Dependencies added to the local pilot environment include faster-whisper 1.2.1, CTranslate2 4.6.0 and PyArrow 26.0.1. The main repository test suite passed 140 tests in 85.82 s.

B0 produced **1.760%** raw rank-one recall at IoU ≥ 0.5 (95% passage-bootstrap interval 1.034%–2.755%). It uses 1,000 trials per question, five randomly ranked candidates per trial, and the pooled gold lengths from the frozen sample. The trial generation seed is 0. The 10,000 passage-bootstrap draws use seed 42. The per-question trial counts are in `index/nmsqa-dev-comparison/b0-report.json`.

B1 uses the earlier pilot's 0.5 dense weight, 0.7 window threshold parameter and identity standardization. It indexes audio with the pinned Whisper turbo revision `0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf` using English, word timestamps, batch size 8 and CPU int8. Qwen uses the previously cached revision and normalized embeddings. The Whisper weights download stalled repeatedly before completing. The final binary matched the published SHA-256. The initial local B1 attempt was stopped after writing one index and stalling on query encoding. The retry reused that verified index and shares one Qwen instance for passage and batched query embeddings.

| System | Raw rank-one recall at IoU ≥ 0.5 | 95% passage-bootstrap interval |
|---|---:|---:|
| B0 | 1.760% (3,361 hits over 191,000 trials) | 1.034% to 2.755% |
| B1 | 0.000% (0/191) | 0.000% to 0.000% |
| B1 minus B0 | −1.760 percentage points | −2.755 to −1.034 percentage points |

B1 returned 191 in-bounds windows. Their lengths ranged from 11.54 to 128.76 seconds, with a median of 24.43 seconds. The 311 published reference spans had a median length of 0.86 seconds and a maximum of 4.51 seconds. For every prediction, the best length-only IoU ceiling across the question's references was below 0.5. This establishes a window-length failure on the sampled extractive questions. Passage ranking quality still needs a coverage check.

Validated 12 saved indexes, exact question-key coverage in both systems, matching B0 trial counts in the standalone and combined reports, and the same frozen-input hash in both reports. The [combined report](index/nmsqa-dev-comparison/report.json) contains per-query IoU, returned windows and length ceilings plus the paired bootstrap. The sample is a public diagnostic drawn from one shard of synthesized speech. The formal team-dev milestone remains open.

### B1 passage coverage on the frozen NMSQA sample, 2026-11-23

Reused the 12 local word-timed indexes, 191 questions and B1 scoring settings from the comparison above. Ranked indexed units by the combined B1 score before window extraction, breaking ties by unit ID. Measured whether any ranked passage contained at least one entire labeled interval on the media clock. Also computed the highest possible IoU from any positive-duration contiguous timed-word span in each candidate passage. The latter metric uses labels only for evaluation and measures temporal feasibility, without testing which words an extractor would select.

| Candidate pool | Questions with full interval contained | Questions with a possible word-span hit at IoU ≥ 0.5 |
|---|---:|---:|
| Top one | 164/191 | 169/191 |
| Top three | 180/191 | 183/191 |
| Top five | 181/191 | 184/191 |
| All | 181/191 | 184/191 |

Six recordings had one indexed unit, and the maximum was five, so top five examined the entire candidate pool. For the 99 questions on recordings with multiple units, top one covered 78 full intervals and supported 79 possible word-span hits. Top three covered 94 full intervals and supported 93 possible hits. This supports testing a fixed answer extractor on the top one and top three passages. Seven questions had no contiguous word span meeting 0.5 IoU anywhere in their index.

From the repo root, set `HF_HOME` to the absolute path of `index/pilot-model-cache` and run `& '.\index\pilot-venv\Scripts\python.exe' -B -m scripts.nmsqa_passage_coverage`. The [script](scripts/nmsqa_passage_coverage.py) verifies the frozen sample against the baseline report and writes the [per-query report](index/nmsqa-dev-comparison/passage-coverage-report.json) with rankings, index hashes and scores. The oracle matched an independent enumeration check, including a zero-duration word, nonmonotonic end times, multiple labels and an empty passage. The repository test suite passed 140 tests.

### Fixed extractive QA on B1 passages, 2026-11-23

Reused the frozen 191 NMSQA questions, 12 word-timed indexes, saved B1 passage rankings and original B0 and B1 baseline scores. Ran cached DistilBERT SQuAD revision `564e9b582944a57a3e586bbb98fd6f0a4118db7f` on CPU with batches of eight. For each retrieved passage, chose the highest sum of start and end logits over context spans up to 30 tokens, then mapped the tokenizer character offsets to Whisper word times. Each variant returned the highest-scoring span among its first one or three B1 passages, with ties going to the earlier passage. The ranker and extractor used the question text and indexed transcript. Labels entered only when scoring the selected intervals.

| System | Raw rank-one recall at IoU ≥ 0.5 | 95% passage-bootstrap interval | Mean IoU |
|---|---:|---:|---:|
| B0 random windows | 1.76% | 1.03% to 2.75% | — |
| B1 playback windows | 0.00% (0/191) | 0.00% to 0.00% | — |
| B1 top one + QA | 71.20% (136/191) | 61.90% to 80.00% | 0.559 |
| B1 top three + QA | 73.82% (141/191) | 64.57% to 81.90% | 0.580 |

Using 10,000 paired passage-bootstrap draws with seed 42, top one beat B0 by 69.44 percentage points (95% interval 60.28 to 78.12), and top three beat B0 by 72.06 points (62.84 to 80.10). Top three gained seven hits and lost two relative to top one, for a net 2.62-point gain (0.00 to 5.13). The comparison supports adding extraction for these short answer spans. The advantage of the larger candidate pool remains uncertain. The formal team-dev gate is open.

From the repository root, run `& '.\index\pilot-venv\Scripts\python.exe' -B -m scripts.nmsqa_extractive_qa` with the cached model at the path above in the local artifacts. The [script](scripts/nmsqa_extractive_qa.py) verifies input and index hashes and saves candidate spans, selected clips and paired statistics in the [per-question report](index/nmsqa-dev-comparison/extractive-qa-report.json). Independently verified all 191 query keys, candidate prefixes, winning scores, media bounds and IoUs. Each variant returned 191 positive-duration clips. The repository test suite passed 140 tests.

### Frozen extractor regression on SP-01 and SP-07, 2026-11-23

Froze the NMSQA setup at the top three original B1 passages, DistilBERT SQuAD revision `564e9b582944a57a3e586bbb98fd6f0a4118db7f`, and a maximum of 30 context tokens. The highest start-plus-end logit sum wins, with ties across passages favoring the earlier B1 rank. Reused the NMSQA extraction code, the saved B1 candidate order, both interview indexes and both pre-index label snapshots. Applied the existing sentence, ordinal and role-and-name playback rules to the newly selected highlights. The frozen labels match the current dev file. All eight selected playback windows contain the highlight and lie within the recording.

| Interview | B1 baseline | Frozen extractor highlights | Frozen extractor with playback | Previous best playback |
|---|---:|---:|---:|---:|
| SP-01 | 0/4 | 1/4 | 2/4 | 3/4 |
| SP-07 | 0/4 | 0/4 | 4/4 | 4/4 |

Counts are rank-one hits at IoU ≥ 0.5 against each question's existing playback label. Highlights can identify the answer with low IoU against a wider playback label. Seven of eight playback windows reproduced the previous best pipeline. SP-01 q04 regressed from 0.792 to 0.000 IoU. The original top-three candidates stopped at 276.64 s, before “the human brain” in the first reason for hope, and the extractor selected the Institute objective at 51.99–56.77 s. The earlier pipeline used neighboring passages to find the answer and ordinal playback to include the explanation. SP-07 q04 still selected “James Jones” and used the 236.68–239.64 s clip with his role, scoring 0.592 IoU.

Run `& '.\index\pilot-venv\Scripts\python.exe' -B -m scripts.interview_extractor_regression` from the repository root. The [regression script](scripts/interview_extractor_regression.py) uses the cached extractor and local artifacts. The [report](index/interview-extractor-regression.json) records the frozen config, hashes, ranked candidates, selected highlights, playback text and IoUs. The fresh SP-03 recording is available at `index/team-media/sp-03-alyssa-wright.ogv` and has no questions in the current dev labels.

### Human-recorded NMSQA test data, 2026-11-23

Downloaded the original test Parquet from `voidful/NMSQA_audio` revision `f733eed2c8862d0fba8ca78de3a82844c3bf82d4` into `index/nmsqa-human-test/test.parquet`. Its SHA-256 is `b13b7e630ef5b1badbc798c8c5332c56aa02006384c6f250c060179b46895c9e`. It contains 171 unique questions and 267 finite, ordered full-recording answer spans. All of its audio fields are null. The authors' original SharePoint link returned HTTP 404. Their remaining audio archive was verified to be 27.2 GB and begins with dev audio.

Located a test-only [GSQA mirror](https://huggingface.co/datasets/GSQA/NMSQA-test/tree/39b80eb7f5135c0571db23049a2ba4837b41b0cf) with three shards totaling 1,169,237,961 bytes. The pinned source metadata and integrity hashes are in `index/nmsqa-human-test/gsqa-release.json`. Full-file transfers stalled and were retried using verified byte ranges. The first mirror example matched the original question, context and answer labels, and its full recording, segment and question audio all decoded.

All three shards matched their published SHA-256 hashes. Every mirror question ID, question text, passage text and answer structure matched the original Parquet metadata. FFmpeg decoded all 513 audio files, covering full passages, passage segments and spoken questions. The 171 full recordings are distinct by decoded PCM hash and total 4.50 hours. All 267 full-recording reference intervals fit within both the decoded and probed recording durations. An independent check recomputed every exported audio file hash and verified the manifest links. All 171 questions were retained.

The raw shards and extracted audio are in `index/nmsqa-human-test/` and its `audio/` subdirectory. The frozen [sample manifest](index/nmsqa-human-test/sample.json) has SHA-256 `916f2f8b490edfbaf6beb483e6e3b53c91f24ef031ba6270837f0cf3c3ca3bbf`. Reproduce validation from the repo root with `& '.\index\pilot-venv\Scripts\python.exe' -B -m scripts.validate_nmsqa_human_test`. The [validator](scripts/validate_nmsqa_human_test.py) writes the normalized manifest after checking the released inputs. The repository test suite passed 140 tests in 44.10 s. Indexing and evaluation are the next stage.

### Human-speech evaluation launch, 2026-11-23

Started the comparison over the 171 frozen human recordings. The test runner uses the same Whisper turbo CPU int8 setup, Qwen revision, B1 scoring and window settings, and top-three DistilBERT start/end scoring with a 30-token answer limit as the dev comparison. B0 used the saved dev answer-length pool, with 1,000 trials per question. It scored **0.684%** rank-one recall at IoU ≥ 0.5 (1,170 hits across 171,000 trials), with a 95% whole-recording bootstrap interval of 0.587% to 0.795%. The [B0 report](index/nmsqa-human-test/b0-report.json) pins the test manifest and dev report hashes.

The [test runner](scripts/nmsqa_human_test.py) shares the dev indexing helper and frozen extractor. Each completed index is reopened and checked before scoring. Runs save index directories under `index/nmsqa-human-test/indexes/` and provenance-checked predictions under `index/nmsqa-human-test/predictions/`. The first 47.55-second recording took 89.6 seconds including Whisper initialization. The log is `index/nmsqa-human-test/evaluation.log`. The repository test suite passed 140 tests in 81.25 s.

To reproduce or resume in a single process, run from the repository root:

```powershell
$env:HF_HOME = (Resolve-Path index/pilot-model-cache).Path
$env:HF_HUB_OFFLINE = '1'
& '.\index\pilot-venv\Scripts\python.exe' -B -u -m scripts.nmsqa_human_test evaluate
```

### Human-speech evaluation results, 2026-11-23

The local CPU run completed at 14:06 PKT. The [full report](index/nmsqa-human-test/report.json) contains all 171 questions. The 95% intervals use 10,000 whole-recording bootstrap draws with seed 42.

| System | Rank-one recall at IoU ≥ 0.5 | 95% interval | Mean IoU |
|---|---:|---:|---:|
| B0 random windows | 0.684% | 0.587% to 0.795% | — |
| B1 playback windows | 1.170% (2/171) | 0.000% to 2.924% | 0.085 |
| B1 top three + DistilBERT | 60.819% (104/171) | 53.801% to 68.421% | 0.484 |

B1 beat B0 by 0.49 percentage points, with a paired 95% interval of −0.74 to 2.29 points. B1 with extraction beat B0 by 60.13 points (53.01 to 67.67) and B1 by 59.65 points (52.05 to 67.25). B1 returned a window for every question, and the window length alone precluded a hit on 162/171. Extraction improved short-answer localization on human-recorded NMSQA. The formal team-dev gate remains open.

Independently verified frozen sample hash, exact query keys across systems, equality with the 171 saved prediction checkpoints and the standalone B0 report, clip bounds, and recomputed per-question IoUs and hit totals.

### B2 frame retrieval and synthetic dev integration, 2026-11-23

Rebuilt both CPU fixtures with the unchanged `make_stub_indexes` writer and used [all nine fixture queries](data/synthetic/dev_labels.jsonl) across `stub-spoken` and `stub-visual` (five answerable, four unanswerable). The reader opens SQLite read-only and loads 16-dimensional float32 frame vectors with NumPy pickle disabled. It validates the video identity, vector row alignment, unit norms, and paths to JPEGs inside the index. The deterministic text encoder uses the existing SHAKE-256 fixture encoder. B2 scores cosine with sigmoid logit scale 1 and bias 0, takes the maximum in each sampled one-second bin, leaves gaps uncovered, and uses identity standardization. It grows over scores strictly above 0.7 times the peak, suppresses overlap strictly above 0.5 IoU, and returns up to five windows. The strongest supporting frame supplies the JPEG and raw score. Evidence ties favor the lowest frame ID. Only the selected video and query text enter retrieval.

The proposed fixture scoring and projection conventions were applied as written. The B2 reader excludes timestamps equal to the video duration even though the shared duration validator permits equality for frame records. Such a timestamp cannot be in a half-open result window that ends within the video. The existing fixture rows all precede the video end.

Injecting embedding row 2 for `stub-visual` returned `[8, 9)` at rank one and score `0.7310585786300049`. The selected `frames/f0008.jpg` opened as a valid JPEG. The [controlled result](index/b2-fixture/results/controlled-stub-visual-8s.json) and [JPEG](index/b2-fixture/indexes/stub-visual/frames/f0008.jpg) are local artifacts. The automated regression also checks projection ties, gaps, fractional-duration clipping, empty indexes, corrupted inputs, and preservation of an existing report when a rerun fails.

```powershell
python -B -m scripts.make_stub_index --output-dir index/b2-fixture/indexes
python -B -m vi.eval.run_eval --split dev --systems B2 --index-root index/b2-fixture/indexes --output-dir index/b2-fixture/results
python -B -m vi.eval.run_eval --split dev --systems B0,B2 --index-root index/b2-fixture/indexes --output-dir index/b2-fixture/results
python -B -m vi.eval.run_eval --split dev --systems B0,B1,B2 --index-root index/b2-fixture/indexes --output-dir index/b2-fixture/results
python -B -m pytest -q -p no:cacheprovider
```

Reports are [B2](index/b2-fixture/results/dev_B2.json), [B0 and B2](index/b2-fixture/results/dev_B0,B2.json), and [B0, B1 and B2](index/b2-fixture/results/dev_B0,B1,B2.json). Verified identical ordered B2 predictions in all three and the same nine query keys in every evaluated system. All 45 B2 candidate windows were ranked by descending score, lay within their videos, and contained the stored timestamps of their referenced JPEGs.

B0 used 1,000 trials per query, five candidates per trial, and generation seed 0. The paired report used 10,000 whole-video bootstrap draws with seed 42. At rank one and IoU ≥ 0.5 on the two answerable visual queries, B0 trial-mean recall was 14.0% (6.9%–21.1%), B2 was 0/2, and the paired B2 minus B0 difference was −14.0 percentage points (−21.1 to −6.9). Across all five answerable queries, B0 trial-mean recall was 24.9%, B1 was 0/5 and B2 was 0/5. The one-second fixture windows could reach at most 0.2 IoU with any gold interval, and the frame vectors are seeded random values. This run verifies integration. The formal team-dev benchmark and real SigLIP 2 evaluation remain open.

The first focused test run exposed an incorrect new test expectation of three spoken queries. The fixture has one answerable spoken query, and the assertion was corrected. The full suite passed **155 tests in 88.77 s**. `git diff --check` passed.

Independent review on 2026-11-23 rebuilt the two fixtures in a temporary directory and reran all three CLI selections above with default settings. The full suite passed 155 tests in 73.43 s. In the saved reports under `index/b2-fixture/results/`, all systems had the same nine query keys and all three B2 prediction lists matched. Independent SHAKE-256 encoding and cosine/sigmoid scoring reproduced the rank, score and time bounds of all 45 candidate windows, and their JPEGs verified successfully. The review identified the legacy `synthetic-sha256` query encoder identifier as ambiguous because the implementation uses SHAKE-256.

### B2 query encoder metadata correction, 2026-11-23

The B2 fixture reports now record `query_encoder.algorithm` as `SHAKE-256` for each video and retain `synthetic-sha256` as the legacy model identifier. The shared encoder and B1 metadata serialization were preserved. The focused CLI regression checks the new B2 field in all three report configurations and verifies B1's existing metadata format.

Copied the three saved reports to [the pre-correction snapshot](index/b2-fixture/reports-before-shake256-metadata/). Reran the same three evaluation commands above with their default settings, using the original `index/b2-fixture/indexes` paths and writing to [the original results directory](index/b2-fixture/results/). Each regenerated report's ordered predictions for all nine queries matched its saved report byte for byte after JSON serialization, including scores, window bounds, and JPEG paths. Both frame-vector SHA-256 hashes matched the saved reports. Aside from timing and the added B2 algorithm field, all report data matched, including the B1 report.

The focused test (`python -B -m pytest -q -p no:cacheprovider tests/test_frame_search.py::test_b2_cli_parity_and_failed_rerun`) passed in 11.49 s. The full suite passed **155 tests in 70.45 s**. B3 caption search remains the next implementation step. Manual labeling is paused and the formal team-dev benchmark remains open.

### B3 caption retrieval and synthetic dev integration, 2026-11-23

Rebuilt the two CPU fixtures with the existing writer. The caption reader opens SQLite read-only and checks fixture and encoder metadata, contiguous zero-based caption IDs, nonblank text, finite half-open intervals within the video and row-aligned, finite, normalized float32 vectors of the recorded dimension. It preserves the five `stub-spoken` captions and three `stub-visual` captions with their overlaps. B3 ran with `index.sqlite`, `meta.json` and `captions.npy` after the regression test removed transcript and frame files.

B3 uses Lucene BM25 with B1 tokenization, `k1=1.5`, `b=0.75`, query-token normalization, and raw cosine with equal weights of 0.5. A nonblank query with no tokens has zero lexical contribution. The CLI uses the deterministic SHAKE-256 query encoder. Projection takes the maximum over captions with positive overlap in each one-second bin, leaving gaps uncovered. Window extraction uses identity standardization, earliest-bin plateau seeds, growth strictly above 0.7 times the seed score, overlap suppression strictly above 0.5 IoU and a five-window limit. Confidence is the sigmoid of the top score. Empty indexes abstain at zero confidence.

The controlled query “sands down the smooth wooden edges” on `stub-visual` used a query vector aligned to caption row 2. Rank one was `[10, 18)` with “The craftsman sands down the smooth wooden edges.” In `[10, 11)` the wood-shavings caption from row 1 also overlaps, and row 2 supplies the bin maximum. The controlled test computed BM25 and cosine independently before checking the weighted sum. Coverage also includes exact and fractional boundaries, tied contributors, gaps, invalid artifacts, explicit real-mode rejection, and preservation of an existing report after a failed rerun.

The first full suite passed 183 tests. The initial report verification exposed an inconsistency in component attribution when a lower local peak's window grew far enough to include a higher peak. B3 now reports the raw components of the lowest-ID contributor matching the window's seed score and retains all captions that supply a bin maximum as evidence. A focused regression covers both overlapping windows. The CLI configurations and full suite were rerun after the correction.

```powershell
python -B -m scripts.make_stub_index --output-dir index/b3-fixture/indexes
foreach ($systems in @('B3', 'B0,B3', 'B0,B1,B2,B3')) {
    python -B -m vi.eval.run_eval --mode synthetic --split dev --systems $systems --index-root index/b3-fixture/indexes --output-dir index/b3-fixture/results
    if ($LASTEXITCODE -ne 0) { throw "Evaluation failed for $systems" }
}
Get-Content -Raw index/b3-fixture/verify_results.py | python -B -
python -B -m pytest -q -p no:cacheprovider
```

The [controlled result](index/b3-fixture/results/controlled-stub-visual-sanding.json) records all three caption rows and their scores. Row 2 had raw BM25 2.377928, cosine 1.000000 and combined score 0.698161. Row 1 had BM25 0.262546, cosine −0.340935 and combined score −0.148589. The winning window's confidence was 0.667780.

The saved [B3](index/b3-fixture/results/dev_B3.json), [B0 and B3](index/b3-fixture/results/dev_B0,B3.json), and [B0 through B3](index/b3-fixture/results/dev_B0,B1,B2,B3.json) reports used all nine existing queries, including five answerable and four unanswerable. Ordered B3 predictions, scoring settings, and index identities matched across all three reports. Every selected system reported the same nine query keys. B0, B1, and B2 matched the prior combined B2 report after excluding CPU timings and accounting for the new fixture root in B2 JPEG paths. The prior B0 subgroup, spoken and visual comparisons matched as well.

Both runs containing B0 produced the same temporal comparison on `stub-spoken/syn-dev-003` and `stub-visual/syn-dev-007`. At rank one and IoU ≥ 0.5, B3 hit 2/2 and the mean of B0's per-query trial recalls was 38.1%. B0 used 1,000 trials per query, five candidates per trial and generation seed 0. With 10,000 paired whole-video draws at seed 42, the estimated difference was +61.9 percentage points with a 95% interval of +59.2 to +64.6 points. Across all five answerable fixture queries, B3 hit 2/5, B1 and B2 hit 0/5, and B0's trial-mean recall was 24.9%. The controlled retrieval and reproducibility checks are the fixture acceptance criteria. The formal team-dev benchmark decision remains open before fusion. Manual annotation stays paused.

The final full suite passed **184 tests in 102.98 s**. The saved-report verification and `git diff --check` passed.

Independent B3 review on 2026-11-23 reran the full suite with `python -B -m pytest -q -p no:cacheprovider` (184 passed in 83.80 s). Across the three saved reports in `index/b3-fixture/results/`, all nine ordered B3 predictions matched and the two paired temporal comparisons agreed. Recomputing Lucene BM25, SHAKE-256 query vectors, cosine scores and per-bin caption contributors from the saved indexes reproduced component scores and evidence for all 17 returned windows. Both temporal queries had rank-one IoU 1.0. The review found no required fixture changes. The formal M4 benchmark decision remains the next open step.

## Local reproduction and artifacts

`index/` is Git-ignored. These paths identify artifacts from this workspace. Preserve or regenerate them when moving to another machine. The key settings and results above remain available from this document.

| Artifact | Location |
|---|---|
| NMSQA source, labels, and initial report | `index/nmsqa-feasibility/` |
| NMSQA word-timed index, B1 rerun, word-span and QA reports | `index/nmsqa-feasibility/rerun-d4938b21c7b449c9b7efba50a89208bb/` |
| SP-01 word-timed index and label snapshot | `index/sp01-diagnostic/index/` and `index/sp01-diagnostic/labels-before-index.jsonl` |
| SP-01 baseline, sentence playback, and neighbor retrieval | `index/sp01-diagnostic/report.json`, `sentence-playback.json`, and `neighbor-retrieval.json` |
| SP-01 expanded QA and numbered explanation | `index/sp01-diagnostic/expanded-qa-report.json` and `ordinal-playback-report.json` |
| SP-01 experiment scripts | `index/sp01-diagnostic/compare.py`, `neighbor_retrieval.py`, `expanded_qa.py`, and `ordinal_playback.py` |
| B3 CPU fixture indexes and verification | `index/b3-fixture/indexes/`, `index/b3-fixture/results/`, and `index/b3-fixture/verify_results.py` |

The Qwen embedding cache is `index/pilot-model-cache/`, revision `97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3`. B1 used dense weight 0.5, alpha 0.7, and identity standardization for the pilots. Extractive QA used `distilbert/distilbert-base-cased-distilled-squad` at revision `564e9b582944a57a3e586bbb98fd6f0a4118db7f` and a 30-token maximum answer. The local QA cache is under `index/nmsqa-feasibility/qa-model/`. Gold intervals were used for evaluation after retrieval and answer selection.

From the repo root, rerun the final playback stage with the saved QA report and timed index. This uses no Modal compute.

```powershell
$env:PYTHONPATH = (Get-Location).Path
& '.\index\pilot-venv\Scripts\python.exe' -B '.\index\sp01-diagnostic\ordinal_playback.py'
```

To reproduce the full SP-07 diagnostic locally from the saved index, run this from PowerShell. It reads the existing artifacts and regenerates the local reports.

```powershell
Set-Location -LiteralPath 'D:\AI Engineering\Project' -ErrorAction Stop
$env:PYTHONPATH = (Get-Location).Path
$env:PYTHONUTF8 = '1'
$env:HF_HUB_OFFLINE = '1'
$env:HF_HOME = (Resolve-Path 'index/pilot-model-cache').Path
foreach ($stage in @('compare', 'neighbor_retrieval', 'expanded_qa', 'ordinal_playback')) {
    & '.\index\pilot-venv\Scripts\python.exe' -B "index/sp07-diagnostic/$stage.py"
    if ($LASTEXITCODE -ne 0) { throw "SP-07 stage failed: $stage" }
}
```

## Recording new work

After each meaningful experiment or milestone, record the date, the question being tested, the inputs and settings, the result, and the decision it supports. Include failed runs when they explain a choice or blocker. Link the report or script and identify any local-only artifacts. Refresh **Current state** and **Next implementation steps** when the handoff changes.
