"""Read frame artifacts without loading the other modalities."""

from contextlib import closing
from dataclasses import dataclass
import json
from pathlib import Path
import sqlite3

import numpy as np

from vi.schema import FrameRecord, IndexMeta, VideoMetadata
from vi.search.index import UNIT_NORM_ATOL, _file_hash
from vi.search.visual_provenance import VisualConfig, check_real_artifacts, check_real_metadata, check_real_video


@dataclass(frozen=True)
class FrameIndex:
    directory: Path
    video: VideoMetadata
    frames: tuple[FrameRecord, ...]
    embeddings: np.ndarray
    meta: IndexMeta
    file_hashes: dict[str, str]


def load_frame_index(
    directory: Path, video_id: str, *, config: VisualConfig | None = None,
    expected: VideoMetadata | None = None, allow_reserved: bool = False,
) -> FrameIndex:
    """Validate frame IDs as vector row offsets and confine evidence to the index."""
    directory = directory.resolve()
    paths = {name: directory / name for name in ("index.sqlite", "frames.npy", "meta.json")}
    for path in paths.values():
        if not path.is_file():
            raise FileNotFoundError(f"Missing frame index artifact: {path}")
    try:
        raw = json.loads(paths["meta.json"].read_text(encoding="utf-8"))
        meta = IndexMeta.model_validate(raw)
        if raw.get("synthetic") is not (config is None) or meta.video_id != video_id:
            raise ValueError("Frame metadata mode or video identity mismatch")
        for field in (meta.models.get("siglip"), meta.revisions.get("siglip"), raw.get("config_hash")):
            if not isinstance(field, str) or not field.strip():
                raise ValueError("Missing frame encoder or index config provenance")
        dimension = (raw["synthetic_dimension"] if config is None
                     else check_real_metadata(raw, meta, config))
        if type(dimension) is not int or dimension <= 0:
            raise ValueError("Invalid frame embedding dimension in metadata")

        uri = paths["index.sqlite"].as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True)) as conn:
            conn.execute("BEGIN")
            videos = conn.execute(
                "SELECT video_id, path, duration_s, sha256, dataset, split FROM video"
            ).fetchmany(2)
            if len(videos) != 1:
                raise ValueError("Expected exactly one SQLite video record")
            video = VideoMetadata(**dict(zip(VideoMetadata.model_fields, videos[0], strict=True)))
            if video.video_id != video_id or (config is None and
                    (video.dataset, video.split) != ("synthetic", "synthetic")):
                raise ValueError("SQLite frame index identity, dataset or split mismatch")
            if config is not None:
                check_real_video(raw, video, expected, allow_reserved=allow_reserved)
            frames = []
            for position, (frame_id, t_s, jpg_path) in enumerate(conn.execute(
                "SELECT frame_id, t_s, jpg_path FROM frames ORDER BY frame_id"
            )):
                if type(frame_id) is not int or frame_id != position:
                    raise ValueError("Frame IDs must be contiguous and zero-based")
                if type(t_s) not in (int, float):
                    raise ValueError(f"Invalid timestamp for frame {frame_id}")
                frame = FrameRecord(frame_id=frame_id, t_s=t_s, jpg_path=jpg_path)
                # An end-of-video sample cannot belong to an in-bounds half-open window.
                if frame.t_s >= video.duration_s:
                    raise ValueError(f"Frame {frame_id} timestamp must precede video end")
                relative_path = Path(frame.jpg_path)
                evidence = (directory / relative_path).resolve()
                if relative_path.anchor or not evidence.is_relative_to(directory):
                    raise ValueError(f"Frame {frame_id} evidence must resolve inside the index")
                if relative_path.suffix.lower() not in {".jpg", ".jpeg"} or not evidence.is_file():
                    raise ValueError(f"Missing or invalid JPEG evidence for frame {frame_id}: {evidence}")
                frames.append(frame)

        vectors = np.load(paths["frames.npy"], allow_pickle=False)
        if not isinstance(vectors, np.ndarray):
            vectors.close()
            raise ValueError("frames.npy is not a NumPy array")
        if vectors.dtype != np.dtype("float32") or vectors.shape != (len(frames), dimension):
            raise ValueError("Frame embeddings must be float32 with shape (frame count, dimension)")
        if not np.isfinite(vectors).all() or not np.allclose(
            np.linalg.norm(vectors.astype(np.float64), axis=1), 1, rtol=0, atol=UNIT_NORM_ATOL,
        ):
            raise ValueError("Frame embeddings must be finite and L2-normalized")
        vectors.setflags(write=False)
        file_hashes = {name: _file_hash(path) for name, path in paths.items()}
        if config is not None:
            if not frames or [f.t_s for f in frames] != sorted({f.t_s for f in frames}):
                raise ValueError("Real frame timestamps must be strictly increasing and nonempty")
            check_real_artifacts(raw, {
                **{name: file_hashes[name] for name in ("index.sqlite", "frames.npy")},
                **{frame.jpg_path: _file_hash(directory / frame.jpg_path) for frame in frames},
            })
    except (ValueError, KeyError, TypeError, OSError, EOFError, RuntimeError, sqlite3.Error) as exc:
        raise ValueError(f"Invalid frame index at {directory}: {exc}") from exc
    return FrameIndex(directory, video, tuple(frames), vectors, meta, file_hashes)
