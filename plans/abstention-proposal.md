# Abstention proposal and freeze checklist

Written by an AI run on 2026-11-28 (unattended queue item O7). The choice below was made by that run under the delegation recorded in the [queue](overnight/queue.md#delegation). To reverse it, edit this file and the [freeze record](freeze-record.md) before any held-out run.

## Choice

**Report never-abstain as the primary held-out result, and the frozen single threshold 0.9908270025851997 as the secondary result.** No threshold is changed, added or fitted.

## The limit that decides it

The only calibration data are seven public questions from YTCommentQA, four answerable and three unanswerable. By the confidence they produce, the three unanswerable ones split into one speech question and two frame questions. The plan's rule answers at most 20% of unanswerable calibration questions. With fewer than five of them, that allows none, so each threshold sits just above one single question's score.

The [frozen protocol](../index/team-final-dev/protocol.json) already says what to do here: when the data are inadequate, report raw results and call rejection unvalidated. The [plan](../video_investigator_plan.md) adds that seven questions are too few for three separate thresholds.

## Options

| Option | Rule | Constants |
|---|---|---|
| 0. Current | One threshold for every answer | 0.9908270025851997 (frozen) |
| 1. One per source | Speech and frame answers each get a threshold from the same seven questions | Baseline speech 0.5563930428234631, candidate speech 0.5840645842642851, frame 0.9908270025851997 |
| 2. Never abstain, with option 0 secondary | Primary: every returned answer counts as answered | None new |

Choice rule, written in [EXPERIMENTS.md](../EXPERIMENTS.md) before any new threshold was applied to dev: adopt option 1 only if every source has at least five verified public unanswerable questions. Speech has one and frames have two, so option 2 is chosen. The rule was written after the run had seen the public calibration confidences and already knew the dev confidence ranges, so it was not blind.

## What each option does on dev

Description only; these counts did not decide the choice. 24 answerable and 8 unanswerable questions, rank-one result, IoU at least 0.5. Source: [dev-options.json](../results/o7-abstention/dev-options.json).

| System | Option | Raw hits | Accepted hits | False answers (of 8) | False abstentions (of 24) |
|---|---|---:|---:|---:|---:|
| baseline | 0 single | 6 | 2 | 0 | 18 |
| baseline | 1 per source | 6 | 3 | 3 | 6 |
| baseline | 2 never abstain | 6 | 6 | 8 | 0 |
| candidate | 0 single | 9 | 2 | 0 | 18 |
| candidate | 1 per source | 9 | 6 | 1 | 6 |
| candidate | 2 never abstain | 9 | 9 | 8 | 0 |

Option 1 looks attractive for the candidate on these rows. It rests on one public speech question per system, and the two systems' thresholds (0.556 and 0.584) move the false answers from 3 to 1 on the same eight questions. Dev also did not fit the thresholds, but it was used to develop both systems. This is not evidence that option 1 would hold on new videos.

## What the choice costs

- Primary result: every unanswerable held-out question that returns anything is a false answer. Expect 12 of 12. The plan's promise of at most about one in five is **not met**, and the report says so.
- Secondary result: speech confidences on dev lie between 0.567 and 0.679, so the single threshold rejects every speech answer. Expect many false abstentions.
- Each false answer among 12 unanswerable questions changes the rate by 8.3 points.
- The demo is unaffected: it never hides results and shows rough bands.

## How the held-out numbers are read

The existing [custodian script](../scripts/team_final_holdout.py) saves raw hits, the counts at the frozen threshold, and every prediction. The primary counts come from the same saved report, with no second search:

```powershell
.\index\pilot-venv\Scripts\python.exe -B -m scripts.abstention_options --heldout-report '<private heldout-report.json>'
```

It prints counts only. Question numbers q05 and q06 are the unanswerable ones, which the custodian script enforces before scoring.

## Freeze checklist

The held-out run needs people (private labels, independent verification) and is not scheduled; the queue keeps it blocked. [`freeze_record.py`](../scripts/freeze_record.py) writes and checks the machine part.

| # | Item | Who or what | State |
|---|---|---|---|
| 1 | System to run, and the operating points above | Queue items O11 and O12 | In the freeze record |
| 2 | Retrieval protocol, configuration and manifest hashes | `freeze_record.py` | In the freeze record |
| 3 | Calibration file hashes and the threshold | `freeze_record.py` | In the freeze record |
| 4 | Model revisions | Read from the protocol and configurations | In the freeze record |
| 5 | Code hashes: `vi/`, `scripts/`, `app/` | `freeze_record.py` | In the freeze record |
| 6 | Dev demo index hashes | `freeze_record.py` | In the freeze record |
| 7 | Git commit that contains this code | A commit by the maintainer | Pending |
| 8 | Held-out labels verified against the original videos with sound, by someone without tuning access | Custodian | Pending |
| 9 | Held-out label hash | Custodian | Pending |
| 10 | Held-out inputs built after the freeze, and their hash | Custodian, [handoff](final-retrieval-heldout-handoff.md#custodian-commands-after-release-selection) | Pending |
| 11 | `freeze_record.py --check` passes immediately before the run | Whoever runs it | Pending |
| 12 | One run. A repeat only to fix a crash that changes no scoring code, logged and reported | Custodian | Not run |

A change to any hashed file after the freeze needs a new record with a new name. The old one is kept.
