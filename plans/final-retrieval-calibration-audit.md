# Public rejection calibration audit

## Completed seven-question calibration pilot

27 November 2026. All seven reviewed originals reopened with pinned frame and transcript indexes. The effective route counts were one positive and one negative for mixed, two positives and one negative for spoken, and one positive and one negative for visual. The frozen rule chose `0.9908270025851997` separately for each system. The independently checked results below use the same threshold without a team-dev refit.

| Population | System | False answers | False abstentions | Raw rank-one hits | Accepted correct hits |
|---|---|---:|---:|---:|---:|
| Public pilot | Baseline | 0/3 | 4/4 | 0/4 | 0/4 |
| Public pilot | Candidate | 0/3 | 4/4 | 0/4 | 0/4 |
| Frozen team dev | Baseline | 0/8 | 18/24 | 6/24 | 2/24 |
| Frozen team dev | Candidate | 0/8 | 18/24 | 9/24 | 2/24 |

The policy accepted zero of the three calibration negatives, which also rejected every calibration positive. Report all counts and the resulting coverage cost. The team dev results are descriptive transfer evidence. The small calibration sample cannot establish a population false-answer bound. The completeness result retains the baseline for the private held-out evaluation.

The [fitted report](../index/public-calibration/ytcommentqa/calibration.json) and [independent check](../index/public-calibration/ytcommentqa/calibration-check.json) contain the exact threshold and results. For reproduction, reuse the seven published indexes with the fit command below. The local yogurt indexes and [route report](../index/public-calibration/ytcommentqa/yogurt-route-1659.json) contain 662 frames and 1,674 timed words. The other six B2 builds used the approved Modal T4 worker with the same float32 configuration apart from device. Their B1 builds used the pinned CPU int8 Whisper and CPU Qwen settings. Local inference ranked the questions and fit the thresholds. The remote job can be reproduced with `python -B -m modal run -m scripts.modal_charades_captions::public_calibration` from the pinned environment with Modal dependencies and the project model cache.

## Local calibration review queue

**Latest review results:** Yesaullah confirmed positives 148, 1299 and 1252. Row 532 is answerable. Its local video displays the temperature and time at 254–258 s, independently located by matching the attached frame against the original. Yesaullah verified the absence judgments for 1757 and 777. Preflight now has seven rows and all six provisional route and answerability combinations. The table below preserves the initial queue.

The [review sheet](../index/public-calibration/ytcommentqa/verified-review.csv) contains Yesaullah's completed judgment for 1659 and ten remaining sourced examples. The [media inventory](../index/public-calibration/ytcommentqa/shortlist-media.json) pins the exact local files by YouTube ID, duration, and SHA-256. All 11 downloads have audio and video streams. The release JSON supplies the exact questions. The shortest path to coverage is the five checks below. If a proposed negative turns out answerable, enter `answer found` with bounds, and use another negative for that route.

| Needed label | Row and local video | What to verify |
|---|---|---|
| Spoken positive | 148, [Sketchbook](../index/public-calibration/ytcommentqa/uWAh2E0gPz4.mp4) | Listen around 14.5–31.1 s for whether the speaker says “chickens.” Record the answer and its actual bounds. |
| Visual positive | 1299, [Cocktail stirring](../index/public-calibration/ytcommentqa/ZJ4JjS10FC8.mp4) | Watch around 52.9–66.9 s for the full stirring gesture. Record its actual start and end. |
| Mixed positive | 1252, [Bat house](../index/public-calibration/ytcommentqa/CbD7yELQ6GQ.mp4) | Check 237.4–254.5 s for the demonstrated grooves and the reason they are used for grip. Confirm that the clip answers the exact question regarding smooth wood and added grip, including any false premise. Use rows 851 and 950 as backups if needed. |
| Spoken negative | 532, [Air fryer chicken wings](../index/public-calibration/ytcommentqa/cISCWl-m2n0.mp4) | Watch end to end with sound. The transcript gives 20 minutes around 97 s. Check whether a temperature is supplied anywhere, including during the cooking demonstration and on-screen text. |
| Visual negative | 1757, [Baked mussels](../index/public-calibration/ytcommentqa/F4VNbG93th4.mp4) | Watch end to end with sound. The seasoning list appears around 20 s. Check whether the video also shows or says when the requested seasonings are added. Row 423 is a backup. |

