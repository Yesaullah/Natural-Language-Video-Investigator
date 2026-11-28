"""Freeze and evaluate a passage sample from the pinned audio-bearing dev shard."""

import argparse
from datetime import datetime, timezone
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import random
from tempfile import TemporaryDirectory

from vi.eval.metrics import best_iou_with_gold
from vi.eval.run_eval import (
    B0_BOOTSTRAP_N, B0_BOOTSTRAP_SEED, B0_GEN_SEED, B0_N_CANDIDATES, B0_N_TRIALS,
    generate_b0_results,
)
from vi.eval.transcript_eval import VideoDraws, spoken_comparison
from vi.schema import IndexMeta, QueryLabel, VideoMetadata
from vi.search.dense import QwenQueryEncoder
from vi.search.index import MODEL_DIMENSION, MODEL_ID, load_transcript_index
from vi.search.pipeline import TranscriptSearch
from vi.search.settings import FIXTURE_SETTINGS, FIXTURE_STANDARDIZATION
from vi.transcript_pilot import (
    TIMED_PASSAGE_POLICY, decode_whisper_audio, file_sha256, index_audio, probe_media, write_index,
)

ROOT = Path("index/nmsqa-dev-comparison")
RELEASE = "f733eed2c8862d0fba8ca78de3a82844c3bf82d4"
SHARD = "data/dev-00000-of-00021-02b3445383094861.parquet"
SAMPLE_SEED = 20261123
PASSAGE_COUNT = 12
WHISPER = "dropbox-dash/faster-whisper-large-v3-turbo"
WHISPER_REV = "0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf"
QWEN_REV = "97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3"


def write_json(path, value):
    staged = path.with_suffix(".tmp")
    staged.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    staged.replace(path)


def stage():
    import pyarrow.parquet as pq

    shard = ROOT / "dev-shard.parquet"
    rows = pq.read_table(shard, columns=[
        "id", "context", "question", "answers", "content_full_audio_path", "question_audio_path",
    ]).to_pylist()
    groups = {}
    for row in rows:
        groups.setdefault(row["context"], []).append(row)
    # Exclude both shard boundaries because another shard may hold more questions.
    eligible = sorted(set(groups) - {rows[0]["context"], rows[-1]["context"]})
    pilot = json.loads(Path("index/nmsqa-feasibility/sample_labels.json").read_text())
    pilot_ids = {row["id"] for row in pilot}
    eligible = [context for context in eligible if not any(
        row["id"] in pilot_ids for row in groups[context]
    )]
    incomplete = [context for context in eligible if any(
        not (row[column] or {}).get("bytes")
        for row in groups[context]
        for column in ("content_full_audio_path", "question_audio_path")
    )]
    incomplete_set = set(incomplete)
    eligible = [context for context in eligible if context not in incomplete_set]
    selection = random.Random(SAMPLE_SEED).sample(eligible, PASSAGE_COUNT)
    media_dir = ROOT / "audio"
    media_dir.mkdir(exist_ok=True)
    labels, videos, question_audio_hashes = [], [], {}
    seen_ids = set()
    for context in sorted(selection):
        group = groups[context]
        audio = group[0]["content_full_audio_path"]["bytes"]
        if not audio or any(row["content_full_audio_path"]["bytes"] != audio for row in group):
            raise ValueError("Selected context lacks identical full audio across question rows")
        digest = hashlib.sha256(audio).hexdigest()
        video_id = "nmsqa-" + digest[:16]
        path = media_dir / f"{video_id}.mp3"
        path.write_bytes(audio)
        duration, has_audio = probe_media(path)
        if not has_audio:
            raise ValueError(f"Missing passage audio: {video_id}")
        decoded_duration = decode_whisper_audio(path).size / 16000
        videos.append(VideoMetadata(video_id=video_id, path=path.name, duration_s=duration,
                                    sha256=digest, dataset="nmsqa", split="dev").model_dump())
        for row in sorted(group, key=lambda item: item["id"]):
            qid = row["id"]
            if qid in seen_ids or not row["question"].strip():
                raise ValueError(f"Invalid or duplicate question: {qid}")
            seen_ids.add(qid)
            answers = row["answers"]
            gold = list(zip(answers["audio_full_answer_start"], answers["audio_full_answer_end"], strict=True))
            if not gold or any(not (0 <= start < end <= min(duration, decoded_duration))
                               for start, end in gold):
                raise ValueError(f"Invalid full-passage answer span: {qid}")
            spoken = row["question_audio_path"]["bytes"]
            question_path = media_dir / f"question-{qid}.mp3"
            question_path.write_bytes(spoken)
            decode_whisper_audio(question_path)
            question_audio_hashes[qid] = hashlib.sha256(spoken).hexdigest()
            labels.append(QueryLabel(qid=qid, video_id=video_id, query=row["question"], answerable=True,
                                     qtype="spoken", gold_windows=gold).model_dump())
        print(video_id, f"{duration:.2f} s", len(group), "questions validated", flush=True)
    if len({video["video_id"] for video in videos}) != PASSAGE_COUNT:
        raise ValueError("Duplicate passage recording")
    write_json(ROOT / "sample.json", dict(
        release=RELEASE, shard=SHARD, shard_sha256=file_sha256(shard), shard_rows=len(rows),
        eligible_passages=len(eligible), incomplete_audio_passages=len(incomplete),
        seed=SAMPLE_SEED, videos=videos, labels=labels,
        question_audio_sha256=question_audio_hashes,
    ))


