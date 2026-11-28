"""Evaluate fixed extractive QA over saved top-one and top-three B1 rankings."""

import hashlib
import json
from itertools import accumulate
from pathlib import Path
from statistics import mean

from scripts.nmsqa_dev_comparison import ROOT, write_json
from vi.eval.metrics import best_iou_with_gold
from vi.eval.run_eval import B0_BOOTSTRAP_N, B0_BOOTSTRAP_SEED
from vi.eval.transcript_eval import VideoDraws
from vi.schema import QueryLabel
from vi.search.index import load_transcript_index

MODEL = "distilbert/distilbert-base-cased-distilled-squad"
REVISION = "564e9b582944a57a3e586bbb98fd6f0a4118db7f"
MODEL_DIR = Path("index/nmsqa-feasibility/qa-model") / REVISION
MAX_ANSWER_TOKENS = 30
BATCH_SIZE = 8


def extract(words, context, token_offsets, context_ids, starts, ends):
    score, first, last = max(
        (starts[i] + ends[j], i, j)
        for k, i in enumerate(context_ids)
        for j in context_ids[k:k + MAX_ANSWER_TOKENS]
    )
    left, right = token_offsets[first][0], token_offsets[last][1]
    boundaries = list(accumulate((len(word.text) for word in words), initial=0))
    matched = [word for i, word in enumerate(words)
               if boundaries[i] < right and left < boundaries[i + 1]]
    start, end = matched[0].start_s, max(word.end_s for word in matched)
    return dict(answer=context[left:right], score=score, window=[start, end] if end > start else None)


def predict_group(index, group, rankings, tokenizer, model, torch):
    tasks = []
    for label in group:
        key = label.video_id, label.qid
        for rank, passage in enumerate(rankings[key]["ranked_passages"][:3], 1):
            unit = passage["unit_id"]
            first, stop = index.timeline.ranges[unit]
            words = index.timeline.words[first:stop]
            tasks.append((key, label.query, rank, unit, words, "".join(w.text for w in words)))

    candidates = {(label.video_id, label.qid): [] for label in group}
    for start in range(0, len(tasks), BATCH_SIZE):
        chunk = tasks[start:start + BATCH_SIZE]
        encoded = tokenizer([item[1] for item in chunk], [item[5] for item in chunk],
                            return_offsets_mapping=True, return_tensors="pt", padding=True)
        if encoded.input_ids.shape[1] > model.config.max_position_embeddings:
            raise ValueError(f"Saved passage exceeds the QA model input limit: {chunk[0][0]}")
        offsets = encoded.pop("offset_mapping").tolist()
        sequence_ids = [encoded.sequence_ids(i) for i in range(len(chunk))]
        with torch.inference_mode():
            output = model(**encoded)
        start_logits, end_logits = output.start_logits.tolist(), output.end_logits.tolist()
        for i, (key, _, rank, unit, words, context) in enumerate(chunk):
            context_ids = [j for j, sequence in enumerate(sequence_ids[i]) if sequence == 1]
            answer = extract(words, context, offsets[i], context_ids, start_logits[i], end_logits[i])
            candidates[key].append(dict(rank=rank, unit_id=unit, **answer))
    return candidates


def main():
    import torch
    from transformers import AutoModelForQuestionAnswering, AutoTokenizer

    sample_bytes = (ROOT / "sample.json").read_bytes()
    sample_hash = hashlib.sha256(sample_bytes).hexdigest()
    sample = json.loads(sample_bytes)
    baseline = json.loads((ROOT / "report.json").read_text(encoding="utf-8"))
    coverage_bytes = (ROOT / "passage-coverage-report.json").read_bytes()
    coverage = json.loads(coverage_bytes)
    if sample_hash != baseline["sample_sha256"] or sample_hash != coverage["sample_sha256"]:
        raise ValueError("Baseline or ranking report has a different frozen sample")
    labels = [QueryLabel.model_validate(row) for row in sample["labels"]]
    expected = {(label.video_id, label.qid) for label in labels}
    rankings = {(row["video_id"], row["qid"]): row for row in coverage["rows"]}
    b1 = {(row["video_id"], row["qid"]): row for row in baseline["rows"]}
    trials = baseline["b0"]["trials"]
    b0 = {(row["video_id"], row["qid"]): row["hits"] / trials for row in baseline["b0"]["rows"]}
    if (len(expected) != len(labels) or expected != rankings.keys() or expected != b1.keys()
            or expected != b0.keys() or len(coverage["rows"]) != len(expected)):
        raise ValueError("Mismatched evaluation keys")
    torch.set_num_threads(4)
    tokenizer = AutoTokenizer.from_pretrained(MODEL_DIR, local_files_only=True)
    model = AutoModelForQuestionAnswering.from_pretrained(MODEL_DIR, local_files_only=True).eval()
    candidates = {}
    for video in sample["videos"]:
        video_id = video["video_id"]
        index = load_transcript_index(ROOT / "indexes" / video_id, video_id, synthetic=False)
        if index.file_hashes != coverage["index_hashes"][video_id] or index.timeline is None:
            raise ValueError(f"Index differs from the coverage run: {video_id}")
        group = [label for label in labels if label.video_id == video_id]
        candidates.update(predict_group(index, group, rankings, tokenizer, model, torch))
        print(video_id, len(group), "questions extracted", flush=True)
    if expected != candidates.keys():
        raise ValueError("Mismatched prediction keys")

    rows = []
    hits = {"top_1": {}, "top_3": {}}
    for label in labels:
        key = label.video_id, label.qid
        options = candidates[key]
        row = dict(video_id=label.video_id, qid=label.qid, candidates=options)
        for setting, limit in (("top_1", 1), ("top_3", 3)):
            answer = max(options[:limit], key=lambda item: item["score"])
            window = answer["window"]
            iou = best_iou_with_gold(window, label.gold_windows) if window else 0.0
            row[setting] = dict(**answer, iou=iou)
            hits[setting][key] = int(iou >= 0.5)
        rows.append(row)

    draws = VideoDraws(labels, B0_BOOTSTRAP_N, B0_BOOTSTRAP_SEED)
    summary = {system: dict(hits=sum(values.values()), **draws.summarize(values),
                            mean_iou=mean(row[system]["iou"] for row in rows),
                            minus_b0=draws.summarize({key: values[key] - b0[key] for key in expected}))
               for system, values in hits.items()}
    summary["top_3_minus_top_1"] = draws.summarize({
        key: hits["top_3"][key] - hits["top_1"][key] for key in expected})
    summary["top_3_gains"] = sum(hits["top_3"][key] > hits["top_1"][key] for key in expected)
    summary["top_3_losses"] = sum(hits["top_3"][key] < hits["top_1"][key] for key in expected)
    report = dict(sample_sha256=sample_hash, coverage_sha256=hashlib.sha256(coverage_bytes).hexdigest(),
                  model=MODEL, revision=REVISION, max_answer_tokens=MAX_ANSWER_TOKENS,
                  batch_size=BATCH_SIZE, query_count=len(rows), baseline=baseline["summary"],
                  summary=summary, rows=rows)
    write_json(ROOT / "extractive-qa-report.json", report)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
