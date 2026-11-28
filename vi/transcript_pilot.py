"""Build and verify the portable transcript index for one engineering pilot."""

import argparse
from collections.abc import Iterable
from contextlib import closing
import hashlib
from itertools import groupby
import json
import math
from pathlib import Path
import sqlite3
import subprocess

import numpy as np

from vi.schema import IndexMeta, TranscriptUnit, VideoMetadata, validate_half_open_interval
from vi.search.dense import QwenQueryEncoder
from vi.search.index import MODEL_ID, WORD_TIMING_POLICY, PassagePolicy, TimedWord, WordTimeline, load_transcript_index
from vi.search.pipeline import TranscriptSearch
from vi.search.settings import SearchSettings, Standardization

VIDEO_ID = "b1-modal-pilot"
INDEX_FILES = ("index.sqlite", "transcript.npy", "meta.json")
PASSAGE_POLICY = PassagePolicy(
    target_span_s=10, stride="every_segment", gap="include_elapsed_gap", tail="retain_short",
    embedded_text="exact_persisted_text", passage_prompt=None, query_prompt="query",
)


TIMED_PASSAGE_POLICY = PASSAGE_POLICY.model_copy(update={"gap": WORD_TIMING_POLICY})


def probe_media(path: Path) -> tuple[float, bool]:
    data = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "stream=codec_type:format=duration",
        "-of", "json", str(path),
    ]))
    streams = {stream["codec_type"] for stream in data["streams"]}
    duration = float(data["format"]["duration"])
    if not math.isfinite(duration) or duration <= 0 or not streams.intersection({"audio", "video"}):
        raise ValueError("Expected a nonempty video or audio file")
    if "audio" not in streams:
        # A readable container header alone does not certify a decodable silent video.
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-abort_on", "empty_output",
                        "-i", str(path), "-map", "0:v:0", "-f", "null", "-"], check=True)
    return duration, "audio" in streams


def decode_whisper_audio(path: Path) -> np.ndarray:
    """Decode mono 16 kHz float PCM for Whisper using the installed FFmpeg."""
    pcm = subprocess.check_output([
        "ffmpeg", "-nostdin", "-v", "error", "-xerror", "-copyts", "-start_at_zero",
        "-i", str(path), "-map", "0:a:0", "-af", "aresample=16000:async=1:first_pts=0",
        "-ac", "1", "-ar", "16000", "-f", "f32le", "pipe:1",
    ])
    samples = np.frombuffer(pcm, dtype="<f4")
    if not samples.size or not np.isfinite(samples).all():
        raise ValueError("FFmpeg did not produce usable audio for Whisper")
    return samples


def build_passages(
    segments: Iterable[tuple[float, float, str]], duration_s: float,
) -> tuple[TranscriptUnit, ...]:
    usable = []
    for start, end, text in segments:
        text = text.strip()
        if not text:
            continue
        validate_half_open_interval(start, end)
        if start >= duration_s:
            continue
        end = min(end, duration_s)
        if usable and (start < usable[-1][0] or end < usable[-1][1]):
            raise ValueError("Whisper segment timestamps must be nondecreasing")
        usable.append((start, end, text))

    passages = []
    for unit_id, (start, _, _) in enumerate(usable):
        pieces = []
        for segment_index in range(unit_id, len(usable)):
            _, end, text = usable[segment_index]
            pieces.append(text)
            if end - start >= PASSAGE_POLICY.target_span_s:
                break
        passages.append(TranscriptUnit(
            unit_id=unit_id, start_s=start, end_s=end, text=" ".join(pieces),
        ))
    return tuple(passages)


