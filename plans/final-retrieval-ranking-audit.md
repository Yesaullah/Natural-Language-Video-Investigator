# Frozen candidate ranking audit

26 November 2026. Recomputed best-reference temporal IoU from the [sealed labels](../data/tl/queries_dev.jsonl) and [saved candidate predictions](../index/team-final-dev/candidate-predictions.json). The candidate hit 9/24 at rank one and 14/24 through rank five. The table contains all five recoverable misses and every lower-ranked hit. The remaining ten positives had no hit in the five returned windows. All intervals are half-open in original-video seconds. Scores are the saved result score and the saved raw route score, respectively. For speech the raw score is the hybrid BM25/cosine score. For visual the result score is standardized, and the raw score is the SigLIP sigmoid probability. See the [calibration audit](final-retrieval-calibration-audit.md) for the separate acceptance analysis.

| Query | Effective route | Gold (s) | Returned rank | Window (s) | IoU | Result score | Raw route score |
|---|---|---|---:|---|---:|---:|---:|
| Motion Capture q03 | spoken | [79, 88) | 1 | [40.01, 44.55) | 0.000 | 0.417267 | 0.417267 |
| | | | 2 | [73.57, 90.73) | 0.524 | 0.399719 | 0.399719 |
| | | | 5 | [76.35, 90.73) | 0.626 | 0.363165 | 0.363165 |
| Fantasy Art q01 | visual | [259, 271) | 1 | [161.007, 169.007) | 0.000 | 9.533289 | 0.998808 |
| | | | 2 | [263.007, 271.007) | 0.666 | 9.529827 | 0.998455 |
| Fantasy Art q03 | spoken | [110.30, 120.60) | 1 | [111.95, 114.49) | 0.247 | 0.510126 | 0.510126 |
| | | | 3 | [111.95, 120.57) | 0.837 | 0.462218 | 0.462218 |
| Jane Goodall q03 | spoken | [250, 261) | 1 | [256.90, 267.02) | 0.241 | 0.576229 | 0.576229 |
| | | | 3 | [247.28, 264.28) | 0.647 | 0.484994 | 0.484994 |
| Noam Chomsky q02 | spoken | [69, 80) | 1 | [53.86, 62.93) | 0.000 | 0.457112 | 0.457112 |
| | | | 2 | [65.47, 79.22) | 0.703 | 0.448356 | 0.448356 |

- **Motion Capture q03.** The question asks when he picks the add-on file and confirms installation. Neither lexical cue family fires on this wording, so indexed speech sends the temporal query to the spoken route. The winning passage says to find and download the Blender add-on ZIP, sharing the add-on and file cues. Both hits include the spoken instructions to find the downloaded add-on, select it, and click Install. Rank five starts closer to gold. The saved evidence establishes a procedural-stage ranking error compounded by routing. Original playback is needed to confirm that both UI actions occur within either hit.
- **Fantasy Art q01.** The winning 165.007 s frame visibly contains the dragon-versus-wizard prompt and its text response. The 267.007 s frame shows the four generated dragon illustrations in a grid. The wrong stage has a small but real score advantage (0.003462 standardized). One saved caption misidentifies the winning frame as GitHub, so the anchor images resolve the discrepancy. This is a visual ranking error. The lower window covers the static output at its anchor even though it omits the first four seconds of the annotated range.
- **Fantasy Art q03.** The rank-one excerpt repeats the exact “Do you understand?” phrase and stops at the question. Rank three also says the aim was to have ChatGPT acknowledge the prompt works and makes sense. The frozen causal expansion checks only for specific opening connectives, which the next sentence (“I'm basically asking…”) lacks. The win is an incomplete answer driven by quote overlap, with an answer-bearing longer pair already available. Rank two stops at the same point as rank one.
- **Jane Goodall q03.** Rank one repeats “important to develop” and “Roots and Shoots,” then runs into a new interview question. Rank three contains the preceding reason, that she was meeting many young people who had lost hope. The saved transcript places the reason before the program reference. Extending the winner forward would still miss it. This is an incomplete answer with the wrong start boundary, and a reason-bearing alternative already exists.
- **Noam Chomsky q02.** The winner says an agreement existed between Gorbachev and the U.S. Rank two states the concession that a united Germany could join NATO. The top clip overlaps the wording and named parties while omitting the terms requested. This is an introduction-versus-answer ranking error. The gold and hit end times differ by 0.78 s, but the transcript completes the concession by 79.22 s.

The common result in three spoken questions is that the highest-scoring excerpt repeats the question's topic or setup while a neighboring sentence supplies the requested reason or terms. A scoped follow-up would test a completeness preference between the existing speech candidates on fresh data, including both preceding and following sentences and checking preservation of prior hits. The visual failure and the misrouted installation question have different causes. The evidence does not support a single global score or window-width change. The completeness observations above come from saved transcripts and the two stored visual anchors. They are diagnostic and the independent A/B review is still pending.

## Reproduce

Read candidate prediction rows in saved rank order, join to the sealed labels by `(video_id, qid)`, use `scripts.team_final_dev.top_iou(label, [window])` for each candidate, and keep answerable rows with rank-one IoU below 0.5 and at least one later IoU at or above 0.5. Read the raw score and source from the corresponding `audit.ranked` entry. The protocol, predictions and paired report are byte-preserved.
