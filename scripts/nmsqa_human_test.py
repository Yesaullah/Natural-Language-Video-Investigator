"""Run the frozen NMSQA human-speech comparison with per-recording checkpoints."""

import argparse
import json
from statistics import mean
from time import perf_counter

from scripts.nmsqa_dev_comparison import (
    ROOT as DEV, QWEN_REV, WHISPER_REV, build_index, config_digest, indexing_config,
    random_baseline, transcriber, write_json,
)
from scripts.nmsqa_extractive_qa import BATCH_SIZE, MAX_ANSWER_TOKENS, MODEL, MODEL_DIR, REVISION, predict_group
from scripts.validate_nmsqa_human_test import ROOT
from vi.eval.metrics import best_iou_with_gold
from vi.eval.run_eval import B0_BOOTSTRAP_N, B0_BOOTSTRAP_SEED
from vi.eval.transcript_eval import VideoDraws
from vi.schema import QueryLabel, VideoMetadata
from vi.search.dense import QwenQueryEncoder
from vi.search.index import MODEL_DIMENSION, MODEL_ID, load_transcript_index
from vi.search.pipeline import TranscriptSearch
from vi.search.settings import SearchSettings, Standardization
from vi.transcript_pilot import file_sha256

SAMPLE_SHA256 = "916f2f8b490edfbaf6beb483e6e3b53c91f24ef031ba6270837f0cf3c3ca3bbf"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def inputs():
    sample_path = ROOT / "sample.json"
    if file_sha256(sample_path) != SAMPLE_SHA256:
        raise ValueError("Test manifest differs from the frozen sample")
    sample = read(sample_path)
    labels = [QueryLabel.model_validate(row) for row in sample["labels"]]
    videos = {row["video_id"]: VideoMetadata.model_validate(row) for row in sample["videos"]}
    if len(labels) != 171 or len(videos) != 171 or {label.video_id for label in labels} != videos.keys():
        raise ValueError("Unexpected frozen question or recording coverage")
    return labels, videos


def run_b0(labels, videos):
    dev_path = DEV / "report.json"
    dev = read(dev_path)
    if dev["sample_sha256"] != file_sha256(DEV / "sample.json"):
        raise ValueError("Dev baseline refers to a different dataset")
    report = random_baseline(labels, videos, pool=dev["b0"]["length_pool"])
    report.update(sample_sha256=SAMPLE_SHA256, dev_report_sha256=file_sha256(dev_path))
    write_json(ROOT / "b0-report.json", report)
    print("B0", json.dumps(report["summary"]), flush=True)
    return report


def predict(index, label, settings, fit, embedder, tokenizer, qa, torch):
    identity = QwenQueryEncoder(QWEN_REV).identity
    vector = embedder.encode(label.query, prompt_name=identity.query_prompt, normalize_embeddings=True)

    def encode(_):
        return vector

    encode.identity = identity
    search = TranscriptSearch(index, settings)
    result = search.search(label.query, encode, fit)
    ranked = sorted(enumerate(search.score(label.query, encode).combined), key=lambda x: (-x[1], x[0]))[:3]
    key = label.video_id, label.qid
    ranking = {key: {"ranked_passages": [{"unit_id": i} for i, _ in ranked]}}
    candidates = predict_group(index, [label], ranking, tokenizer, qa, torch)[key]
    chosen = max(candidates, key=lambda candidate: candidate["score"], default=None)
    top = result.results[0] if result.results else None
    window = [top.start_s, top.end_s] if top else None
    ceiling = None
    if window:
        width = window[1] - window[0]
        ceiling = max(min(width, end - start) / max(width, end - start) for start, end in label.gold_windows)
    return dict(video_id=label.video_id, qid=label.qid, b1_window=window, qa=chosen,
                qa_candidates=candidates, b1_length_iou_ceiling=ceiling,
                b1_iou=best_iou_with_gold(window, label.gold_windows) if window else 0.0,
                qa_iou=best_iou_with_gold(chosen["window"], label.gold_windows)
                if chosen and chosen["window"] else 0.0)