def transcriber():
    from faster_whisper import BatchedInferencePipeline, WhisperModel
    from huggingface_hub import snapshot_download

    whisper_dir = snapshot_download(WHISPER, revision=WHISPER_REV, local_files_only=True)
    recognizer = BatchedInferencePipeline(
        WhisperModel(whisper_dir, device="cpu", compute_type="int8", cpu_threads=4))

    def recognize(audio):
        return recognizer.transcribe(audio, language="en", batch_size=8, word_timestamps=True)[0]

    return recognize


def indexing_config():
    return dict(device="cpu", compute_type="int8", cpu_threads=4, language="en",
                batch_size=8, word_timestamps=True,
                passage_policy=TIMED_PASSAGE_POLICY.model_dump(mode="json"))


def config_digest(config):
    return hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()


def build_index(path, index_dir, video, recognize, embedder, config_hash):
    import numpy as np

    passages, timeline = index_audio(path, video.duration_s, True, recognize)
    embeddings = (embedder.encode([p.text for p in passages], normalize_embeddings=True)
                  if passages else np.empty((0, MODEL_DIMENSION), dtype=np.float32))
    packages = ("faster-whisper", "ctranslate2", "sentence-transformers", "torch", "numpy")
    meta = IndexMeta(video_id=video.video_id, synthetic=False,
                     models={"whisper": WHISPER, "text_embed": MODEL_ID},
                     revisions={"whisper": WHISPER_REV, "text_embed": QWEN_REV},
                     library_versions={package: version(package) for package in packages},
                     config_hash=config_hash, created_at=datetime.now(timezone.utc).isoformat())
    index_dir.parent.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=index_dir.parent) as staging:
        staged = Path(staging) / "index"
        write_index(staged, video, passages, embeddings, meta, timeline)
        staged.rename(index_dir)


