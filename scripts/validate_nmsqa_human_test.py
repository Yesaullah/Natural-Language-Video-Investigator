"""Validate and stage the public, human-recorded NMSQA test split."""

import hashlib
import json
import math
from pathlib import Path

from scripts.nmsqa_dev_comparison import write_json
from vi.schema import QueryLabel, VideoMetadata
from vi.transcript_pilot import decode_whisper_audio, file_sha256, probe_media

ROOT = Path("index/nmsqa-human-test")
REVISION = "39b80eb7f5135c0571db23049a2ba4837b41b0cf"
LABEL_REVISION = "f733eed2c8862d0fba8ca78de3a82844c3bf82d4"
LABEL_SHA256 = "b13b7e630ef5b1badbc798c8c5332c56aa02006384c6f250c060179b46895c9e"
AUDIO_COLUMNS = ("content_full_audio_path", "content_segment_audio_path", "question_audio_path")


def rows(path):
    from pyarrow.parquet import ParquetFile

    for batch in ParquetFile(path).iter_batches(batch_size=4):
        yield from batch.to_pylist()


def main():
    reference_path = ROOT / "test.parquet"
    if file_sha256(reference_path) != LABEL_SHA256:
        raise ValueError("Unexpected official test metadata hash")
    official_rows = list(rows(reference_path))
    official = {row["id"]: row for row in official_rows}
    if len(official) != len(official_rows) or len(official) != 171:
        raise ValueError("Unexpected official question keys")
    release = json.loads((ROOT / "gsqa-release.json").read_text(encoding="utf-8"))
    if release["sha"] != REVISION:
        raise ValueError("Unexpected mirror revision")
    shards = [entry for entry in release["siblings"] if entry["rfilename"].endswith(".parquet")]
    if len(shards) != 3:
        raise ValueError("Expected all three test shards")
    source_hashes = {}
    for shard in shards:
        path = ROOT / Path(shard["rfilename"]).name
        digest = file_sha256(path)
        if path.stat().st_size != shard["size"] or digest != shard["lfs"]["sha256"]:
            raise ValueError(f"Mirror download failed integrity checks: {path}")
        source_hashes[path.name] = digest

    audio_dir = ROOT / "audio"
    audio_dir.mkdir(exist_ok=True)
    audio, videos, labels, question_audio, full_recordings = {}, {}, {}, {}, {}
    for name in source_hashes:
        for row in rows(ROOT / name):
            qid = row["id"]
            reference = official.get(qid)
            if reference is None or qid in labels:
                raise ValueError(f"Unexpected or duplicate question: {qid}")
            if any(row[key] != reference[key] for key in ("question", "context", "answers")):
                raise ValueError(f"Mirror metadata differs from the official row: {qid}")
            records = {}
            for column in AUDIO_COLUMNS:
                item = row[column]
                payload = (item or {}).get("bytes")
                if not payload:
                    raise ValueError(f"Missing {column} for {qid}")
                digest = hashlib.sha256(payload).hexdigest()
                if digest not in audio:
                    suffix = ".wav" if payload[8:12] == b"WAVE" else ".audio"
                    path = audio_dir / f"{digest}{suffix}"
                    path.write_bytes(payload)
                    duration, has_audio = probe_media(path)
                    if not has_audio:
                        raise ValueError(f"Missing audio stream: {qid}, {column}")
                    decoded = decode_whisper_audio(path)
                    audio[digest] = dict(path=path.name, duration_s=duration, decoded_s=decoded.size / 16000,
                                         pcm_sha256=hashlib.sha256(decoded).hexdigest())
                records[column] = digest

            digest = records["content_full_audio_path"]
            recording = audio[digest]
            pcm_digest = recording["pcm_sha256"]
            video_id = f"nmsqa-test-{pcm_digest[:16]}"
            if video_id not in videos:
                videos[video_id] = VideoMetadata(video_id=video_id, path=recording["path"],
                                                 duration_s=recording["duration_s"], sha256=digest,
                                                 dataset="nmsqa", split="test").model_dump()
                full_recordings[video_id] = pcm_digest
            if full_recordings[video_id] != pcm_digest:
                raise ValueError(f"Recording identifier collision: {video_id}")
            answer = reference["answers"]
            gold = list(zip(answer["audio_full_answer_start"], answer["audio_full_answer_end"], strict=True))
            limit = min(videos[video_id]["duration_s"], recording["duration_s"], recording["decoded_s"])
            if not gold or any(not (math.isfinite(left) and 0 <= left < right <= limit)
                               for left, right in gold):
                raise ValueError(f"Full-recording reference outside decoded audio: {qid} ({gold}, {limit})")
            labels[qid] = QueryLabel(qid=qid, video_id=video_id, query=reference["question"],
                                     answerable=True, qtype="spoken", gold_windows=gold).model_dump()
            question_audio[qid] = records
        print(f"Validated {name}: {len(labels)} questions cumulative", flush=True)

    if labels.keys() != official.keys():
        raise ValueError("Missing official test questions")
    write_json(ROOT / "sample.json", dict(
        release=REVISION, label_release=LABEL_REVISION, label_sha256=LABEL_SHA256,
        shard_sha256=source_hashes, videos=list(videos.values()), labels=list(labels.values()),
        audio_files=audio, question_audio=question_audio,
    ))
    print(f"Validated {len(labels)} questions across {len(videos)} full recordings")


if __name__ == "__main__":
    main()