def run(labels, videos, baseline):
    import torch
    from sentence_transformers import SentenceTransformer
    from transformers import AutoModelForQuestionAnswering, AutoTokenizer

    dev = read(DEV / "report.json")
    dev_qa = read(DEV / "extractive-qa-report.json")
    config = indexing_config()
    qa_config = dict(model=MODEL, revision=REVISION, max_answer_tokens=MAX_ANSWER_TOKENS, batch_size=BATCH_SIZE)
    if (dev["b1_config"] != config or dev["revisions"] != dict(whisper=WHISPER_REV, qwen=QWEN_REV)
            or any(dev_qa[key] != value for key, value in qa_config.items())):
        raise ValueError("Test configuration differs from the frozen dev evaluation")
    settings = SearchSettings.model_validate(dev["b1_settings"])
    fit = Standardization.model_validate(dev["b1_fit"])
    protocol = dict(index=config, search=settings.model_dump(), fit=fit.model_dump(),
                    model_revisions=dev["revisions"], qa=qa_config, candidate_count=3)
    config_hash = config_digest(config)
    protocol_hash = config_digest(protocol)
    torch.set_num_threads(4)
    embedder = SentenceTransformer(MODEL_ID, revision=QWEN_REV, device="cpu",
                                   truncate_dim=MODEL_DIMENSION, local_files_only=True)
    embedder.default_prompt_name = None
    tokenizer = AutoTokenizer.from_pretrained(MODEL_DIR, local_files_only=True)
    qa = AutoModelForQuestionAnswering.from_pretrained(MODEL_DIR, local_files_only=True).eval()
    recognize = None
    checkpoint_dir = ROOT / "predictions"
    checkpoint_dir.mkdir(exist_ok=True)
    rows = []
    for label in labels:
        started = perf_counter()
        video = videos[label.video_id]
        index_dir = ROOT / "indexes" / video.video_id
        path = ROOT / "audio" / video.path
        if file_sha256(path) != video.sha256:
            raise ValueError(f"Frozen audio hash mismatch: {video.video_id}")
        if not (index_dir / "meta.json").is_file():
            print(f"{len(rows) + 1}/{len(labels)} transcribing {video.video_id} ({video.duration_s:.1f}s)", flush=True)
            if recognize is None:
                recognize = transcriber()
            build_index(path, index_dir, video, recognize, embedder, config_hash)
        index = load_transcript_index(index_dir, video.video_id, synthetic=False)
        if (index.video != video or index.meta.config_hash != config_hash
                or index.meta.revisions != {"whisper": WHISPER_REV, "text_embed": QWEN_REV}):
            raise ValueError(f"Index provenance mismatch: {video.video_id}")
        checkpoint = checkpoint_dir / f"{video.video_id}.json"
        provenance = dict(index_hashes=index.file_hashes, protocol_sha256=protocol_hash,
                          sample_sha256=SAMPLE_SHA256)
        if checkpoint.is_file():
            saved = read(checkpoint)
            if saved["provenance"] != provenance or saved["row"]["qid"] != label.qid:
                raise ValueError(f"Stale prediction checkpoint: {video.video_id}")
            row = saved["row"]
        else:
            row = predict(index, label, settings, fit, embedder, tokenizer, qa, torch)
            write_json(checkpoint, dict(provenance=provenance, row=row))
        rows.append(row)
        print(f"{len(rows)}/{len(labels)} saved {video.video_id} ({perf_counter() - started:.1f}s)", flush=True)

    b0 = {(row["video_id"], row["qid"]): row["hits"] / baseline["trials"] for row in baseline["rows"]}
    keys = [(row["video_id"], row["qid"]) for row in rows]
    if len(set(keys)) != len(labels) or set(keys) != b0.keys():
        raise ValueError("Prediction keys differ across systems")
    values = dict(B0=b0, B1=dict(zip(keys, [int(row["b1_iou"] >= 0.5) for row in rows], strict=True)),
                  B1_QA=dict(zip(keys, [int(row["qa_iou"] >= 0.5) for row in rows], strict=True)))
    draws = VideoDraws(labels, B0_BOOTSTRAP_N, B0_BOOTSTRAP_SEED)
    summary = {system: draws.summarize(hits) for system, hits in values.items()}
    for system, comparison in (("B1", "B0"), ("B1_QA", "B0"), ("B1_QA", "B1")):
        summary[f"{system}_minus_{comparison}"] = draws.summarize({
            key: values[system][key] - values[comparison][key] for key in keys})
    for system, field in (("B1", "b1_iou"), ("B1_QA", "qa_iou")):
        summary[system].update(hits=sum(values[system].values()), mean_iou=mean(row[field] for row in rows))
    write_json(ROOT / "report.json", dict(
        sample_sha256=SAMPLE_SHA256, protocol=protocol, b0=baseline, summary=summary,
        b1_length_precludes_hit=sum(row["b1_length_iou_ceiling"] is not None
                                  and row["b1_length_iou_ceiling"] < 0.5 for row in rows), rows=rows,
    ))
    print(json.dumps(summary, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("b0", "evaluate"))
    args = parser.parse_args()
    labels, videos = inputs()
    baseline_path = ROOT / "b0-report.json"
    if args.stage == "b0" or not baseline_path.exists():
        baseline = run_b0(labels, videos)
    else:
        baseline = read(baseline_path)
        if (baseline["sample_sha256"] != SAMPLE_SHA256
                or baseline["dev_report_sha256"] != file_sha256(DEV / "report.json")):
            raise ValueError("B0 checkpoint provenance differs from the frozen inputs")
    if args.stage == "evaluate":
        run(labels, videos, baseline)


if __name__ == "__main__":
    main()
