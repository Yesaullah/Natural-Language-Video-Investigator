# Morning report

Updated 2026-11-29, after O12. Written by AI runs: the unattended queue, finished in an interactive session.

## Where it stands

O1 to O12 are done. O13, the held-out evaluation, is blocked. Nothing has been committed or pushed.

| Item | Outcome in plain numbers |
|---|---|
| O1 ten demo videos | 60 smoke searches, 0 problems; 150 parity comparisons, 0 mismatches. Answers on the four added videos are not evaluated |
| O2 `candidate-complete` | Dev rank-one hits 8/24 against 9/24 for the candidate (one loss, no gain) |
| O3 `candidate-both` | 7/24 against 9/24 (two losses, no gain) |
| O4 upload | Off by default. A 90 s clip took 101 s on Modal; a 20 s clip took 170 s on the laptop. Upload results are not scored |
| O5 report and demo script | Drafts in `report/`, brought up to date on 29 November |
| O6 caption settings | Five settings, no one passes the rule, current setting kept |
| O7 abstention | Primary held-out result: never abstain. Secondary: threshold 0.9908270025851997 |
| O8 polish and rehearsal | Page error fixed; 300 searches, 0 errors |
| O9 demo answers, AI check | 30 questions: 7 correct, 8 partly, 8 wrong, 6 correctly weak, 1 confidently wrong |
| O10 completeness, AI review | Candidate against `candidate-complete`: 3 and 3 complete. Candidate against `candidate-both`: 3 and 0 |
| O11 variant choice | Demo default stays `candidate` |
| O12 freeze record | [Readable copy](../freeze-record.md); the check reported no differences |

Details are in [the experiment log](../../EXPERIMENTS.md) and [the overnight log](log.md).

Last checks of the queue, 29 November: 472 Python tests passed, 8 interface tests passed, type check clean, freeze check 0 differences, nothing listening on port 8000.

## Added after the queue