def evaluate():
    from sentence_transformers import SentenceTransformer
    import torch

    torch.set_num_threads(4)
    sample_path = ROOT / "sample.json"
    sample = json.loads(sample_path.read_text(encoding="utf-8"))
    labels = [QueryLabel.model_validate(row) for row in sample["labels"]]
    videos = {row["video_id"]: VideoMetadata.model_validate(row) for row in sample["videos"]}
    config = indexing_config()
    config_hash = config_digest(config)
    settings, fit = FIXTURE_SETTINGS, FIXTURE_STANDARDIZATION
    identity = QwenQueryEncoder(QWEN_REV).identity
    embedder = SentenceTransformer(MODEL_ID, revision=QWEN_REV, device="cpu",
                                   truncate_dim=MODEL_DIMENSION, local_files_only=True)
    embedder.default_prompt_name = None
    recognize = None
    predictions = {}
    for video_id, video in videos.items():
        path = ROOT / "audio" / video.path
        if file_sha256(path) != video.sha256:
            raise ValueError(f"Frozen audio hash mismatch: {video_id}")
        index_dir = ROOT / "indexes" / video_id
        if not (index_dir / "meta.json").is_file():
            print(video_id, f"transcribing {video.duration_s:.2f} s", flush=True)
            if recognize is None:
                recognize = transcriber()
            build_index(path, index_dir, video, recognize, embedder, config_hash)
        index = load_transcript_index(index_dir, video_id, synthetic=False)
        if (index.video != video or index.meta.config_hash != config_hash
                or index.meta.revisions != {"whisper": WHISPER_REV, "text_embed": QWEN_REV}):
            raise ValueError(f"Index provenance mismatch: {video_id}")
        if not index.passages:
            raise ValueError(f"No speech indexed: {video_id}")
        search = TranscriptSearch(index, settings)
        group = [label for label in labels if label.video_id == video_id]
        queries = sorted({label.query for label in group})
        print(video_id, len(index.passages), "passages,", len(queries), "query texts", flush=True)
        vectors = embedder.encode(queries, prompt_name=identity.query_prompt,
                                  batch_size=8, normalize_embeddings=True)
        by_text = dict(zip(queries, vectors, strict=True))

        def encoder(text):
            return by_text[text]

        encoder.identity = identity
        for label in group:
            predictions[video_id, label.qid] = search.search(label.query, encoder, fit)

    baseline = random_baseline(labels, videos)
    b0 = {(row["video_id"], row["qid"]): row["hits"] / B0_N_TRIALS for row in baseline["rows"]}
    rows = []
    for label in labels:
        key = label.video_id, label.qid
        gold = label.gold_windows
        candidates = predictions[key].results
        window = (candidates[0].start_s, candidates[0].end_s) if candidates else None
        upper = 0
        if window:
            width = window[1] - window[0]
            upper = max(min(width, end - start) / max(width, end - start) for start, end in gold)
        rows.append(dict(video_id=key[0], qid=key[1], window=window, b0_trial_rate=b0[key],
                         b1_iou=best_iou_with_gold(window, gold) if window else 0,
                         b1_length_iou_ceiling=upper))
    summary = spoken_comparison(labels, b0, predictions, VideoDraws(labels, B0_BOOTSTRAP_N, B0_BOOTSTRAP_SEED))
    unattainable = sum(row["window"] is not None and row["b1_length_iou_ceiling"] < 0.5 for row in rows)
    report = dict(summary=summary, b1_hits=sum(row["b1_iou"] >= 0.5 for row in rows),
                  b1_length_precludes_hit=unattainable, sample_sha256=file_sha256(sample_path),
                  b1_config=config, b1_settings=settings.model_dump(), b1_fit=fit.model_dump(),
                  revisions={"whisper": WHISPER_REV, "qwen": QWEN_REV},
                  b0=baseline, rows=rows)
    write_json(ROOT / "report.json", report)
    print(json.dumps(summary, indent=2))


def random_baseline(labels, videos, pool=None):
    if pool is None:
        pool = [end - start for label in labels for start, end in label.gold_windows]
    hits, rows = {}, []
    for label in labels:
        key = label.video_id, label.qid
        trials = generate_b0_results([label], videos, pool)[key]
        count = sum(best_iou_with_gold((r.results[0].start_s, r.results[0].end_s),
                                      label.gold_windows) >= 0.5 for r in trials)
        hits[key] = count / B0_N_TRIALS
        rows.append(dict(video_id=key[0], qid=key[1], hits=count))
    draws = VideoDraws(labels, B0_BOOTSTRAP_N, B0_BOOTSTRAP_SEED)
    return dict(trials=B0_N_TRIALS, candidates=B0_N_CANDIDATES, generation_seed=B0_GEN_SEED,
                bootstrap_seed=B0_BOOTSTRAP_SEED, length_pool=pool, rows=rows,
                summary=draws.summarize(hits))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("freeze", "b0", "evaluate"))
    args = parser.parse_args()
    if args.stage == "freeze":
        stage()
    elif args.stage == "b0":
        sample_path = ROOT / "sample.json"
        sample = json.loads(sample_path.read_text(encoding="utf-8"))
        labels = [QueryLabel.model_validate(row) for row in sample["labels"]]
        videos = {row["video_id"]: VideoMetadata.model_validate(row) for row in sample["videos"]}
        report = random_baseline(labels, videos)
        report["sample_sha256"] = file_sha256(sample_path)
        write_json(ROOT / "b0-report.json", report)
        print(json.dumps(report["summary"], indent=2))
    else:
        evaluate()
