# Natural-Language Video Investigator: report draft

Course AI Engineering (AI3007). Team: Yesaullah Sheikh (lead) and Murtaza Jafri.

**Status: draft written by AI runs on 2026-11-28 and revised 2026-11-29 and 2026-11-30, not yet reviewed by the team.** The one-time held-out evaluation was run on 2026-11-29; its result is in section 4.10. Every other result below is a development or public-benchmark result.

Paths under `index/` are local artifacts that Git does not track.

## 1. Summary

- **Held-out result:** on six videos kept for the final test, the frozen baseline's first result matched the labeled moment for **0 of 24** answerable questions. With no abstention it answered all 12 unanswerable questions; at the calibrated threshold it accepted nothing.
- The system finds moments in a video from a typed question. It indexes speech (Whisper), frames (SigLIP 2) and short clip captions (Qwen3-VL), routes each question to speech or frames, and returns playable windows with evidence.
- On 32 team development questions (24 answerable, 8 unanswerable), the first result overlapped the labeled moment well enough (IoU at least 0.5) for 6 answerable questions with the frozen baseline and 9 with the candidate.
- Reviewed for completeness, the baseline answered 14 of 24 fully and the candidate 11 of 24. The release rule therefore kept the baseline.
- The calibrated "no confident match" threshold rejected all 8 unanswerable questions and also 18 of the 24 answerable ones. It can never accept a spoken answer.
- The demo searches ten development videos on a laptop CPU and can index an uploaded clip. It always returns results and shows a confidence band instead of abstaining.
- An AI check of 30 example demo questions (not independent, audio not heard) judged the first result correct for 7, partly correct for 8 and wrong for 8; the other 7 had no answer in the video, with 6 correctly marked weak and 1 confidently wrong.
- The development counts are small and those videos shaped the design. The baseline's 6 of 24 there was not repeated on the held-out videos. The candidate, which the demo uses, was not scored on them.

## 2. What was built

### 2.1 Indexing

| View | Model and setting | Used for |
|---|---|---|
| Speech | faster-whisper `turbo`, English, word timestamps; Qwen3-Embedding-0.6B and BM25 over passages and sentences | Spoken questions |
| Frames | `google/siglip2-so400m-patch16-384`, float32, one frame per second | Visual questions |
| Captions | Qwen3-VL-4B-Instruct on 3 s windows at 1.5 s stride, four frames at 336 px, 48-token cap | Evidence text; caption-only benchmark path |

