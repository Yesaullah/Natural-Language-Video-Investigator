"""Read caption intervals and their row-aligned embeddings."""

from contextlib import closing
from dataclasses import dataclass
import json
from pathlib import Path
import sqlite3
from zipfile import BadZipFile

import numpy as np

from vi.schema import CaptionUnit, IndexMeta, VideoMetadata, validate_duration
from vi.search.index import UNIT_NORM_ATOL, _file_hash
from vi.search.visual_provenance import VisualConfig, check_real_artifacts, check_real_metadata, check_real_video


@dataclass(frozen=True)
class CaptionIndex:
    video: VideoMetadata
    captions: tuple[CaptionUnit, ...]
    embeddings: np.ndarray
    meta: IndexMeta
    file_hashes: dict[str, str]


def load_caption_index(
    directory: Path, video_id: str, *, config: VisualConfig | None = None,
    expected: VideoMetadata | None = None,
) -> CaptionIndex:
    """Read only the SQLite video and caption records, metadata, and caption vectors."""
    paths = {name: directory / name for name in ("index.sqlite", "captions.npy", "meta.json")}
    for path in paths.values():
        if not path.is_file():
            raise FileNotFoundError(f"Missing caption index artifact: {path}")
    try:
        raw = json.loads(paths["meta.json"].read_text(encoding="utf-8"))
        meta = IndexMeta.model_validate(raw)
        if raw.get("synthetic") is not (config is None) or meta.video_id != video_id:
            raise ValueError("Caption metadata mode or video identity mismatch")
        for model in ("caption", "text_embed"):
            if not (meta.models.get(model, "").strip() and meta.revisions.get(model, "").strip()):
                raise ValueError(f"Missing caption index encoder provenance for {model}")
        if "config_hash" not in raw or not meta.config_hash.strip():
            raise ValueError("Missing caption index config provenance")
        dimension = (raw["synthetic_dimension"] if config is None
                     else check_real_metadata(raw, meta, config))
        if type(dimension) is not int or dimension <= 0:
            raise ValueError("Invalid caption embedding dimension in metadata")

        uri = paths["index.sqlite"].resolve().as_uri() + "?mode=ro"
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
                raise ValueError("SQLite caption index identity, dataset or split mismatch")
            if config is not None:
                check_real_video(raw, video, expected)
            captions = []
            rows = conn.execute("SELECT unit_id, start_s, end_s, text FROM caption_units ORDER BY unit_id")
            for position, (unit_id, start, end, content) in enumerate(rows):
                if type(unit_id) is not int or unit_id != position:
                    raise ValueError("Caption unit IDs must be contiguous and zero-based")
                if type(start) not in (int, float) or type(end) not in (int, float):
                    raise ValueError(f"Invalid timestamps for caption unit {unit_id}")
                if not isinstance(content, str) or not content.strip():
                    raise ValueError(f"Missing usable text for caption unit {unit_id}")
                unit = CaptionUnit(unit_id=unit_id, start_s=start, end_s=end, text=content)
                validate_duration(unit, video)
                captions.append(unit)

        vectors = np.load(paths["captions.npy"], allow_pickle=False)
        if not isinstance(vectors, np.ndarray):
            vectors.close()
            raise ValueError("captions.npy is not a NumPy array")
        if vectors.dtype != np.dtype("float32") or vectors.shape != (len(captions), dimension):
            raise ValueError("Caption embeddings must be float32 with shape (caption count, dimension)")
        if not np.isfinite(vectors).all() or not np.allclose(
            np.linalg.norm(vectors.astype(np.float64), axis=1), 1, rtol=0, atol=UNIT_NORM_ATOL,
        ):
            raise ValueError("Caption embeddings must be finite and L2-normalized")
        vectors.setflags(write=False)
        file_hashes = {name: _file_hash(path) for name, path in paths.items()}
        if config is not None:
            check_real_artifacts(raw, {name: file_hashes[name] for name in ("index.sqlite", "captions.npy")})
            if not captions:
                raise ValueError("Real caption index must cover at least one interval")
            for unit, item in zip(captions, raw["caption_windows"], strict=True):
                if (unit.start_s, unit.end_s, unit.text) != (item["start_s"], item["end_s"], item["text"]):
                    raise ValueError("Generated caption audit does not align with the SQLite rows")
                times = item["sample_times_s"]
                if not times or times != sorted(set(times)) or any(not unit.start_s <= t < unit.end_s for t in times):
                    raise ValueError("Generated caption frames fall outside their recorded interval")
    except (ValueError, KeyError, TypeError, OSError, EOFError, BadZipFile, sqlite3.Error) as exc:
        raise ValueError(f"Invalid caption index at {directory}: {exc}") from exc
    return CaptionIndex(video, tuple(captions), vectors, meta, file_hashes)