def timed_passages(segments, duration_s: float) -> tuple[tuple[TranscriptUnit, ...], WordTimeline]:
    """Keep segment-stride context, splitting at pauses of at least one B1 bin."""
    words = []
    fragments = []  # (first word, stop word, continuous speech block)
    block = 0
    support_end = 0.0
    for segment in segments:
        if not segment.text.strip():
            continue
        if not segment.words:
            raise ValueError("Whisper returned text without word timestamps")
        first = len(words)
        for item in segment.words:
            if not item.word.strip():
                continue
            validate_half_open_interval(item.start, item.end, allow_zero_length=True)
            if item.start >= duration_s:
                continue
            if words and item.start < words[-1].start_s:
                raise ValueError("Whisper word timestamps must be ordered")
            if words and item.start - support_end >= 1:
                if first < len(words):
                    fragments.append((first, len(words), block))
                block += 1
                first = len(words)
            words.append(TimedWord(item.start, min(item.end, duration_s), item.word))
            support_end = max(support_end, words[-1].end_s)
        if first < len(words):
            fragments.append((first, len(words), block))

    aligned_words, aligned_fragments = [], []
    for block, group in groupby(fragments, key=lambda fragment: fragment[2]):
        pieces = list(group)
        timed = [(first, stop) for first, stop, _ in pieces
                 if any(w.end_s > w.start_s for w in words[first:stop])]
        if not timed:
            continue
        # Keep unaligned words as context if their speech block has usable timing.
        start, end = pieces[0][0], pieces[-1][1]
        offset = len(aligned_words) - start
        aligned_words.extend(words[start:end])
        boundaries = [start, *(first for first, _ in timed[1:]), end]
        aligned_fragments.extend((first + offset, stop + offset, block)
                                 for first, stop in zip(boundaries, boundaries[1:]))
    words, fragments = aligned_words, aligned_fragments

    passages, ranges = [], []
    for i, (first, stop, block) in enumerate(fragments):
        start = words[first].start_s
        end = max(w.end_s for w in words[first:stop])
        j = i + 1
        while end - start < TIMED_PASSAGE_POLICY.target_span_s and j < len(fragments):
            next_first, next_stop, next_block = fragments[j]
            if next_block != block:
                break
            stop = next_stop
            end = max(end, max(w.end_s for w in words[next_first:stop]))
            j += 1
        passages.append(TranscriptUnit(unit_id=len(passages), start_s=start, end_s=end,
                                       text="".join(w.text for w in words[first:stop]).strip()))
        ranges.append((first, stop))
    return tuple(passages), WordTimeline(tuple(words), tuple(ranges), "speech" if passages else "no_speech")


def index_audio(source: Path, duration_s: float, has_audio: bool, recognize):
    """Align decoded samples before recognition and distinguish missing audio from empty ASR."""
    if not has_audio:
        return (), WordTimeline((), (), "no_audio")
    audio = decode_whisper_audio(source)
    if not np.any(audio):
        return (), WordTimeline((), (), "no_speech")
    return timed_passages(recognize(audio), duration_s)


