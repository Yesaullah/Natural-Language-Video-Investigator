"""Freeze the Charades-STA dev slice from released annotations and original media."""

import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
from time import perf_counter
from urllib.request import Request, urlopen
from zipfile import ZipFile

from scripts.sample_cs_slice import run_charades_sampling
from vi.eval.run_eval import _write_report
from vi.schema import QueryLabel, SplitManifest, VideoMetadata, validate_duration
from vi.search.index import _file_hash

ROOT = Path("index/charades-sta-dev")
ARCHIVE = "https://ai2-public-datasets.s3-us-west-2.amazonaws.com/charades/Charades_v1_480.zip"
ARCHIVE_SIZE = 16339546533
ARCHIVE_ETAG = '"d37c91565b08ce1f432a46e11351751e-1948"'
ARCHIVE_VERSION = "2I0cX8bvsoqLbtsk6mi6Wrb0d0uV1H8E"
ARCHIVE_SHA256 = "6e8325ffe5d9247dc89cdb507f552927836b24c8565b691dee22e3828a8a73c7"


class ArchiveRanges:
    """Seekable view of the versioned ZIP for extracting just the dev members."""

    def __init__(self):
        self.position = 0
        self.buffer_start = 0
        self.buffer = b""

    def tell(self):
        return self.position

    def seek(self, offset, whence=0):
        self.position = (0, self.position, ARCHIVE_SIZE)[whence] + offset
        if self.position < 0:
            raise ValueError("ZIP seek before start")
        return self.position

    def seekable(self):
        return True

    def read(self, count=-1):
        start = self.position
        end = min(ARCHIVE_SIZE, start + count) if count >= 0 else ARCHIVE_SIZE
        if start >= end:
            return b""
        offset = start - self.buffer_start
        if offset >= 0 and offset + end - start <= len(self.buffer):
            self.position = end
            return self.buffer[offset:offset + end - start]
        request = Request(
            f"{ARCHIVE}?versionId={ARCHIVE_VERSION}",
            headers={"Range": f"bytes={start}-{end - 1}", "If-Match": ARCHIVE_ETAG},
        )
        for attempt in range(3):
            try:
                with urlopen(request, timeout=35) as response:
                    if (response.status != 206 or response.headers.get("Content-Range")
                            != f"bytes {start}-{end - 1}/{ARCHIVE_SIZE}"):
                        raise ValueError("Charades server did not return the requested pinned ZIP range")
                    data = response.read()
                if len(data) != end - start:
                    raise OSError("Short ZIP range")
                self.position = end
                return data
            except OSError:
                if attempt == 2:
                    raise

    def prefetch(self, start, stop):
        self.seek(start)
        self.buffer = self.read(stop - start)
        self.buffer_start = start


def membership(root, train, test_ids):
    target = root / "manifest.json"
    repeat = root / "manifest-repeat.json"
    digest = run_charades_sampling(train, test_ids, target, 20261114)
    if run_charades_sampling(train, test_ids, repeat, 20261114) != digest:
        raise ValueError("Manifest rerun differs")
    manifest = SplitManifest.model_validate_json(target.read_bytes())
    ids = sorted(record.video_id for record in manifest.records if record.split == "dev")
    if any(not re.fullmatch(r"[A-Z0-9]{5}", video) for video in ids):
        raise ValueError("Unexpected Charades video ID")
    _write_report(root / "smoke-members.json", {"manifest_sha256": digest, "video_ids": ids[:2]})
    return ids


def extract_media(root, ids, archive_path):
    directory = root / "media"
    directory.mkdir(parents=True, exist_ok=True)
    if archive_path is not None and _file_hash(archive_path) != ARCHIVE_SHA256:
        raise ValueError("Local Charades archive SHA-256 differs from the published checksum")
    ranges = None if archive_path else ArchiveRanges()
    with ZipFile(archive_path or ranges) as archive:
        members = {Path(info.filename).stem: info for info in archive.infolist()
                   if Path(info.filename).suffix.lower() == ".mp4"}
        for video_id in ids:
            member = members[video_id]
            target = directory / f"{video_id}.mp4"
            if target.exists() and target.stat().st_size == member.file_size:
                from zlib import crc32

                if crc32(target.read_bytes()) == member.CRC:
                    continue
            staged = target.with_suffix(".part")
            if ranges:
                ranges.prefetch(member.header_offset,
                                member.header_offset + member.compress_size + 512)
            with archive.open(member) as source, staged.open("wb") as dest:
                shutil.copyfileobj(source, dest)
            staged.replace(target)


