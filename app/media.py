"""Timestamps, read-only frame lookup and a Range-capable file responder."""
from __future__ import annotations

import math
import re
import sqlite3
import threading
from bisect import bisect_left
from pathlib import Path

from starlette.responses import Response, StreamingResponse

ROOT = Path(__file__).resolve().parent.parent
CHUNK = 64 * 1024
JPEG_SUFFIXES = {".jpg", ".jpeg"}


def format_timestamp(seconds: float) -> str:
    """m:ss, or h:mm:ss from one hour; whole seconds are floored."""
    if not isinstance(seconds, (int, float)) or not math.isfinite(seconds) or seconds < 0:
        raise ValueError(f"invalid timestamp: {seconds!r}")
    total = int(math.floor(seconds))
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"


def _resolve(path) -> Path:
    path = Path(path)
    return path if path.is_absolute() else ROOT / path


class FrameStore:
    """Frame tables of each catalog video's B2 index, read once and read-only."""

    def __init__(self, catalog):
        videos = catalog["videos"] if isinstance(catalog, dict) else catalog
        self._dirs: dict[str, Path] = {}
        for entry in videos:
            b2 = (entry.get("indexes") or {}).get("B2")
            if b2:
                self._dirs[entry["id"]] = _resolve(b2["path"])
        self._cache: dict[str, tuple[Path, dict[int, tuple[float, str]], list[float], list[int]]] = {}
        self._lock = threading.Lock()

    def register(self, entry) -> None:
        """Add one more video's frame table (an upload)."""
        b2 = (entry.get("indexes") or {}).get("B2")
        if b2:
            with self._lock:
                self._dirs[entry["id"]] = _resolve(b2["path"])
                self._cache.pop(entry["id"], None)

    def has_frames(self, video_id: str) -> bool:
        return bool(self._table(video_id)[1]) if video_id in self._dirs else False

    def _table(self, video_id: str):
        if video_id not in self._dirs:
            raise KeyError(video_id)
        with self._lock:
            if video_id not in self._cache:
                base = self._dirs[video_id]
                uri = (base / "index.sqlite").as_uri() + "?mode=ro"
                con = sqlite3.connect(uri, uri=True)
                try:
                    rows = con.execute("SELECT frame_id, t_s, jpg_path FROM frames ORDER BY t_s, frame_id").fetchall()
                finally:
                    con.close()
                frames = {int(f): (float(t), str(p)) for f, t, p in rows}
                ordered = sorted(frames.items(), key=lambda kv: (kv[1][0], kv[0]))
                self._cache[video_id] = (base, frames, [kv[1][0] for kv in ordered], [kv[0] for kv in ordered])
            return self._cache[video_id]

    def frame_time(self, video_id: str, frame_id: int) -> float:
        frames = self._table(video_id)[1]
        if frame_id not in frames:
            raise KeyError(frame_id)
        return frames[frame_id][0]

    def frame_file(self, video_id: str, frame_id: int) -> Path:
        base, frames, _, _ = self._table(video_id)
        if frame_id not in frames:
            raise KeyError(frame_id)
        rel = frames[frame_id][1]
        base_resolved = base.resolve()
        path = (base_resolved / rel).resolve()
        if not path.is_relative_to(base_resolved) or path.suffix.lower() not in JPEG_SUFFIXES:
            raise KeyError(frame_id)
        if not path.is_file():
            raise KeyError(frame_id)
        return path

    def nearest_frame(self, video_id: str, t: float) -> tuple[int, float]:
        _, frames, times, ids = self._table(video_id)
        if not times:
            raise KeyError(video_id)
        pos = bisect_left(times, t)
        options = [i for i in (pos - 1, pos) if 0 <= i < len(times)]
        best = min(options, key=lambda i: (abs(times[i] - t), times[i]))
        return ids[best], times[best]

    def middle_frame(self, video_id: str) -> tuple[int, float]:
        _, frames, times, ids = self._table(video_id)
        if not times:
            raise KeyError(video_id)
        return ids[len(ids) // 2], times[len(ids) // 2]


_RANGE = re.compile(r"^bytes=(\d*)-(\d*)$")


def parse_range(header: str | None, size: int):
    """Return None (serve the whole file), "unsatisfiable" or an inclusive (first, last).

    Only a single byte range is honoured; anything malformed or multi-range is ignored
    (RFC 7233 allows servers to ignore a Range header).
    """
    if not header:
        return None
    m = _RANGE.match(header.strip())
    if not m:
        return None
    a, b = m.groups()
    if a == "" and b == "":
        return None
    if a == "":
        n = int(b)
        if n == 0 or size == 0:
            return "unsatisfiable"
        return max(0, size - n), size - 1
    first = int(a)
    if first >= size:
        return "unsatisfiable"
    last = size - 1 if b == "" else min(int(b), size - 1)
    if last < first:
        return None
    return first, last


def _iter_file(path: Path, first: int, length: int):
    with open(path, "rb") as handle:
        handle.seek(first)
        remaining = length
        while remaining > 0:
            chunk = handle.read(min(CHUNK, remaining))
            if not chunk:
                break
            remaining -= len(chunk)
            yield chunk


def range_response(path, request, media_type: str = "video/mp4") -> Response:
    path = Path(path)
    size = path.stat().st_size
    head = request.method == "HEAD"
    base = {"Accept-Ranges": "bytes"}
    rng = parse_range(request.headers.get("range"), size)
    if rng == "unsatisfiable":
        return Response(status_code=416, headers={**base, "Content-Range": f"bytes */{size}"})
    if rng is None:
        status, first, last = 200, 0, size - 1
        headers = dict(base)
    else:
        status = 206
        first, last = rng
        headers = {**base, "Content-Range": f"bytes {first}-{last}/{size}"}
    length = max(0, last - first + 1) if size else 0
    headers["Content-Length"] = str(length)
    if head:
        return Response(status_code=status, headers=headers, media_type=media_type)
    return StreamingResponse(_iter_file(path, first, length), status_code=status,
                             headers=headers, media_type=media_type)