def file_sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_index(
    directory: Path, video: VideoMetadata, passages: tuple[TranscriptUnit, ...],
    embeddings: np.ndarray, meta: IndexMeta, timeline: WordTimeline | None = None,
) -> None:
    """Write a new private staging directory and reopen it with the B1 reader."""
    directory.mkdir()
    db_path = directory / "index.sqlite"
    array_path = directory / "transcript.npy"
    with closing(sqlite3.connect(db_path)) as conn, conn:
        conn.executescript("""
            CREATE TABLE video (
                video_id TEXT PRIMARY KEY, path TEXT NOT NULL, duration_s REAL NOT NULL,
                sha256 TEXT NOT NULL, dataset TEXT NOT NULL, split TEXT NOT NULL
            );
            CREATE TABLE transcript_units (
                unit_id INTEGER PRIMARY KEY, start_s REAL NOT NULL, end_s REAL NOT NULL,
                text TEXT NOT NULL
            );
        """)
        conn.execute(
            "INSERT INTO video VALUES (:video_id, :path, :duration_s, :sha256, :dataset, :split)",
            video.model_dump(),
        )
        conn.executemany(
            "INSERT INTO transcript_units VALUES (:unit_id, :start_s, :end_s, :text)",
            (passage.model_dump() for passage in passages),
        )
        if timeline is not None:
            conn.execute("CREATE TABLE transcript_words (word_id INTEGER PRIMARY KEY, "
                         "start_s REAL NOT NULL, end_s REAL NOT NULL, text TEXT NOT NULL)")
            conn.executemany("INSERT INTO transcript_words VALUES (?, ?, ?, ?)",
                             ((i, w.start_s, w.end_s, w.text) for i, w in enumerate(timeline.words)))
            conn.execute("ALTER TABLE transcript_units ADD COLUMN first_word INTEGER")
            conn.execute("ALTER TABLE transcript_units ADD COLUMN stop_word INTEGER")
            conn.executemany("UPDATE transcript_units SET first_word=?, stop_word=? WHERE unit_id=?",
                             ((first, stop, p.unit_id) for p, (first, stop)
                              in zip(passages, timeline.ranges, strict=True)))
    np.save(array_path, embeddings, allow_pickle=False)
    payload = {
        **meta.model_dump(mode="json"),
        "transcript_passage_policy": (TIMED_PASSAGE_POLICY if timeline else PASSAGE_POLICY).model_dump(mode="json"),
        **({"transcript_status": timeline.status} if timeline else {}),
        "transcript_file_sha256": {
            path.name: file_sha256(path) for path in (db_path, array_path)
        },
    }
    (directory / "meta.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    load_transcript_index(directory, video.video_id, synthetic=False)


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify a downloaded Modal B1 pilot index.")
    parser.add_argument("--index-dir", type=Path, required=True)
    parser.add_argument("--query", action="append", required=True, help="Repeat for the paraphrase.")
    parser.add_argument("--expected-window", type=float, nargs=2, required=True, metavar=("START", "END"))
    parser.add_argument("--download-model", action="store_true", help="Cache the exact recorded Qwen revision.")
    args = parser.parse_args()
    try:
        index = load_transcript_index(args.index_dir, VIDEO_ID, synthetic=False)
        start, end = args.expected_window
        validate_half_open_interval(start, end, index.video.duration_s)
        if any(not query.strip() for query in args.query):
            raise ValueError("Each query must contain non-whitespace text")
        revision = index.meta.revisions["text_embed"]
        if args.download_model and index.passages:
            from huggingface_hub import snapshot_download

            snapshot_download(MODEL_ID, revision=revision)

        encoder = QwenQueryEncoder(revision)
        search = TranscriptSearch(index, SearchSettings(dense_weight=0.5))
        # Identity scaling is for this pilot only. No dev statistics are fitted here.
        standardization = Standardization(mean=0.0, sd=1.0, covered_bins=0)
        checks = []
        for query in args.query:
            result = search.search(query, encoder, standardization)
            overlapping = [
                rank for rank, candidate in enumerate(result.results, start=1)
                if max(start, candidate.start_s) < min(end, candidate.end_s)
                and candidate.evidence.transcript
            ]
            checks.append({
                "query": query,
                "first_overlapping_rank": overlapping[0] if overlapping else None,
                "search": result.model_dump(mode="json"),
            })
    except (ImportError, OSError, RuntimeError, ValueError) as exc:
        parser.exit(2, f"Pilot verification failed: {exc}\n")

    passed = all(check["first_overlapping_rank"] is not None for check in checks)
    print(json.dumps({
        "passed": passed, "video_id": VIDEO_ID, "duration_s": index.video.duration_s,
        "passages": len(index.passages), "qwen_revision": revision,
        "dense_weight": search.settings.dense_weight, "standardization": "pilot_identity",
        "transcript_status": index.timeline.status if index.timeline else None,
        "expected_window": [start, end], "checks": checks,
    }, indent=2, allow_nan=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
