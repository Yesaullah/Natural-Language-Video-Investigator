# O9 judging rules (written before any O9 frame or transcript was opened)

Written 2026-11-29 00:23 local time by an AI session. This is an **AI check, not independent**.

## What is judged
The rank-one window that the frozen `candidate` variant returned for each of the 30
rehearsal questions (`results/demo-rehearsal/rehearsal-2026-11-29.json`, first pass),
plus the `baseline` window used in step 6 of `report/demo-script.md`.

## Evidence allowed
- Frames cut from the demo playback copies `app/media/<id>.mp4` of the six rehearsal videos.
- The automatic (ASR) transcript in each video's B1 index.
- Not used: audio (not heard), dev or held-out labels, any `queries_*` file.

## Verdicts
- **correct**: the window contains the asked event or the asked answer.
- **partly correct**: the window overlaps it but misses the key part, or is mostly about something else.
- **wrong**: the event or answer is elsewhere in the video.
- **cannot tell**: sampled frames and ASR text are not enough to decide.

For a question whose subject is absent from the whole video (checked against the full
transcript for speech, or frames sampled across the whole video for picture):
- **correctly weak**: the returned band is `weak`.
- **false confident**: the returned band is `possible` or `strong`.
If the subject turns out to be present, the question is judged as an ordinary question and,
if it was meant as a negative, it is replaced.

## Rules for the picture
- "When does X first happen" is correct only if the window holds the first occurrence.
- Frames are sampled, so an action shorter than the sampling step can be missed.
  When that decides the verdict, mark it cannot tell.

## Replacements
A question is replaced only when the footage does not support it (its subject is absent and
it was not meant as a negative, or its premise is false). A wrong answer to a supported
question stays on record as wrong. Originals and reasons are kept. A replacement is
"not yet checked" until it has been searched and its window judged by these rules.

## What the reviewer had already seen
- The question list, routes, windows and bands in the rehearsal table.
- From earlier in this session: a few frames of `sp-01-jane-goodall` (about 25, 160, 270 and
  327 s) and aggregate dev scores of the variants.
- `sp-01-jane-goodall` and `sp-07-noam-chomsky` were used while the system was designed.
  Their results are not evidence of quality.