**Reranker attempt 1, 2026-11-29.** After your approval the pinned model (about 92 MB) was downloaded and the 32 dev questions were scored once, offline. Rank-one hits: baseline 6/24, candidate 9/24, with the reranker 12/24; top-five hits stay 14. It gained four questions over the candidate and lost one (`sp-01-jane-goodall` q02). The rule written before scoring requires no candidate hit lost, so it **fails**: the demo default stays `candidate`, nothing in `vi/`, `scripts/` or `app/` changed, and the held-out system stays the frozen baseline. The gain is exploratory and within the noise the rule stated. Details are in [the experiment log](../../EXPERIMENTS.md#reranker-attempt-1-result-candidate-rerank-fails-criterion-a-default-stays-candidate-2026-11-29). The code is in `experiments/rerank/`, the results in `results/rerank-attempt1/`; the model stays in the ignored `index/` folder. After it: 488 Python tests passed, freeze check 0 differences.

## Blocked

- **O13, held-out evaluation.** No held-out labels file is recorded in this workspace, runs may not search for one, and the run can only happen once. The report gives development results only.
- **Freeze record, still pending:** held-out label hash, held-out input hash, a commit with the frozen code, independent verification of the labels.

## Please review

1. `vi/search/visual_provenance.py` is on the frozen path. One line adds the source `("demo","upload")`, the change approved in the queue, with tests that it cannot reach the reserved or held-out path.
2. [The report draft](../../report/draft.md), which no team member has reviewed. It names both team members.
3. [The demo script](../../report/demo-script.md). Play each step once, with sound. No AI check heard the audio.
4. The three choices below that affect results: abstention operating point, demo default, caption setting.

## Decisions made, and how to reverse them

| Decision | Reason | To reverse |
|---|---|---|
| Never abstain as the primary held-out result | The public data give one speech and two frame unanswerable questions, too few for separate thresholds. The plan's limit of about one false answer in five is not met | Edit [the proposal](../abstention-proposal.md) and write a new freeze record before any held-out run |
| Demo default stays `candidate` | `candidate-complete` and `candidate-both` miss their written criteria; `candidate-compact` has none | Choose any variant in the page, or move `default=True` in `app/variants.py` and write a new freeze record |
| Keep the current caption setting | No setting passed every condition | A new setting needs new indexes and a new evaluation |
| One demo question replaced; demo step 3 changed | The old question had a false premise; the old step returned the wrong moment | Both originals are recorded in `results/o9-answer-check/` and the demo script |
| One attempt each for O2 and O3 | No second rule after seeing scores | Record a new, separately named attempt |
| Upload refuses held-out videos by file name only | Opening held-out files to compare them is not allowed. A renamed copy would be accepted | Add a hash list supplied by the custodian |
| Upload speech indexing on Modal uses CPU int8 | Matches the development indexes | Change `scripts/modal_demo_index.py` |
| A Modal failure does not fall back to laptop indexing | Laptop indexing takes minutes and should be chosen | Change `app/uploads.py` |
| `sp-03-alyssa-wright.ogv` uses a derived H.264 copy | It fails the pinned strict decoder; hashes are in the O1 log entry | Remove the video from the catalog |
| Caption embeddings for new videos computed on the laptop | Only video bytes and settings went to Modal | None needed |
| Catalog note for new videos says answers were not evaluated | Nothing has scored them | Edit `app/build_catalog.py` |
| Pytest ignores `index/overnight/` | It holds snapshot copies | Delete the local file `index/overnight/conftest.py` |

## Protocol deviations (AI work in place of human work)

- The 20 example questions for the four added videos were written by AI.
- Upload screens were checked by AI in the browser; audio not heard.
- Captions: AI check of 24 windows instead of two team members rating 50. The judging wording was settled during the judging, before the key was opened.
- Demo answers: AI check by a session that had seen the windows, badges and dev scores.
- Completeness: the working session reviewed both packets instead of a fresh reviewer for each. It had seen the aggregate scores, so the blinding is weak.
- Page check: the queue says to record browser-only checks as not checked. One check used a headless browser started from the shell. No person has looked at the page.
- One unattended run waited from 17:32 to 23:47 on 28 November on an approval prompt. It was stopped and the scheduled task `vi-overnight-build` is disabled.

## Known issues, not fixed

- While a finished upload is being registered, other searches wait.
- When an upload becomes ready, the page selects it, which cancels a running search.
- The parity check shows that the frozen search is unchanged. The added variants rest on unit tests and rule checks.
- With little free memory, the first search of a question took up to 5.6 s.
- There is no recorded backup demonstration.

## Modal

134.7 of 180 GPU-minutes (upper bounds), 103.7 of them for the caption comparison. No app was left running when that work ended. No further runs are planned.

## Files

- Changed and new, tracked by the commands below: the demo app (`app/`), scripts and tests, the interface (`ui/src/`, `ui/LOCAL_CHANGES.md`, `ui-contract/`), `run_demo.ps1`, the one line in `vi/search/`, and the records (`EXPERIMENTS.md`, `plans/`, `report/`, `results/`).
- Local only, ignored by Git: `index/demo-extra/`, `index/overnight/` (including the freeze record JSON), `app/media/`, `app/uploads/`, `ui/dist`.
- Left out on purpose: `.claude/` and `codes/`.

`ui/dist` is not tracked. After a fresh checkout, rebuild it:

```powershell
Set-Location ui; $env:VITE_USE_MOCK = 'false'; npx --no-install vite build; node scripts/make-static.mjs dist; Set-Location ..
```

## Git commands to commit

**The GitHub repository is public.** None of these commands push. The result files quote automatic transcripts of development videos. Run them in order from the project folder. Committing does not change the files, so the freeze check still applies. Git warns that it will turn the line endings of some files, including code, into Windows ones the next time it rewrites them. After a branch change, checkout or fresh clone the freeze check may then report differences, so check the record before any of those.

Code:

```powershell
git add app scripts experiments tests ui/src ui/LOCAL_CHANGES.md ui-contract vi/search/visual_provenance.py run_demo.ps1
```

```powershell
git commit -m "Search ten dev videos, add video upload, retrieval variants and freeze tooling" -m "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

Records:

```powershell
git add EXPERIMENTS.md plans report results
```

```powershell
git commit -m "Record dev results, AI reviews, freeze record and report draft" -m "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

Check that only `.claude/` and `codes/` remain:

```powershell
git status --short
```