def freeze(root, ids, train, test_ids, sources):
    started = perf_counter()
    videos = {}
    for vid in ids:
        media = root / "media" / f"{vid}.mp4"
        probe = json.loads(subprocess.check_output([
            "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
            "format=duration:stream=width,height,start_time,duration", "-of", "json", str(media),
        ]))
        if not probe.get("streams"):
            raise ValueError(f"{vid} has no video stream")
        subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", str(media),
                        "-map", "0:v:0", "-f", "null", "-"], check=True)
        videos[vid] = VideoMetadata(video_id=vid, path=media.as_posix(),
                                    duration_s=float(probe["format"]["duration"]),
                                    sha256=_file_hash(media), dataset="charades-sta", split="dev")
    labels = []
    errors = []
    corrections = []
    for row_number, line in enumerate(train.read_text(encoding="utf-8-sig").splitlines(), 1):
        vid = line.split(maxsplit=1)[0] if line.strip() else ""
        if vid not in videos:
            continue
        try:
            fields, sentence = line.split("##", 1)
            _, start, end = fields.split()
            lo, hi = float(start), float(end)
            duration = videos[vid].duration_s
            # Retain partially playable release intervals on the original media clock.
            if 0 <= lo < duration < hi:
                corrections.append({"video_id": vid, "row": row_number, "reason": "clip_to_media_end",
                                    "start": lo, "released_end": hi, "end": duration})
                hi = duration
            label = QueryLabel(video_id=vid, qid=f"sta-{row_number:05d}", query=sentence.strip(),
                               answerable=True, qtype="temporal", gold_windows=[(lo, hi)])
            validate_duration(label, videos[vid])
            labels.append(label)
        except ValueError as exc:
            errors.append({"video_id": vid, "row": row_number, "error": str(exc)})
    _write_report(root / "annotation-audit.json", {"errors": errors, "corrections": corrections})
    if errors or {label.video_id for label in labels} != set(ids):
        raise ValueError("Dev annotation validation failed, see annotation-audit.json")
    for vid, video in videos.items():
        directory = root / "indexes" / vid
        directory.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(directory / "index.sqlite")) as conn, conn:
            conn.execute("""CREATE TABLE IF NOT EXISTS video (
                video_id TEXT PRIMARY KEY, path TEXT NOT NULL, duration_s REAL NOT NULL,
                sha256 TEXT NOT NULL, dataset TEXT NOT NULL, split TEXT NOT NULL)""")
            rows = conn.execute("SELECT * FROM video").fetchall()
            values = tuple(video.model_dump().values())
            if not rows:
                conn.execute("INSERT INTO video VALUES (?, ?, ?, ?, ?, ?)", values)
            elif rows != [values]:
                raise ValueError(f"Existing video metadata differs for {vid}; use a new index root")
    label_file = root / "queries_dev.jsonl"
    content = "".join(q.model_dump_json() + "\n" for q in sorted(labels, key=lambda q: (q.video_id, q.qid)))
    label_file.write_bytes(content.encode("utf-8"))
    _write_report(root / "inputs.json", {
        "sources": sources,
        "train_sha256": _file_hash(train), "test_ids_sha256": _file_hash(test_ids),
        "archive": {"url": ARCHIVE, "version": ARCHIVE_VERSION, "etag": ARCHIVE_ETAG,
                    "published_sha256": ARCHIVE_SHA256},
        "manifest_sha256": _file_hash(root / "manifest.json"),
        "labels_sha256": hashlib.sha256(content.encode("utf-8")).hexdigest(),
        "query_count": len(labels), "videos": {key: video.model_dump() for key, video in videos.items()},
        "validate_seconds": perf_counter() - started,
    })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--train", type=Path, required=True)
    parser.add_argument("--test-ids", type=Path, required=True)
    parser.add_argument("--sources", type=Path, required=True, help="JSON with annotation URLs and release revisions")
    parser.add_argument("--archive", type=Path, help="Optional complete original Charades 480p ZIP")
    parser.add_argument("--membership-only", action="store_true")
    args = parser.parse_args()
    ids = membership(args.root, args.train, args.test_ids)
    if not args.membership_only:
        extract_media(args.root, ids, args.archive)
        freeze(args.root, ids, args.train, args.test_ids, json.loads(args.sources.read_bytes()))


if __name__ == "__main__":
    main()