Enter a reviewer name and evidence for every completed row. Use `positive confirmed` or `answer found` with start and end seconds. Use `absent verified` with `yes` in `full_with_sound`, blank times, and a note describing the missing detail and what appeared instead. Use `ambiguous` or `unavailable` when appropriate. Leave unused backups blank.

Run the preflight from the repo root to check reviewed media against the inventory and list route coverage before indexing.

```powershell
python -B -m scripts.team_public_calibration check --review 'index/public-calibration/ytcommentqa/verified-review.csv'
```

The [verified reserved inventory](../index/public-calibration/ytcommentqa/reserved-inventory.json) compares the seven reviewed public videos against the project reservations. Exact IDs and SHA-256 hashes had zero matches. A three-second visual fingerprint screen compared 420 pairs across the seven sources and 60 local reserved videos, including all six assigned held-out originals. The single flagged pair showed different dark title cards on inspection. Repeated the six Theora decodes with one decoder thread and checked sample counts against media durations. Charades source IDs with media outside the workspace were checked against the manifest and the documented source collection, in which workers recorded scripted activity videos. The visual screen covers local files. The held-out labels stayed with the custodian. [Visual screen](../index/public-calibration/ytcommentqa/reserved-overlap-screen.json) · [Theora recheck](../index/public-calibration/ytcommentqa/reserved-overlap-theora.json) · [Charades source collection](https://arxiv.org/html/1604.01753#S2)

After the existing yogurt index build exits, run the following in the pinned local pilot environment with `HF_HOME` pointing to `index/pilot-model-cache` and offline mode enabled. The runner reuses any completed local indexes under the specified output directory, checks route coverage on real indexes and applies the same frozen threshold rule separately for each system.

```powershell
& 'index/pilot-venv/Scripts/python.exe' -B -m scripts.team_public_calibration fit --review 'index/public-calibration/ytcommentqa/verified-review.csv' --reserved 'index/public-calibration/ytcommentqa/reserved-inventory.json' --out 'index/public-calibration/ytcommentqa'
```

A successful fit writes `index/public-calibration/ytcommentqa/calibration.json` with the thresholds, operating points, scores and provenance. Seven reviewed questions constitute a small calibration pilot. Report the small counts and their limits on generalization.

## YTCommentQA verification shortlist

27 November 2026. Downloaded the [official YTCommentQA annotations](https://github.com/lgresearch/YTCommentQA/blob/main/README.md) to `index/public-calibration/ytcommentqa/dataset.json`. SHA-256 `b6cd61581c2e5e2e15b0ed8ee0bd6e6d45abdd5ba7af5558cf1d5f9bb0dcc368`. Routing all 2,332 unedited questions with both indexes assumed available yielded the counts below. Counts describe the source labels before verification on playable media.

| Effective route if both indexes are usable | Source positives | Source negatives |
|---|---:|---:|
| Spoken | 1,848 | 308 |
| Visual | 133 | 15 |
| Mixed | 25 | 3 |

YTCommentQA is the closest public source for the team's instructional videos. Two crowd workers judged each question and a third resolved disagreement when needed. Their protocol used a timestamp-centered visual excerpt and transcript, with a limited extension. The evidence confirms judgments on those excerpts. Whole-video absence and the plausibility of each proposed near miss still need verification. The official JSON contains YouTube IDs and evidence spans expressed as caption IDs. It does not distribute the video files. The official YouTube oEmbed endpoint returned HTTP 200 and a title for all 13 shortlisted IDs. This verifies metadata availability. Playback, stable local media, and identity disjointness still need confirmation. [Annotation method, section 3.3](https://arxiv.org/html/2401.17343#S3.SS3)

CoMET-Bench supplies time-localized positives and independently double-annotated negatives. Its media require approved access, and its negatives can be scoped to a subinterval or a conditional counting task. The exact media and effective route coverage remain unverified. VirtueBench annotates answerability at different sampled frame levels, which can omit evidence present in the original. Neither was eligible for this fit. [CoMET-Bench](https://alexco1d.github.io/comet/) · [VirtueBench methodology](https://openaccess.thecvf.com/content/CVPR2026/papers/Yu_VirtueBench_Evaluating_Trustworthiness_under_Uncertainty_in_Long_Video_Understanding_CVPR_2026_paper.pdf)

### Clips to check

Use the exact `question` at the specified row in the release JSON. Descriptions below are cues for review. Positive windows are start and end from the indexed caption IDs, rounded for navigation. They are starting points for locating the complete answer. Start with the two mixed negative proposals because the release has only three mixed negatives in total. The third concerns a creator name change and was left off this technical-content shortlist.

| Route | Release row | Source label | Video and evidence to check |
|---|---:|---|---|
| Mixed | 1659 | Absent verified by Yesaullah | [Instant Pot yogurt](https://www.youtube.com/watch?v=fdeb-Zswehs). Yesaullah reported a single boil and confirmed the absence judgment in chat. |
| Mixed | 1957 | Negative proposal | [Wheelbarrow tire repair](https://www.youtube.com/watch?v=03MMjZZtGKs). Does the presenter explain why the plug stays in when the insertion tool is withdrawn? Watch the complete video with sound. |
| Mixed | 851 | Positive | [Light switch](https://www.youtube.com/watch?v=-R8EhNDd738), 318.7–342.0 s. Check that it answers why the ground wire was left disconnected. A view of the switch alone gives no reason. |
| Mixed | 950 | Positive | [Shed roof](https://www.youtube.com/watch?v=t0wwu-jlY2M), 18.9–38.2 s. The question itself references 28 and 57 s. Check both moments for the explanation and record the complete bounds. |
| Mixed | 1252 | Positive | [Bat house](https://www.youtube.com/watch?v=CbD7yELQ6GQ), 217.6–254.5 s. Check whether the video explains why it uses smooth wood instead of added grip. |
| Visual | 1299 | Positive | [Cocktail stirring](https://www.youtube.com/watch?v=ZJ4JjS10FC8), 52.9–66.9 s. Locate the demonstrated stirring gesture. |
| Visual | 756 | Positive | [Fridge water filter](https://www.youtube.com/watch?v=c2OPT44anvM), 98.5–112.4 s. Locate the reset operation after replacement. |
| Visual | 1757 | Negative proposal | [Baked mussels](https://www.youtube.com/watch?v=F4VNbG93th4). Check whether the addition of the requested seasonings is shown or described. Watch the complete video with sound. |
| Visual | 423 | Negative proposal | [Vinyl siding repair](https://www.youtube.com/watch?v=JaN2JiBrHgw). Check whether the fixture mounting block appears or is discussed, including opening images. Watch the complete video with sound. |
| Spoken | 940 | Positive | [Cheesecake strawberries](https://www.youtube.com/watch?v=ut7nAdIQRcQ), 0.0–21.8 s. Verify the amount of powdered sugar. The source marks it visual-answerable. The frozen query router assigns it to spoken under the stated index assumption. |
| Spoken | 148 | Positive | [Sketchbook](https://www.youtube.com/watch?v=uWAh2E0gPz4), 8.6–41.6 s. Verify the spoken word around 21 s. |
| Spoken | 532 | Negative proposal | [Air fryer chicken wings](https://www.youtube.com/watch?v=cISCWl-m2n0). Check whether the cooking temperature and time are supplied anywhere, including spoken instructions and on-screen text. Watch the complete video with sound. |
| Spoken | 589 | Negative proposal | [Toilet flapper](https://www.youtube.com/watch?v=GB_jrMvUL0g). Check whether the instructions cover a toilet brand absent from the adjustment chart. Watch the complete video with sound. |

For each row, return the release row ID, original video ID, verifier name, whether the complete original played with sound, and one of `positive confirmed`, `absent verified`, `answer found`, `ambiguous` or `unavailable`. For a positive or an answer found, give start and end seconds and the answer you observed. For `absent verified`, describe why the question is plausible for that video and what related material appeared instead. An ambiguous, unavailable or out-of-domain row does not qualify. If a row changes class, keep that finding and use another verified row to fill the vacated route and class. These 13 rows are a starter set. Six confirmed negatives would leave a pooled 20% target permitting at most one false answer, so report the small sample explicitly.

After review, obtain authorized copies of the same originals, confirm their source IDs and hashes against reserved media, build the pinned indexes, and count actual routes and classes. YTCommentQA requires a provenance adapter before the current fitter can accept its public calibration split. No threshold was fitted in this follow-up.

### Transcript screening before human review

Screened the six proposed negatives using the released caption tracks. These are screening findings and remain separate from the required independent whole-video judgments.

- **Remove 589 from the proposed negative pool.** The transcript explicitly starts instructions for an unlisted toilet model at 37.4 s and continues through the adjustment procedure.
- **Set 1957 aside as likely answerable or ambiguous.** Around 125.6 s the presenter says rubber cement is used for adhesion, then demonstrates withdrawing the applicator while the plug stays in place around 148–153 s. The original can settle whether that is a sufficient explanation. Prioritize 1659 for mixed negative review.
- **Retain 1659 for review.** The captions distinguish initial heating from timed incubation after cooling. No explicit explanation of the viewer's restart failure was found in the caption track.
- **Retain 1757 and 532 for targeted video checks.** Row 1757 lists the seasonings around 19.5 s. It asks when they are added. Row 532 states 20 minutes around 96.9 s. It also asks for the temperature. Check the full video for the additional information.
- **Retain 423 for review.** The captions discuss fixture and light blocks around 347–395 s. Review the images and narration to establish whether the specific mounting block the question refers to appears or is explained.

Transcript screening supplied no verified negatives. Yesaullah confirmed row 1659 as `absent verified` in project chat on 27 November 2026. He observed one boil and confirmed the absence of an explanation for the unexpected second boil after the full-video-with-sound check. The exact source ID was downloaded for local indexing at `index/public-calibration/ytcommentqa/fdeb-Zswehs.mp4`. Its downloaded stream is 640×360 with Opus audio, runs 661.214 seconds, and has SHA-256 `fe5a4d5d23ae469288927f86d78a70e9c9025913e473023c4c53aa05f121561c`. Confirm disjointness and the effective route on the pinned indexes before using the row in a fit. Replace rejected rows and recheck route coverage before fitting.

The frozen router returned `mixed` on the original row with availability established by the pinned-model probe. Whisper found two passages and 72 timed words in the first 25 seconds. The pinned SigLIP encoded the sampled frame at 0.0 seconds into a 1,152-dimensional vector. The media hash had no match among 60 local team and Charades video files. Full-length index attestation and complete reserved-source disjointness remain open. [Route probe](../index/public-calibration/ytcommentqa/yogurt-route-probe-1659.json)

To verify full publication, look for `index/public-calibration/ytcommentqa/yogurt-route-1659.json`. If the current CPU run is interrupted, use the same command from the repo root. The builder reuses complete indexes.

```powershell
$env:HF_HOME = (Resolve-Path 'index/pilot-model-cache').Path
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$env:PYTHONPATH = (Get-Location).Path
& 'index/pilot-venv/Scripts/python.exe' -B -u 'index/public-calibration/ytcommentqa/check-yogurt-route.py'
```

## Previous audit

26 November 2026. **Calibration remains unvalidated.** The reviewed releases and local inputs supplied zero eligible, verified negatives and zero fully attested calibration rows on each effective route. The baseline stays active. The [protocol](../index/team-final-dev/protocol.json) requires a lowest threshold per system that accepts at most 20% of verified public near-miss negatives, with both label classes on all three effective routes. Acceptance includes equality. Each fitted operating point must report false answers, false abstentions and accepted rank-one IoU ≥ 0.5 hits.

## Local public inventory and frozen routing

Counts below run the actual frozen `route_query` on each unedited query. Triples are spoken / visual / mixed. The both-indexed and frames-only columns show exact router outputs for those availability assumptions. A playable stream and a nonempty pinned index are required to know the effective route on real video. NMSQA is audio-only. Its speech-only column shows the result with a usable speech index.

| Local source | Videos / positives / verified negatives | Both indexed | Frames only | Speech only |
|---|---:|---:|---:|---:|
| Charades-STA reserved calibration | 30 / 76 / 0 | 70 / 6 / 0 | 0 / 76 / 0 | 76 / 0 / 0 |
| TVR validation | 2,179 / 10,895 / 0 | 9,715 / 1,163 / 17 | 0 / 10,895 / 0 | 10,895 / 0 / 0 |
| NMSQA development sample | 12 / 191 / 0 | 184 / 7 / 0 | 0 / 191 / 0 | 191 / 0 / 0 |
| NMSQA human test sample | 171 / 171 / 0 | 164 / 7 / 0 | 0 / 171 / 0 | 171 / 0 / 0 |
| Eligible, attested public calibration | 0 / 0 / 0 | — | — | — |

- **Charades-STA.** The 30 reserved calibration IDs are disjoint from the 30 dev and 60 test IDs in the workspace manifest. None has local original media or a release index. IDs alone cannot rule out content duplicates. The source text has timed positive moments. Even with both indexes, the frozen router sends just six positives to visual and none to mixed. The official challenge lists original-size and 480p archives. No negatives accompany the local annotations. [Charades data release](https://vuchallenge.org/charades.html) · [TALL paper](https://openaccess.thecvf.com/content_iccv_2017/html/Gao_TALL_Temporal_Activity_ICCV_2017_paper.html)
- **TVR.** The paper assigns video clip IDs to a single split. The local validation file has timed positives and includes video-, subtitle-, and jointly sourced annotations. Those labels are independent of the frozen router. Source clip audio, video alignment, and content disjointness remain unverified locally. The official companion release offers subtitles and features and documents an access process for extracted TVQA frames. These assets cannot supply playback with original audio. [TVR paper, section E](https://arxiv.org/html/2001.09099) · [Official annotations](https://github.com/VALUE-Leaderboard/DataRelease/blob/main/DATA.md) · [TVQA release](https://github.com/jayleicn/TVQA/blob/master/data/README.md)
- **NMSQA.** The shipped recordings provide timed answer spans and no local negative class. The team's local samples are already dev and test. Audio recordings cannot exercise both frame and speech retrieval. [NMSQA release paper](https://arxiv.org/abs/2203.04911)

## Public negative releases checked

| Release | Positive and playback evidence | How negatives were checked | Disposition |
|---|---|---|---|
| Moment of Untruth on Charades-STA and QVHighlights | Timed positives and public pair assignments. Charades media are separately distributed. QVHighlights specifies YouTube parent ID and clip bounds. | In-domain negatives swap queries between videos. Test pairing filters using the similarity of the query to existing positive captions, using the lower half of similarity scores. Out-of-domain prompts come from an LLM. Neither procedure verifies absence by watching the target. | Keep Charades assignments off reserved dev/test IDs. For QVHighlights compare parent IDs as well as segment IDs and hash correctly cut audio/video. Treat in-domain rows as proposals for whole-clip review; discard out-of-domain rows. No imported examples or effective counts. [Paper](https://openaccess.thecvf.com/content/WACV2025/papers/Flanagan_Moment_of_Untruth_Dealing_with_Negative_Queries_in_Video_Moment_Retrieval_WACV_2025_paper.pdf) · [Released data](https://github.com/keflanagan/MomentofUntruth/tree/main/dataset) · [QVHighlights media mapping](https://github.com/jayleicn/moment_detr/blob/main/data/README.md) |
| Charades-STA-RF and ActivityNet Captions-RF | The official repository releases validation/test relevance labels and links to features. Positive intervals come from the source grounding datasets. | Randomly reassign a video, then require max BERT cosine similarity below 0.2 against the target's positive query texts. This compares text and does not establish whole-video absence. | Do not import test or reused Charades IDs. A disjoint subset would need source clips, full review of negatives and effective routing measured on pinned indexes. [Paper, section A.5](https://proceedings.neurips.cc/paper_files/paper/2024/file/4b96695d9885f038110b8b16ef50e882-Paper-Conference.pdf) · [Official release](https://github.com/HuiGuanLab/RaTSG) |
| VidHalluc | The authors release paired visual clips and QA. Yes/no action labels refer to whether a prominent action is present. They do not provide answer-localization windows for this subset. | Humans validated the paired scene/action descriptions and corrected generated questions and answers. Pairing visually distinct clips from related scenes creates plausible near misses. | A useful visual negative source if the exact released clip and action-absence judgment are confirmed. Its visual QA does not supply timestamped positives or demonstrated spoken/mixed coverage. Check parent source IDs and content before any separate calibration assignment. [Paper, sections 3.1–3.2](https://openaccess.thecvf.com/content/CVPR2025/papers/Li_VidHalluc_Evaluating_Temporal_Hallucinations_in_Multimodal_Large_Language_Models_for_CVPR_2025_paper.pdf) · [Official release](https://people-robots.github.io/vidhalluc/) |
| AVHBench | Clip-level audio/visual judgment QA. Built from AudioCaps and VALOR test sources. The release schema supplies QA labels, with no positive retrieval windows. | Reviewers checked generated question/answer content against audio and vision, corrected wrong labels and removed ambiguous rows. | Neither a verified time-aligned calibration set nor approved reuse of upstream test clips. Many auditory cues are environmental sounds beyond the release's speech path. [Paper, section 3](https://proceedings.iclr.cc/paper_files/paper/2025/file/3cc685788a311fa35d8d41df93e288ca-Paper-Conference.pdf) · [Official release](https://github.com/kaist-ami/AVHBench) |
| HARD-TIME | 4,812 temporal positives and 4,631 contrastive hard negatives across 5,942 videos, with overlapping videos between tasks. The gated release expressly excludes source video, transcripts and evidence artifacts. | The authors describe hand-curated questions with plausible entity substitutions absent by construction. Public material does not permit a row-level check against the exact underlying video or establish per-route class coverage. | Closest annotation design. The source files and aligned playable media could not be obtained, the exact source IDs could not be verified, and the card designates held-out benchmark use. Its published example about what the presenter says before showing nail results routes to mixed if both indexes exist. Full counts are unknown. [Author methodology](https://www.seldon.global/blog/hard-times) · [Release card and access terms](https://huggingface.co/datasets/Seldon-Technologies/HARD-TIME) |
| MomentBench | Corpus-level moment retrieval with a downloader and no-answer cases. | The release describes model annotation and model adjudication, with human review still pending. | Whole-clip verification and single-video label conversion would be necessary. [Official benchmark](https://momentbench.com/) |

Repository-shell access to the pinned Charades archive, `raw.githubusercontent.com`, and `api.github.com` failed at DNS resolution during acquisition probes. Official documentation was inspected through web search and browsing. No eligible public release supplied all required inputs, so no new calibration media or indexes were prepared and neither threshold was fitted. Route counts for unimported releases are unmeasured. The zero eligible counts describe the attested data in this audit.

## Operating points and next inputs

| Operating point | System | Threshold | False answers | False abstentions | Accepted correct hits |
|---|---|---|---:|---:|---:|
| Frozen team dev, raw only | Baseline | None | 8/8 | 0/24 | 6/24 |
| Frozen team dev, raw only | Candidate | None | 8/8 | 0/24 | 9/24 |
| Public calibration | Both | Pending | — | — | — |

1. Obtain exact audio/video originals for a public-only subset with timestamped positives and enough speech-bearing video to supply all six route × label cells in one supported dataset. TVR is a candidate if aligned licensed original clips and independently verified near misses become available. The reserved Charades IDs can supply additional visual diagnostics. The current fitter accepts one public manifest per fit. Record source IDs, parent IDs, exact clip bounds, playable duration, and media SHA-256. Check those identities and hashes against all dev/test reservations, including the inputs used for frozen score references. The custodian can check reserved held-out media identities without sharing questions or labels.
2. Have an independent person watch each target original end to end with sound to verify that each plausible near miss is absent and log the reason and verifier. For any adapted positives, verify the complete playback moment and its time base. Run the router on original query text with actual indexed modality availability and keep a count for each route × label cell. A nominal label type or a silent/audio-only file cannot establish mixed coverage.
3. Build word-timed B1 and B2 with the pinned code used by `scripts.team_final_holdout.build_inputs` and use `scripts.team_final_dev.LocalSearches(..., allow_reserved=True)` for both systems with the attested public indexes. Pass `(video_id, query)` only to prediction. Pass the verified public manifest, labels, reserved hashes, matched media hashes and validated result mappings to `scripts.team_final_dev.fit_threshold` once per system. Its current public dataset allowlist is `charades-sta`, `tvr`, and `nmsqa`. A newly selected source outside that list needs an explicit reviewed provenance adapter before use. Compute counts with `scripts.team_final_holdout.operating_point` and record the lowest qualifying thresholds, routed counts, data provenance and hashes. Apply the two locked thresholds to the existing team dev predictions for descriptive counts and promotion checks. Neither team split supplies fitting rows.

## Reproduce the local counts

Use the 30 `cal` IDs from `index/charades-sta-dev/manifest.json` to select query strings after `##` in `index/charades-sta-dev/source/train.txt`. Use `desc` from `index/tvr-feasibility/tvr_val_release.jsonl` and `labels[*].query` from `index/nmsqa-dev-comparison/sample.json` and `index/nmsqa-human-test/sample.json`. For each source, use `Counter(route_query(q, speech=speech, frames=frames)[1] for q in queries)` with `(True, True)`, `(False, True)`, and `(True, False)`. The file hashes and raw counts are in the [paired report](../index/team-final-dev/paired-report.json).
