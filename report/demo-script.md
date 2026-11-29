# Demo script (draft)

Written by an AI run on 2026-11-28, revised 2026-11-29. About 8 minutes. The windows and bands below come from the [29 November rehearsal](../results/demo-rehearsal/rehearsal-2026-11-29.md) of the default `candidate` variant. The "Checked" column is from an [AI check](../results/o9-answer-check/ai-check.md) of frames and automatic transcripts: **not independent, audio not heard**. Play each step once yourself before presenting.

## Before the audience arrives

1. Close other heavy programs. At least 6 GB of free memory is recommended.
2. Start the server from the project folder and wait for `READY`.

```powershell
.\run_demo.ps1
```

3. Open http://127.0.0.1:8000 in Chrome or Edge.
4. Run the first question below once, so its first-use delay is behind you. In the rehearsal the first search of a question took up to 5.6 s with little free memory.
5. Upload stays off. Turn it on only if you mean to show it (last section).

## Say first

"This is a development version. It searches videos we used while building it, so it does not show how well the system works on new videos. It always returns its best moments. The badge says how weak a match is; the badge is a rough guide and not a probability. Many answers are partial or wrong: in our own AI check of 30 example questions, 7 of the 23 that had an answer were fully right, 8 partly right and 8 wrong."

## Flow

| Step | Video | Type this | What the rehearsal returned (first result) | Checked (AI) | Point to make |
|---|---|---|---|---|---|
| 1 | Noam Chomsky interview | What was the agreement between Gorbachev and the US about NATO? | 53.9-62.9 s, speech, Strong | Partly correct | Play it, then press **Continue playing**: the window ends just before the agreement is described. Show the transcript evidence and say that a Strong badge did not give a complete answer |
| 2 | Jane Goodall interview | What happened when she began studying chimpanzees in 1960? | 20.8-31.2 s, speech, Strong | Correct | The second card says it is mostly the same moment as the first: a known weakness. The `candidate-compact` variant removes nested copies |
| 3 | Lacemaking | When does she hold up a piece of cream-coloured lace? | 330.0-338.0 s, frames, Possible | Correct | A question about the picture goes to the frames. Show the matched frame and its automatic caption, which is only approximate. This question was picked because it works (see below) |
| 4 | Lacemaking | When does the narrator explain the price of the lace? | 339.0-347.0 s, frames, Weak | Correctly weak | The video has no speech: the notice says only the picture was searched, and the match is weak |
| 5 | Origami | When does he stir a cup of tea? | 269.0-277.0 s, frames, Weak | Correctly weak | There is no tea in the frames. The demo still returns moments: it does not abstain |
| 6 | Jane Goodall, step 2 again | Switch the variant to `baseline` | First result 20-43 s instead of 20.8-31.2 s; a lower-ranked result is over 40 s | Correct | The baseline was kept by the release rule on completeness; the demo uses the candidate because its results are short enough to play |

Open the Diagnostics panel once to show the route and raw scores.

Step 3 was changed on 29 November. The old step ("When does the node tree appear on screen?" on the motion capture video) returned the wrong moment. The replacement was chosen because the check found it correct, so say how picture questions fared as a whole: of the 11 routed to frames, 2 were correct, 2 partly, 4 wrong, 2 correctly weak and 1 confidently wrong.

## Numbers to quote, if asked

Use only these, with their limits ([report draft](draft.md)).

- Dev, 24 answerable questions: baseline 6 first-result hits, candidate 9.
- Complete answers in the one-reviewer check: baseline 14 of 24, candidate 11.
- The calibrated threshold rejects every spoken answer, so the demo shows bands instead.
- Held-out evaluation, six new videos, run once on the baseline only: 0 of 24 first-result hits. With no abstention it answered all 12 unanswerable questions; at the frozen threshold it accepted nothing. The demo's default (candidate) was not scored there.
- AI check of the example questions (not independent): on the four videos not used in design, 3 correct, 4 partly, 8 wrong, 4 correctly weak, 1 confidently wrong. All 6 Strong badges were on the two videos used in design, so it says nothing about how reliable a Strong badge is on a new video.

## Optional: upload

Only with a short clip you are allowed to show, never one of the held-out videos (the app refuses them by file name only). On Modal, a 90 s clip took 101 s in the one recorded run; the laptop fallback takes 10 minutes or more for a full clip.

```powershell
.\run_demo.ps1 -AllowModal
```

Search results on uploaded clips have not been checked.

## If something goes wrong

| Problem | Action |
|---|---|
| The server prints ERROR or runs out of memory | Close programs and start it again |
| A video does not play | Use the card's frame and times; try the next question |
| The first search is slow | Wait; repeat searches are fast |
| The laptop cannot run it | There is no recorded backup yet. Show the saved rehearsal table and the report |

## Videos

Ten development videos are listed. The four added on 28 November (BMX, outreach dashboard, Alyssa Wright, David Suzuki) are marked as not evaluated. An AI check from frames found that the two on-screen questions on the Alyssa Wright video are probably answered wrongly, so avoid them.
