# Team video labeling guide

Label the **10 originals listed below**, with **six questions per video**. Return the development batch first so we can run the next evaluation. Send the held-out batch separately to Yesaullah. If your media folder contains extra recordings, use the filenames in this guide to identify your assignments. The Jane Goodall and Noam Chomsky interviews already have labels.

| Batch | Videos | Answerable | Deliberately unanswerable | Total |
|---|---:|---:|---:|---:|
| Development | 4 | 16 | 8 | 24 |
| Held-out final evaluation | 6 | 24 | 12 | 36 |
| Total | 10 | 40 | 20 | 60 |

## 1. Development videos

The cues below suggest where to look for four distinct answerable questions. Use what the footage actually shows. Submit all 24 rows together. The four recordings already have indexes, so questions authored in this round carry `late=true`. Use the original recordings as your source.

| Exact filename | What to look for |
|---|---|
| `ac-09-origami.ogv` | A fold detail you can see in one frame, two distinct folding actions, and a short sequence of folds. |
| `ac-03-lacemaking.webm` | A visible tool or pattern, two distinct hand movements, and a sequence in the lacemaking process. The clip is silent. |
| `mx-02-motion-capture.webm` | An on-screen control, an installation step, a spoken explanation, and a moment where narration identifies a visible result. |
| `mx-09-fantasy-art.webm` | A visible output detail, a screen change, a spoken choice, and a moment where narration explains which visible change follows that choice. |

## 2. Held-out final evaluation videos

Use the same labeling procedure for these six videos. Return the 36 rows **directly and privately to Yesaullah**, the test custodian, in a separate file from the dev batch. Keep questions, answers, timestamps, and review notes in custodian storage until final evaluation. Use a second reviewer insulated from system tuning.

| Exact filename | What to look for |
|---|---|
| `ac-02-skate-paris.webm` | A visible location or board detail, two distinct riding actions, and a short sequence during the ride. |
| `ac-08-farm-drive.ogv` | A visible road detail, two changes during the drive, and an ordered sequence of landmarks or maneuvers. |
| `mx-10-whiskers.webm` | A spoken explanation, a visual detail, an observable change, and a moment whose meaning depends on both speech and picture. |
| `mx-03-desert-painter.webm` | A visible brush or canvas detail, a change over time, a spoken explanation, and an edit identifiable using both speech and picture. |
| `sp-04-jimmy-wales.ogv` | Two distinct spoken points, an answer that needs its surrounding explanation, and a fourth distinct moment. |
| `sp-02-pale-red-dot.webm` | Two distinct spoken points, a reason or explanation with useful playback context, and a fourth distinct moment. |

## How to label each video

1. Watch the full original recording with sound. Work without generated transcripts, captions, indexes, or search results. Write English questions a viewer could naturally ask. Keep timestamps and answers out of the question wording.
2. **`q01`–`q04` are answerable.** For each, give the shortest playback interval that contains the complete answer. Use seconds from the start of the original video, with decimals where useful. Start when the evidence begins and stop when the answer or action is complete. A “why” question needs the explanation. An “X then Y” question needs one interval covering both events. If two separate moments each fully answer the question, list both start–end pairs. Check `0 <= start < end <= video duration`.
3. **`q05` and `q06` are deliberately unanswerable.** For `q05`, use a plausible near miss about a real person, object, or setting in the recording and ask about an event or statement absent throughout. For `q06`, use a different near miss, an answerable question borrowed from another video in the same category whose answer is absent here, or an unrelated question. Recheck the whole recording for both. Leave the timestamps blank and add a short note about why each has no answer.
4. Let the footage determine the question type. If a suggested cue is absent, substitute another moment. On the mixed videos, aim for a genuinely mixed question when the footage supports one. Try listening alone or watching silently. If one suffices, use the matching speech or visual category.

## What to send back

