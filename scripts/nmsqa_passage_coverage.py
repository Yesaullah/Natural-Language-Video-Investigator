"""Measure answer containment and timed-word span coverage in B1-ranked passages."""

import hashlib
import json

import numpy as np

from scripts.nmsqa_dev_comparison import ROOT, write_json
from vi.schema import QueryLabel, VideoMetadata
from vi.search.dense import QwenQueryEncoder
from vi.search.index import MODEL_DIMENSION, MODEL_ID, load_transcript_index
from vi.search.pipeline import TranscriptSearch
from vi.search.settings import SearchSettings


def timed_intervals(words):
    """Enumerate all positive-length contiguous timed-word spans in one passage."""
    starts = np.array([word.start_s for word in words])
    ends = np.array([word.end_s for word in words])
    valid = np.arange(len(words))[:, None] <= np.arange(len(words))
    stops = np.maximum.accumulate(np.where(valid, ends, -np.inf), axis=1)
    start_grid = np.broadcast_to(starts[:, None], stops.shape)
    positive = stops > start_grid
    return start_grid[positive], stops[positive]


def best_span_iou(intervals, gold):
    starts, ends = intervals
    best = 0.0
    for left, right in gold:
        overlap = np.maximum(0, np.minimum(ends, right) - np.maximum(starts, left))
        union = ends - starts + (right - left) - overlap
        best = max(best, float(np.max(overlap / union, initial=0)))
    return best


def main():
    from sentence_transformers import SentenceTransformer
    import torch

    torch.set_num_threads(4)
    sample_bytes = (ROOT / "sample.json").read_bytes()
    sample_hash = hashlib.sha256(sample_bytes).hexdigest()
    sample = json.loads(sample_bytes)
    baseline = json.loads((ROOT / "report.json").read_text(encoding="utf-8"))
    if sample_hash != baseline["sample_sha256"]:
        raise ValueError("Frozen sample does not match the baseline report")
    labels = [QueryLabel.model_validate(row) for row in sample["labels"]]
    settings = SearchSettings.model_validate(baseline["b1_settings"])
    revision = baseline["revisions"]["qwen"]
    identity = QwenQueryEncoder(revision).identity
    embedder = SentenceTransformer(MODEL_ID, revision=revision, device="cpu",
                                   truncate_dim=MODEL_DIMENSION, local_files_only=True)
    rows, index_hashes = [], {}
    for metadata in sample["videos"]:
        video = VideoMetadata.model_validate(metadata)
        video_id = video.video_id
        index = load_transcript_index(ROOT / "indexes" / video_id, video_id, synthetic=False)
        if index.video != video or index.timeline is None or index.timeline.status != "speech":
            raise ValueError(f"Unexpected saved index: {video_id}")
        index_hashes[video_id] = index.file_hashes
        intervals = [timed_intervals(index.timeline.words[first:stop])
                     for first, stop in index.timeline.ranges]
        search = TranscriptSearch(index, settings)
        group = [label for label in labels if label.video_id == video_id]
        texts = sorted({label.query for label in group})
        vectors = embedder.encode(texts, prompt_name=identity.query_prompt,
                                  batch_size=8, normalize_embeddings=True)
        by_text = dict(zip(texts, vectors, strict=True))

        def encode(text):
            return by_text[text]

        encode.identity = identity
        for label in group:
            scores = search.score(label.query, encode).combined
            order = sorted(range(len(scores)), key=lambda position: (-scores[position], position))
            candidates = []
            for position in order:
                passage = index.passages[position]
                contains = any(passage.start_s <= start < end <= passage.end_s
                               for start, end in label.gold_windows)
                candidates.append(dict(
                    unit_id=passage.unit_id, score=float(scores[position]),
                    window=[passage.start_s, passage.end_s], contains_gold=contains,
                    best_word_span_iou=best_span_iou(intervals[position], label.gold_windows),
                ))
            rows.append(dict(video_id=video_id, qid=label.qid, gold_windows=label.gold_windows,
                             ranked_passages=candidates))
        print(video_id, len(group), "questions", len(index.passages), "passages", flush=True)

    expected = {(label.video_id, label.qid) for label in labels}
    if (len(rows) != len(labels) or len(expected) != len(labels)
            or {(row["video_id"], row["qid"]) for row in rows} != expected
            or {tuple(key) for key in baseline["summary"]["query_keys"]} != expected):
        raise ValueError("Missing or duplicate query keys")

    summary = {}
    for name, limit in (("top_1", 1), ("top_3", 3), ("top_5", 5), ("all", None)):
        prefix = [row["ranked_passages"][:limit] for row in rows]
        summary[name] = dict(
            complete_gold=sum(any(p["contains_gold"] for p in group) for group in prefix),
            word_span_iou_0_5=sum(any(p["best_word_span_iou"] >= 0.5 for p in group) for group in prefix),
        )
    report = dict(sample_sha256=sample_hash, settings=settings.model_dump(),
                  qwen_revision=revision, index_hashes=index_hashes, query_count=len(rows),
                  summary=summary, rows=rows)
    write_json(ROOT / "passage-coverage-report.json", report)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
