"""Replay the frozen NMSQA top-three extractor on SP-01 and SP-07."""

import importlib.util
import json
from pathlib import Path

from scripts.compare_identity_playback import playback as identity_playback, read_jsonl
from scripts.nmsqa_dev_comparison import write_json
from scripts.nmsqa_extractive_qa import (
    BATCH_SIZE, MAX_ANSWER_TOKENS, MODEL, MODEL_DIR, REVISION, predict_group,
)
from vi.eval.metrics import best_iou_with_gold
from vi.schema import QueryLabel
from vi.search.index import load_transcript_index
from vi.transcript_pilot import file_sha256

CONFIG = {
    "model": MODEL,
    "revision": REVISION,
    "max_answer_tokens": MAX_ANSWER_TOKENS,
    "candidate_count": 3,
    "batch_size": BATCH_SIZE,
    "span_selection": "Maximum start plus end logit; ties across passages favor earlier B1 rank",
}


def playback_clip(index, answer, query, ordinal):
    phrase = answer["window"]
    words = index.timeline.words
    first, stop = index.timeline.ranges[answer["unit_id"]]
    matched = [i for i in range(first, stop)
               if phrase[0] <= words[i].start_s and words[i].end_s <= phrase[1]]
    left, right = matched[0], matched[-1]
    while left > 0 and not ordinal.TERMINAL.search(words[left - 1].text.rstrip()):
        left -= 1
    while right + 1 < len(words) and not ordinal.TERMINAL.search(words[right].text.rstrip()):
        right += 1
    sentence = [words[left].start_s, max(word.end_s for word in words[left:right + 1])]
    expanded, rule = ordinal.playback(words, sentence)
    playback, rule = identity_playback(query, words, {"phrase_window": phrase},
                                       {"playback_window": expanded, "rule": rule})
    if not (0 <= playback[0] <= phrase[0] < phrase[1] <= playback[1] <= index.video.duration_s):
        raise ValueError(f"Invalid playback for {query}")
    transcript = "".join(w.text for w in words[left:]
                         if playback[0] <= w.start_s and w.end_s <= playback[1]).strip()
    return {"window": playback, "rule": rule, "text": transcript}


def compare(root, current, tokenizer, model, torch):
    snapshot = root / "labels-before-index.jsonl"
    baseline = json.loads((root / "report.json").read_text(encoding="utf-8"))
    if file_sha256(snapshot) != baseline["label_sha256"]:
        raise ValueError(f"Label snapshot hash mismatch: {root}")
    frozen = read_jsonl(snapshot)
    video_id = frozen[0]["video_id"]
    if frozen != [row for row in current if row["video_id"] == video_id]:
        raise ValueError(f"Current labels differ from frozen labels: {root}")
    labels = [QueryLabel.model_validate(row) for row in frozen]
    index = load_transcript_index(root / "index", "b1-modal-pilot", synthetic=False)
    if index.video.sha256 != baseline["media_sha256"] or baseline["qa_model"] != REVISION:
        raise ValueError(f"Saved index or QA revision differs from baseline: {root}")
    prior = json.loads((root / "identity-playback-report.json").read_text(encoding="utf-8"))
    prior_by_id = {row["qid"]: row for row in prior["results"]}
    baseline_by_id = {row["qid"]: row for row in baseline["rows"]}
    if prior_by_id.keys() != baseline_by_id.keys() or {q.qid for q in labels} != prior_by_id.keys():
        raise ValueError(f"Question keys differ across reports: {root}")
    rankings = {}
    for label in labels:
        original = baseline_by_id[label.qid]
        if label.query != original["query"]:
            raise ValueError(f"Question text differs from baseline: {label.qid}")
        parents = original["parents"][:CONFIG["candidate_count"]]
        if len(parents) != CONFIG["candidate_count"]:
            raise ValueError(f"Missing saved passage ranks: {label.qid}")
        for parent in parents:
            passage = index.passages[parent["parent"]]
            if [passage.start_s, passage.end_s] != parent["parent_window"]:
                raise ValueError(f"Saved passage bounds differ from index: {label.qid}")
        rankings[video_id, label.qid] = {"ranked_passages": [{"unit_id": p["parent"]} for p in parents]}

    spec = importlib.util.spec_from_file_location("ordinal_playback", root / "ordinal_playback.py")
    ordinal = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ordinal)
    candidates = predict_group(index, labels, rankings, tokenizer, model, torch)
    rows = []
    for label in labels:
        options = candidates[video_id, label.qid]
        answer = max(options, key=lambda candidate: candidate["score"])
        clip = playback_clip(index, answer, label.query, ordinal)
        gold = label.gold_windows
        earlier = prior_by_id[label.qid]
        if gold != [tuple(window) for window in earlier["gold"]]:
            raise ValueError(f"Saved playback references differ: {label.qid}")
        row = dict(qid=label.qid, query=label.query, gold=gold, candidates=options, answer=answer,
                   playback=clip, b1_iou=best_iou_with_gold(baseline_by_id[label.qid]["b1"], gold),
                   phrase_iou=best_iou_with_gold(answer["window"], gold),
                   playback_iou=best_iou_with_gold(clip["window"], gold),
                   previous_playback_iou=best_iou_with_gold(earlier["playback_window"], gold))
        rows.append(row)
        print(video_id, label.qid, json.dumps(answer["answer"]),
              f"phrase {row['phrase_iou']:.3f}, playback {row['playback_iou']:.3f}", flush=True)
    hits = {key: sum(row[key] >= 0.5 for row in rows)
            for key in ("b1_iou", "phrase_iou", "playback_iou", "previous_playback_iou")}
    return dict(video_id=video_id, index_hashes=index.file_hashes, label_sha256=file_sha256(snapshot),
                baseline_sha256=file_sha256(root / "report.json"), hits=hits, rows=rows)


def main():
    import torch
    from transformers import AutoModelForQuestionAnswering, AutoTokenizer

    torch.set_num_threads(4)
    settings_path = Path("index/nmsqa-dev-comparison/extractive-qa-report.json")
    settings = json.loads(settings_path.read_text(encoding="utf-8"))
    if any(CONFIG[key] != settings[key] for key in ("model", "revision", "max_answer_tokens", "batch_size")):
        raise ValueError("Extractor settings differ from the NMSQA run")
    current = read_jsonl(Path("data/tl/queries_dev.jsonl"))
    tokenizer = AutoTokenizer.from_pretrained(MODEL_DIR, local_files_only=True)
    model = AutoModelForQuestionAnswering.from_pretrained(MODEL_DIR, local_files_only=True).eval()
    results = [compare(Path("index") / folder, current, tokenizer, model, torch)
               for folder in ("sp01-diagnostic", "sp07-diagnostic")]
    write_json(Path("index/interview-extractor-regression.json"), dict(config=CONFIG, results=results))
    print(json.dumps({result["video_id"]: result["hits"] for result in results}, indent=2))


if __name__ == "__main__":
    main()