A simple table or spreadsheet is enough for the first handoff. Send **one file for dev and one for held-out**. Use the same columns in both. Start the question IDs over on each video. If a question has multiple correct intervals, put the additional start–end pairs in Notes. The sample below uses an imaginary video.

| Video filename | ID | Question | Start (s) | End (s) | Notes |
|---|---|---|---:|---:|---|
| `example-video.webm` | `q01` | When does the presenter tighten the clamp around the board? | 42.5 | 46.2 | |
| `example-video.webm` | `q05` | When does the presenter move the clamp to the opposite edge of the board? | | | Near miss. The clamp stays on the same edge throughout. |

The custodian can add the metadata and convert the table to JSONL after review. If you prefer to return JSONL, use one JSON object per line. Put your name in `author` and leave `verifier=null` until review. Include notes about the negatives alongside your submission.

## What the metadata means

| Field | How to fill it |
|---|---|
| `video_id` | Filename without the extension. For example, `ac-09-origami.ogv` becomes `ac-09-origami`. |
| `qid` | Question number within that video. Use `q01`–`q04` for answerable questions and `q05`–`q06` for unanswerable questions. |
| `query` | The exact question the viewer would ask. |
| `answerable` | `true` when the video contains the answer and `false` when it is deliberately absent. |
| `gold_windows` | Correct playback intervals in seconds. Use `[[42.5,46.2]]` for one interval, `[[42.5,46.2],[70,74]]` if either interval fully answers it, and `[]` for a negative. |
| `qtype` | `spoken` if speech alone suffices, `visual` if one frame suffices, `temporal` if the visual action or change unfolds over time, and `mixed` if both speech and picture are needed. Use `null` for negatives. |
| `multi_event` | `true` for a question requiring an ordered sequence of events, such as folding the edge and then flipping the paper. Use `false` for a single action or a negative. |
| `neg_type` | `near_miss` for a plausible absent event or statement, `swap` for a verified absent question borrowed from a same-category video, and `ood` for an unrelated question. Use `near_miss` for `q05` and `null` for positives. |
| `author` | Person who wrote the question, such as Murtaza. |
| `verifier` | A different person who checked the label. Add their name after review. Use `null` for unchecked rows. |
| `late` | Whether a dev question was authored after its video was indexed. Use `true` for questions written now for the four dev videos and `false` for this held-out assignment. |

Example JSONL for the two imaginary rows above:

```jsonl
{"video_id":"example-video","qid":"q01","query":"When does the presenter tighten the clamp around the board?","answerable":true,"gold_windows":[[42.5,46.2]],"qtype":"temporal","multi_event":false,"neg_type":null,"author":"Murtaza","verifier":null,"late":true}
{"video_id":"example-video","qid":"q05","query":"When does the presenter move the clamp to the opposite edge of the board?","answerable":false,"gold_windows":[],"qtype":null,"multi_event":false,"neg_type":"near_miss","author":"Murtaza","verifier":null,"late":true}
```

## Review and completion

- A second person verifies **both negatives and independently timestamps at least one positive per video** before seeing the author's timestamps. Keep the independently recorded bounds, compare them before reconciling disagreements, and put the reviewer's name on the checked rows.
- For the dev batch, Yesaullah adds the 24 reviewed rows to the eight existing ones in `data/tl/queries_dev.jsonl`, for 32 total. Check unique `(video_id, qid)` pairs and valid timestamp bounds. Freeze all four reviewed label sets and explicitly confirm the freeze before generating predictions.
- For the held-out batch, the custodian keeps the 36 reviewed labels in a private `queries_test.jsonl`. Record its hash and keep the labels sealed during development. Final scoring follows the system and threshold freeze. The 30-video roster and split manifest serve as the media inventory.

**Selection record.** The assignments use the existing split manifest. Python's `random.Random(20261123)` sampled two IDs per group from lexicographically sorted candidates, in this order: dev action-heavy, dev mixed, test action-heavy, test mixed, and test speech-heavy. The two existing interview assignments were retained separately.