Model revisions are pinned in the index metadata; see [Charades visual smoke proof](../EXPERIMENTS.md#charades-visual-smoke-proof-2026-11-23). Search compares vectors directly; the code does not use FAISS.

### 2.2 Search

A rule-based router reads only the question text and the available indexes. It chooses speech, frames or a mixed route. The frozen **baseline** returns the classical peak-growth windows. The frozen **candidate** returns transcript sentences and adjacent sentence pairs for speech and fixed 8-second windows for frames. Both are defined in the [final comparison protocol](../plans/final-retrieval-execution.md).

### 2.3 Application

A FastAPI server and a React interface (first built with Lovable) provide a video picker, a question box, up to five result cards with transcript, caption and frame evidence, playback that stops at the window end, and a diagnostics panel. Ten development videos are searchable; the four added on 28 November carry a note that their answers have not been evaluated. Upload is off by default and indexes the first two minutes on Modal or on the laptop. Five search variants can be selected, with `candidate` as the default (section 4.7). A result that mostly repeats a higher one says so. Design and checks: [demo plan](../plans/demo-app.md).

## 3. Data and protocol

| Set | Size | Role | Notes |
|---|---|---|---|
| Team dev | 6 videos, 32 questions | Development | 8 interview questions were seen during design; 24 later questions began as an AI-written draft (section 9) |
| Team held-out | 6 videos, 36 questions (24 answerable, 12 not) | Final evaluation | Scored once on 2026-11-29. Labels kept by the team lead, outside the repository |
| Public calibration | 7 questions from YTCommentQA (4 answerable, 3 not) | Abstention threshold only | Reviewed by the team lead |
| Charades-STA dev | 30 videos, 70 queries | Visual benchmark | Calibration and test slices were not run |
| NMSQA dev | 12 passages, 191 questions, synthesized speech | Speech diagnostic | One shard |
| NMSQA test | 171 questions, 171 recordings, human speech | Speech diagnostic | Evaluated once |

A rank-one hit means the first returned window has temporal IoU of at least 0.5 with a labeled interval. Intervals below are 95% bootstrap intervals over whole videos or recordings, 10,000 draws, seed 42.

## 4. Results

### 4.1 Visual retrieval on Charades-STA dev (70 queries)

| System | Rank-one hits at IoU 0.5 | 95% interval |
|---|---:|---:|
| Random windows (B0) | 12.70% | 10.22 to 15.41 |
| Frame search, classical windows (B2) | 1.43% (1/70) | 0.00 to 4.55 |
| Caption search (B3) | 21.43% (15/70) | 10.71 to 34.48 |
| Frame search, fixed 8 s windows | 51.43% (36/70) | see note |
| Equal-weight fusion of frames and captions | 8/70 | worse than either use alone |

- B3 minus B0 was +8.73 points with an interval of −1.45 to +20.76, which includes zero ([first full comparison](../EXPERIMENTS.md#verified-first-full-charades-dev-comparison-2026-11-23)).
- The best frame fell inside the labeled interval for 39/70 queries, but the classical rule returned a median window of 1 s. Fixed 8-second playback recovered 35 of those 39. The width was chosen by five-fold selection grouped by video on this same dev set, and the mean labeled length is 8 s. Against B0 the gain was 38.73 points (23.20 to 53.58) ([playback follow-up](../EXPERIMENTS.md#b2-rank-one-playback-follow-up-2026-11-23)).
- Fusion hit 8/70, below captions (15/70) and fixed-width frames (36/70) ([fusion run](../EXPERIMENTS.md#equal-weight-visual-fusion-on-charades-dev-2026-11-23)).
- These are development numbers. They support no comparison with published full-test results.

### 4.2 Speech retrieval on public NMSQA

| System | Dev, 191 questions | Human-speech test, 171 questions |
|---|---:|---:|
| Random windows (B0) | 1.76% | 0.68% |
| Transcript search windows (B1) | 0/191 | 2/171 |
| B1 top three passages + extractive QA (DistilBERT) | 141/191 (73.8%) | 104/171 (60.8%) |

The B1 failure is window length: its windows were far longer than the short answer spans, and length alone ruled out a hit for 162 of 171 test questions. Adding a fixed extractor fixed that for short answers ([dev](../EXPERIMENTS.md#fixed-extractive-qa-on-b1-passages-2026-11-23), [test](../EXPERIMENTS.md#human-speech-evaluation-results-2026-11-23)). The extractor is not part of the team-video baseline or candidate.

### 4.3 Interview pilots (exploratory)

On the Jane Goodall and Noam Chomsky interviews (four questions each), plain B1 hit 0/4 on both. Refined playback rules reached 3/4 and then 4/4. The rules were designed on these questions, so the numbers describe development, not accuracy ([extractor regression](../EXPERIMENTS.md#frozen-extractor-regression-on-sp-01-and-sp-07-2026-11-23)).

### 4.4 Frozen transfer to four new dev videos

With Charades-fitted settings, on 16 answerable questions frame search hit 5/16 and caption search 1/16; both returned results for all 8 unanswerable ones. On the five spoken or mixed questions, transcript search hit 2/5, frames 1/5 and captions 0/5 ([transfer](../EXPERIMENTS.md#frozen-team-dev-visual-transfer-evaluation-2026-11-26), [diagnostics](../EXPERIMENTS.md#frozen-team-dev-transcript-and-caption-diagnostics-2026-11-26)).

### 4.5 Baseline against candidate (32 team dev questions)

Source: [paired report](../index/team-final-dev/paired-report.json), recorded in [final paired results](../EXPERIMENTS.md#final-paired-retrieval-results-and-stopping-decision-2026-11-26).

| Subset | Baseline hits | Candidate hits | Baseline mean IoU | Candidate mean IoU |
|---|---:|---:|---:|---:|
| All answerable | 6/24 | 9/24 | 0.251 | 0.320 |
| Two interviews | 0/8 | 2/8 | 0.202 | 0.280 |
| Four newer videos | 6/16 | 7/16 | 0.275 | 0.340 |

- Paired gain: 12.5 points, interval 4.2 to 20.8, with six videos. The candidate gained three questions and kept all six baseline hits. IoU fell on three other questions.
- With a label-informed choice among the top five results, the ceiling was 6/24 for the baseline and 14/24 for the candidate.
- Without a threshold both systems answered all 8 unanswerable questions.

**By labeled question type** ([counts](../results/report/by-query-type.json)):

| Type | Rows | Baseline hits | Candidate hits | Routed to (candidate) |
|---|---:|---:|---:|---|
| Spoken | 11 | 1 | 4 | speech 11 |
| Visual | 4 | 2 | 2 | frames 4 |
| Temporal | 7 | 2 | 2 | frames 6, speech 1 |
| Mixed | 2 | 1 | 1 | frames 2 |
| Unanswerable | 8 | – | – | speech 3, frames 5 |

The router has no temporal route, and the mixed route was chosen for none of the 32 questions.

**Completeness review.** Both systems' playback clips were judged as 32 blinded pairs. A complete answer was found for 14/24 answerable questions with the baseline and 11/24 with the candidate (one gain, four losses) ([review](../EXPERIMENTS.md#completed-blinded-playback-review-2026-11-27)). All 64 judgments carry one reviewer name, the team lead; reviewer independence was not established. Under the frozen rule the baseline was retained.

**The demo nevertheless defaults to the candidate**, because the baseline's windows can run to 80-200 s and cannot be shown as short result cards ([demo plan, section 5](../plans/demo-app.md)). The two choices serve different purposes and the report should keep them apart.

### 4.6 Abstention

One threshold, 0.9908270025851997, was fitted for both systems on the seven public questions under a cap on false answers ([calibration](../EXPERIMENTS.md#frozen-public-thresholds-fitted-and-verified-2026-11-27)).

| Applied to | Unanswerable rejected | Answerable abstained | Correct answers kept |
|---|---:|---:|---:|
| The 7 public questions | 3/3 | 4/4 | 0 (neither system had a raw hit there) |
| 32 team dev questions, baseline | 8/8 | 18/24 | 2 |
| 32 team dev questions, candidate | 8/8 | 18/24 | 2 |

Speech confidences in the saved baseline predictions all lie between 0.567 and 0.679, far below the threshold, so every spoken answer is rejected: 11 of 11 spoken-type questions were abstained. Frame confidences span 0.0009 to 1.0. One threshold cannot serve both routes ([code review](../EXPERIMENTS.md#root-cause-code-review-of-retrieval-quality-2026-11-27)). Seven questions are too few to fit a separate threshold per route.

**Choice for the held-out run** ([proposal](../plans/abstention-proposal.md), made by an AI run): report never-abstain as the primary result and the frozen threshold as the secondary one. Separate speech and frame thresholds from the same public questions would rest on one speech question and two frame questions, and the frozen protocol says to report raw results when calibration data are inadequate. On dev such thresholds would have kept 6 candidate hits with 1 false answer, and 3 baseline hits with 3 false answers, against 9 and 6 raw hits. It was expected in advance that the primary result would answer all 12 unanswerable held-out questions, and it did (4.10), so the plan's limit of about one false answer in five is not met.

### 4.7 Further attempts on dev (28 and 29 November)

Each rule and its success criterion were written before scoring. One attempt each. Two search variants came first.

| System | Rank-one hits | Mean IoU | Top-five hits |
|---|---:|---:|---:|
| Candidate | 9/24 | 0.320 | 14 |
| `candidate-complete`: prefer a returned speech window that contains rank one | 8/24 | 0.295 | 14 |
| `candidate-both`: search speech and frames when the question gives no cue | 7/24 | 0.236 | 13 |

Neither gained a question over the candidate. `candidate-complete` lost one and `candidate-both` lost two ([O2](../results/o2-candidate-complete/report.json), [O3](../results/o3-candidate-both/report.json)). At the public threshold each kept 2 correct answers and gave no false answer.

**Completeness of the changed rows (AI review, not independent, audio not heard).** Each variant changed the first result on 8 questions. Candidate and variant clips were judged under [rules written before the arm keys were opened](../results/o10-completeness/rules.md) ([counts](../results/o10-completeness/summary.json)).

| Variant, 8 changed rows | Candidate complete | Variant complete | Complete for candidate only | Complete for variant only |
|---|---:|---:|---:|---:|
| `candidate-complete` | 3 | 3 | 0 | 0 |
| `candidate-both` | 3 | 0 | 3 | 0 |

One session reviewed both packets after seeing the aggregate scores, and clip length can reveal the arm. Reading three clips cut in mid-list as complete would raise one candidate count to 4 and change no decision.

**Choice.** The demo default stays `candidate`: both variants miss their rank-one criterion, and `candidate-both` also loses on completeness. A third variant, `candidate-compact`, removes nested copies and never changes the first result; no success criterion was written for it, so it is not adopted ([decision](../EXPERIMENTS.md#o11-variant-choice-2026-11-29)). The held-out system is a separate choice and stays the baseline.

**Reranker (29 November).** A third attempt re-sorted the candidate's five spoken results with a downloaded relevance model (`cross-encoder/ms-marco-MiniLM-L6-v2`); frame results were left alone. The rule was written before scoring and run once ([entry](../EXPERIMENTS.md#reranker-attempt-1-result-candidate-rerank-fails-criterion-a-default-stays-candidate-2026-11-29), [report](../results/rerank-attempt1/report.json)).

| System | Rank-one hits | Mean IoU | Top-five hits |
|---|---:|---:|---:|
| Candidate | 9/24 | 0.320 | 14 |
| `candidate-rerank` | 12/24 | 0.406 | 14 |

It gained four questions and lost one. Its rule required more hits with no candidate hit lost, so it failed, and the demo default stays `candidate`; completeness was not reviewed. The design was chosen after looking at the dev misses, the reranked first windows are longer (mean 12.4 s against 8.1 s on spoken questions), and a difference of this size is within noise on 24 questions. The held-out system stays the baseline.

### 4.8 Caption settings (28 November)

Five caption settings were compared on three dev videos (538 windows) under a rule written before any run ([entry](../EXPERIMENTS.md#o6-result-no-caption-arm-passes-the-rule-current-setting-kept-2026-11-28), [counts](../results/o6-caption-compare/summary.json)). The detail columns are an AI check of 24 windows from four frames each, not independent.

| Setting | Cut off at the token cap | Seconds per window, T4 | Correct on-screen detail, of 24 | Invented text, of 24 |
|---|---:|---:|---:|---:|
| A: current (336 px, 48 tokens) | 297/538 | 0.94 | 19 | 13 |
| B: 128 tokens | 0/538 | 1.09 | 19 | 14 |
| C: 672 px, 128 tokens | 0/270 | 3.34 | 24 | 12 |
| D: B with a text-copying prompt | 93/538 | 1.52 | 14 | 10 |
| E: C with a text-copying prompt | 165/270 | 4.84 | 22 | 14 |

C and E ran every other window. No setting passed every condition, so the current one was kept and nothing was re-captioned. B removed the truncation but showed no more correct on-screen text; C showed the most but was over the 2.0 s per window limit.

### 4.9 AI check of the demo answers (29 November)

The first result of the default variant was judged for 30 example questions, from frames and automatic transcripts, under [rules written first](../results/o9-answer-check/convention.md). **AI check, not independent, audio not heard.** It is not an evaluation: the questions are demo examples, many written by AI ([results](../results/o9-answer-check/ai-check.md)).

| Questions | Correct | Partly | Wrong | Correctly weak | Confidently wrong |
|---|---:|---:|---:|---:|---:|
| All 30 | 7 | 8 | 8 | 6 | 1 |
| 20 on four videos not used in design | 3 | 4 | 8 | 4 | 1 |
| 10 on two videos used in design (not evidence) | 4 | 4 | 0 | 2 | 0 |

All 6 strong badges were on the two design videos, so nothing here shows how reliable a strong badge is on a new video.

### 4.10 Held-out evaluation

Run once on 2026-11-29 by the custodian, after the freeze: frozen **baseline**, six videos, 36 questions, rank-one IoU at least 0.5. The system, operating points, model revisions and file hashes are in the [freeze record](../plans/freeze-record.md); the counts are saved in [aggregate.json](../results/heldout/aggregate.json) ([run record](../EXPERIMENTS.md#held-out-evaluation-run-once-no-first-result-hit-on-24-answerable-questions-2026-11-29-about-2349-pkt)).

| Measure | Primary: never abstain | Secondary: threshold 0.9908 |
|---|---:|---:|
| Rank-one hits on 24 answerable questions | 0/24 | 0/24 |
| Correct answers kept | 0/24 | 0/24 |
| False answers on 12 unanswerable questions | 12/12 | 0/12 |
| False abstentions on 24 answerable questions | 0/24 | 24/24 |
| Completeness | not reviewed | not reviewed |

- The system did not find a labeled moment with its first result on any answerable held-out question.
- Under never-abstain the 12 false answers and 0 false abstentions follow from the rule, since every question received a result. The threshold's 0 false answers come from accepting none of the 36 questions.
- The exact 95% interval on 0/24 is 0 to 14%. It ignores that the questions cluster in six videos.
- On dev the same system hit 6/24, all of them on the four newer videos (6/16) and none on the two interviews (0/8). The two sets use different videos and questions, and the reason for the difference has not been examined.
- Only the baseline was scored. Nothing here measures the candidate, the demo default or the reranker on new videos.
- The labels were checked by a person who did not work on the project, with the team lead sitting with them, watching the originals with sound (custodian's statements; no AI session saw the check).

## 5. Cost and speed

| Measurement | Value | Source |
|---|---|---|
| Charades frame indexing, 908 frames, T4 | 139 s embedding; peak 4,591 MiB | [full indexes](../EXPERIMENTS.md#charades-full-visual-indexes-2026-11-23) |
| Charades captions, 581 windows, T4 | 0.810 s per window; peak 10,178 MiB; 85 captions hit the token cap | same |
| Team dev captions hitting the 48-token cap | 296/840 | [pre-freeze](../EXPERIMENTS.md#team-dev-visual-transfer-pre-freeze-2026-11-24) |
| Demo server ready on the laptop | about 32 s with 3.5 GB free | [rehearsal](../results/demo-rehearsal/rehearsal-2026-11-27.md) |
| Candidate query, 30 rehearsal questions, first run | median 382 ms, maximum 1,172 ms | same |
| The same questions on 29 November, 2.35 GB free | median 479 ms, maximum 5,552 ms; server ready after at least 54 s | [rehearsal](../results/demo-rehearsal/rehearsal-2026-11-29.md), [O8](../EXPERIMENTS.md#o8-page-error-fixed-50-question-rehearsal-on-all-variants-2026-11-29) |
| First queries in an earlier session with little free memory | up to about 10 s | [milestones](../EXPERIMENTS.md#demo-app-implementation-milestones-2026-11-27) |
| Upload, 90 s clip, indexed on Modal | 101.4 s | [O4](../EXPERIMENTS.md#o4-live-upload-path-modal-and-local-fallback-2026-11-28) |
| Upload, 20 s clip, indexed on the laptop | 170.3 s | same |
| Modal use since 28 November, upper bound | 134.7 GPU-minutes, 103.7 of them for the caption comparison | [ledger](../plans/overnight/queue.md) |

## 6. Why it fails

These are development findings; the held-out misses (4.10) have not been examined. From the saved predictions and the [code review](../EXPERIMENTS.md#root-cause-code-review-of-retrieval-quality-2026-11-27) and [ranking audit](../plans/final-retrieval-ranking-audit.md):

1. **Window length.** Classical windows grow relative to the peak score, giving 1 s windows for frames and windows over a minute for speech.
2. **Ranking.** In five saved candidate misses a correct window was ranked second to fifth. Three spoken ones preferred the setup or the question's wording over the answer.
3. **Completeness.** Short sentence windows often stop before the reason or detail that completes the answer.
4. **Confidence.** Speech and frame scores are not comparable, so one threshold fails.
5. **Routing.** Questions with no visual cue go to speech when audio exists.
6. **Captions.** Many are cut off at 48 tokens and omit on-screen text. A higher cap alone removed the truncation but added no correct on-screen text in the AI check (4.8).

## 7. Limits

- 32 development questions on six videos, two of them seen during design. Differences of one to three hits are within what chance and small choices can produce.
- 24 of the 32 labels started as an AI draft.
- One completeness reviewer, not shown to be independent.
- The threshold rests on seven questions.
- The demo's confidence bands were set from dev predictions without correctness labels. They are a display heuristic, not probabilities.
- Parity between the demo and the frozen search code (150 comparisons, no mismatch) checks that the demo reproduces the code, not that answers are right.
- All videos and questions are in English.
- Upload refuses held-out videos by file name only.
- The reviews in 4.7 to 4.9 were done by AI sessions of this project. They are not human judgments, and the audio was not heard.

## 8. Differences from the proposal

| Proposal | What happened |
|---|---|
| Local GPU with 24 GB | The card the team planned around, an RTX 4000 Ada, has **20 GB, not 24 GB**. Indexing then ran on Modal T4 GPUs and the laptop CPU; the demo searches on the laptop CPU |
| Streamlit and Plotly interface | React interface served by FastAPI |
| `ffmpeg-python`, FAISS | FFmpeg called directly; direct vector comparison; BM25 through `bm25s` |
| "Abstention accuracy" | Counts of false answers and false abstentions |
| Two team members rate 50 captions | AI check of 24 windows from the caption comparison |
| Calibrated confidence per query | A single threshold from public data, which fails for speech |
| Routing with spoken, visual, temporal and mixed classes | Speech, frame and mixed routes; no temporal route; routing accuracy reported only as the table in 4.5 |
| Team set of 10-30 videos | 12 selected: 6 dev, 6 held-out |
| Public slice of 100-200 queries | 70 Charades-STA dev queries evaluated; the reserved test slice was not run |
| Optional reranker and agent | Dropped from the revised course scope. One reranker attempt was later run on dev and not adopted (4.7); no agent was built |
| Evaluation dashboard | Not built; reports are files |
| Recorded backup demonstration | Not recorded |
| Setup that reproduces from a clean environment | Partial: [requirements-cpu.txt](../requirements-cpu.txt) covers core packages only; other versions are listed in `EXPERIMENTS.md`, and model files and indexes are local |
| Schedule and ownership | Evaluation code came first; the team lead holds the held-out labels |

The planned list of differences is in [the project plan, section 12](../video_investigator_plan.md).

## 9. Protocol deviations

| Deviation | Effect |
|---|---|
| The 24 newer dev labels began as a file naming Claude as author with no verifier. The maintainer then supplied author and verifier names and confirmed review and freeze ([label intake](../EXPERIMENTS.md#draft-dev-label-intake-2026-11-26)). The plan asked for human questions written before predictions | These labels are AI-assisted. All carry the late flag |
| The eight interview labels were used while designing playback rules | Interview results are exploratory |
| One completeness reviewer, the team lead | Independence not established |
| Calibration review by the team lead; one positive confirmed from a screenshot and sampled frames | Weak basis for the threshold |
| Unattended AI runs from 28 November, with Modal runs approved in advance and reviews delegated to AI by the maintainer | AI checks are labeled as such and are not human judgments |
| The 20 example questions for the four added videos were written by AI | Demo convenience only |
| Upload screens checked by AI; audio not heard | Not a user test |
| One line changed in a frozen-path file to allow uploaded clips | Listed for review; tests show it cannot reach reserved or held-out data |
| Upload speech indexing on Modal uses CPU int8 instead of the planned T4 fp16 | Matches the dev indexes |
| Caption settings judged by AI on 24 windows; judging wording settled during the judging, before the key was opened | Not the planned human rating |
| Demo answers checked by AI; one example question replaced and one demo step chosen because the check found it correct | The demo script shows selected cases and says so |
| Completeness of the variants reviewed by the working session instead of a fresh reviewer per packet | Blinding is weak |
| Abstention operating point, demo default and freeze record decided by AI runs | The held-out run used them |
| The 27 November plan said the held-out run would not use the baseline with its 0.9908 threshold; the 29 November freeze kept the baseline, with never-abstain primary and that threshold secondary | The final result is for the system that plan had set aside |
| Held-out inputs prepared with [a new script](../experiments/heldout/prepare_recorded_paths.py) instead of the documented command, because the frame indexes recorded two forms of the media path | Same frozen build function and checks; no frozen file or index changed |
| Page checked in a headless browser started from the shell, although the queue said to record browser-only checks as not checked | One automated check, no person viewing |
| A reranker was tried on dev after the release comparison, although the protocol says to stop tuning there; its design was chosen after looking at the dev misses | Exploratory; not adopted, held-out system unchanged |
| The team lead, who worked on the system, sat with the held-out label verifier | Verification not fully independent of system work |
| No separate statement is recorded that no search had been run with the held-out questions before scoring | Rests on the confirmation the runner asks for before it scores |

## 10. Reproducing

- Tests: `python -B -m pytest -q -p no:cacheprovider` with the project environment (488 passed on 2026-11-29).
- Demo: `.\run_demo.ps1`, then open the address it prints once it says READY. See [the demo script](demo-script.md).
- Frozen configuration: the check command in [the freeze record](../plans/freeze-record.md) compares the files on the project laptop with the recorded hashes.
- Per-experiment commands and artifact paths: [EXPERIMENTS.md](../EXPERIMENTS.md).
