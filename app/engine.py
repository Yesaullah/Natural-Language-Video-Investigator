"""Demo search engine: catalog + fits in, ReleaseSearch out. Reads no evaluation data."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("HF_HOME", str(ROOT / "index" / "pilot-model-cache"))
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

from dataclasses import dataclass, field  # noqa: E402
from functools import lru_cache  # noqa: E402
import json  # noqa: E402
import threading  # noqa: E402
import time  # noqa: E402
from tempfile import TemporaryDirectory  # noqa: E402

import numpy as np  # noqa: E402

from app.variants import UnknownVariant, get_variant, run_search  # noqa: E402,F401
from vi.schema import SearchResult, VideoMetadata  # noqa: E402
from vi.search.caption_index import load_caption_index  # noqa: E402
from vi.search.dense import QwenQueryEncoder  # noqa: E402
from vi.search.frame_index import load_frame_index  # noqa: E402
from vi.search.frame_search import FrameSearch  # noqa: E402
from vi.search.index import MODEL_DIMENSION, UNIT_NORM_ATOL, load_transcript_index  # noqa: E402
from vi.search.pipeline import TranscriptSearch  # noqa: E402
from vi.search.release import ReleaseSearch  # noqa: E402
from vi.search.settings import SearchSettings, Standardization  # noqa: E402
from vi.search.visual_provenance import VisualConfig, digest  # noqa: E402
from vi.transcript_pilot import file_sha256  # noqa: E402

CATALOG = ROOT / "app" / "catalog.json"
FITS = ROOT / "app" / "fits.json"
FROZEN_VECTORS = ROOT / "index" / "team-final-dev" / "sentence-vectors"
APP_VECTORS = ROOT / "app" / "cache" / "sentence-vectors"
MAX_QUERY_CHARS = 500
WARM_STEPS = ("Loading text model", "Loading frame model", "Opening videos",
              "Preparing speech index", "Warm-up query")


class UnknownVideo(KeyError):
    """Raised when a video id is not in the catalog allow-list."""


def require(condition, message):
    if not condition:
        raise ValueError(message)


def resolve(path):
    path = Path(path)
    return path if path.is_absolute() else ROOT / path


QUERY_CACHE_SIZE = 1024  # query text comes from requests, so both caches stay bounded


def read_json(path):
    return json.loads(Path(path).read_bytes())


class SpeechEncoder(QwenQueryEncoder):
    def load(self):
        if self._model is None:
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(
                self.identity.model, revision=self.identity.revision, local_files_only=True,
                truncate_dim=self.identity.dimension, device="cpu",
            )
            self._model.default_prompt_name = None
        return self._model

    @lru_cache(maxsize=QUERY_CACHE_SIZE)
    def __call__(self, text):
        return self.load().encode(text, prompt_name=self.identity.query_prompt, normalize_embeddings=True)

    def corpus(self, texts):
        return self.load().encode(texts, normalize_embeddings=True, batch_size=8).astype(np.float32)


class Encoders:
    """Lazily built encoders shared by every video."""

    def __init__(self, fits, *, frozen_vectors=FROZEN_VECTORS, app_vectors=APP_VECTORS):
        import torch

        torch.set_num_threads(4)
        self.fits = fits
        self.frame_config = VisualConfig.model_validate(fits["frame_population_config"])
        self.frozen_vectors = Path(frozen_vectors)
        self.app_vectors = Path(app_vectors)
        self.speech = SpeechEncoder(fits["encoders"]["text_embed"])
        self._frame = None
        self._lock = threading.Lock()
        self.frame_query = lru_cache(maxsize=QUERY_CACHE_SIZE)(self._frame_query)

    def load_speech(self):
        return self.speech.load()

    @property
    def frame(self):
        if self._frame is None:
            with self._lock:
                if self._frame is None:
                    from vi.search.visual_models import SiglipEncoder

                    model = SiglipEncoder(self.frame_config, query=True)
                    frozen = [self.fits["logit_scale"], self.fits["logit_bias"]]
                    require(np.allclose([model.scale, model.bias], frozen, atol=1e-6, rtol=1e-6),
                            "Frame query model logit mismatch")
                    self._frame = model
        return self._frame

    def load_frame(self):
        return self.frame

    def _frame_query(self, text):
        return self.frame.texts([text])[0]

    def sentence_vectors(self, index, texts):
        key = digest({"index": index.file_hashes, "video_sha256": index.video.sha256,
                      "segment_policy": "timed-sentences-v1", "texts": texts,
                      "model": vars(self.speech.identity), "corpus_prompt": None})
        name = f"{key}.npy"
        path = next((d / name for d in (self.frozen_vectors, self.app_vectors) if (d / name).exists()),
                    self.app_vectors / name)
        existed = path.exists()
        vectors = np.load(path, allow_pickle=False) if existed else self.speech.corpus(texts)
        require(vectors.dtype == np.float32 and vectors.shape == (len(texts), MODEL_DIMENSION)
                and np.isfinite(vectors).all()
                and np.allclose(np.linalg.norm(vectors.astype(np.float64), axis=1), 1,
                                rtol=0, atol=UNIT_NORM_ATOL),
                f"Invalid sentence vectors {path}")
        if not existed:
            path.parent.mkdir(parents=True, exist_ok=True)
            with TemporaryDirectory(dir=path.parent) as scratch:
                temporary = Path(scratch) / path.name
                np.save(temporary, vectors, allow_pickle=False)
                try:
                    os.rename(temporary, path)
                except FileExistsError:
                    require(np.array_equal(vectors, np.load(path, allow_pickle=False)),
                            f"Concurrent sentence vector files differ: {path}")
        return vectors


def build_release_search(entry, fits, encoders, cache_dir=None):
    """Same checks and construction as LocalSearches.open, driven by catalog entry and fits.

    Sentence vectors are served by `encoders` (read frozen cache, write only app cache);
    cache_dir is accepted for interface parity and applied when given.
    """
    if cache_dir is not None:
        encoders.app_vectors = Path(cache_dir)
    vid = entry["id"]
    require(file_sha256(resolve(entry["media_path"])) == entry["media_sha256"],
            f"Media identity changed for {vid}")
    video = VideoMetadata(video_id=vid, path=entry["media_path"], duration_s=entry["duration_s"],
                          sha256=entry["media_sha256"], dataset=entry["dataset"], split=entry["split"])
    b1_ref, b2_ref, b3_ref = (entry["indexes"].get(k) for k in ("B1", "B2", "B3"))
    b1 = load_transcript_index(resolve(b1_ref["path"]), b1_ref["index_video_id"], synthetic=False)
    require((b1.video.sha256, b1.video.duration_s) == (video.sha256, video.duration_s),
            f"Transcript index video mismatch for {vid}")
    b2_path = resolve(b2_ref["path"])
    frame_meta = read_json(b2_path / "meta.json")
    config = VisualConfig.model_validate(frame_meta["visual_config"])
    expected = fits["frame_population_config"]
    require(config.model_dump(exclude={"device"}) == {k: v for k, v in expected.items() if k != "device"},
            f"Frame score fit configuration mismatch for {vid}")
    b2 = load_frame_index(b2_path, b2_ref["index_video_id"], config=config, expected=video,
                          allow_reserved=False)
    frozen_logits = [fits["logit_scale"], fits["logit_bias"]]
    require(np.allclose([frame_meta["logit_scale"], frame_meta["logit_bias"]], frozen_logits,
                        atol=1e-6, rtol=1e-6), f"Frame logit parameters changed for {vid}")
    captions = []
    if b3_ref is not None:
        b3_path = resolve(b3_ref["path"])
        caption_meta = read_json(b3_path / "meta.json")
        caption_config = VisualConfig.model_validate(caption_meta["visual_config"])
        b3 = load_caption_index(b3_path, b3_ref["index_video_id"], config=caption_config, expected=video)
        for caption, raw in zip(b3.captions, caption_meta["caption_windows"], strict=True):
            require((caption.text, caption.start_s, caption.end_s) ==
                    (raw["text"], raw["start_s"], raw["end_s"]), "Caption timestamp provenance mismatch")
            times = tuple(raw["sample_times_s"])
            require(times and all(0 <= time_s < video.duration_s for time_s in times),
                    "Caption sample timestamp outside media bounds")
            captions.append((caption.unit_id, caption.text, times))
    keys = ("mean", "sd", "covered_bins")
    speech_fit = Standardization(**{k: fits["speech_fit"][k] for k in keys})
    frame_fit = Standardization(**{k: fits["frame_fit"][k] for k in keys})
    settings = SearchSettings.model_validate(fits["speech_settings"])
    return ReleaseSearch(
        TranscriptSearch(b1, settings), encoders.speech, speech_fit,
        FrameSearch(b2, encoders.frame_query, logit_scale=fits["logit_scale"],
                    logit_bias=fits["logit_bias"], standardization=frame_fit),
        lambda texts: encoders.sentence_vectors(b1, texts), captions)


@dataclass
class EngineResult:
    result: SearchResult
    audit: dict
    entry: dict
    variant_key: str
    timings_ms: dict = field(default_factory=dict)


class Engine:
    def __init__(self, catalog_path=CATALOG, fits_path=FITS, *, catalog=None, fits=None,
                 encoders=None, searchers=None):
        catalog = catalog if catalog is not None else read_json(catalog_path)
        self.fits = fits if fits is not None else read_json(fits_path)
        self.entries = {v["id"]: v for v in catalog["videos"]}
        self._encoders = encoders
        self._searchers = dict(searchers or {})
        self._lock = threading.RLock()
        self._state_lock = threading.Lock()
        self._state = "warming"
        self._error = None
        self._steps = [{"name": name, "done": False} for name in WARM_STEPS]

    @property
    def encoders(self):
        with self._lock:
            if self._encoders is None:
                self._encoders = Encoders(self.fits)
            return self._encoders

    def _make(self, entry):
        return build_release_search(entry, self.fits, self.encoders, APP_VECTORS)

    def videos(self):
        return list(self.entries.values())

    def add_video(self, entry):
        """Make one more indexed video (an upload) searchable. Nothing changes if a check fails."""
        with self._lock:
            if entry["id"] in self.entries:
                raise ValueError(f"Video id already in use: {entry['id']}")
            searcher = self._make(entry)
            if entry.get("has_speech"):
                searcher.search("warm up", "candidate")  # computes the sentence vectors now
            self._searchers[entry["id"]] = searcher
            self.entries = {**self.entries, entry["id"]: entry}  # swapped, never mutated in place

    def get(self, video_id):
        entry = self.entries.get(video_id)
        if entry is None:
            raise UnknownVideo(f"unknown_video: {video_id!r}")
        with self._lock:
            if video_id not in self._searchers:
                self._searchers[video_id] = self._make(entry)
            return self._searchers[video_id]

    def search(self, video_id, query, variant_key=None):
        started = time.perf_counter()
        if video_id not in self.entries:
            raise UnknownVideo(f"unknown_video: {video_id!r}")
        variant = get_variant(variant_key)
        if not isinstance(query, str) or not query.strip():
            raise ValueError("empty_query")
        if len(query) > MAX_QUERY_CHARS:
            raise ValueError("query_too_long")
        with self._lock:
            loading = time.perf_counter()
            searcher = self.get(video_id)
            opened = time.perf_counter()
            result, audit = run_search(searcher, variant, query)
            done = time.perf_counter()
        return EngineResult(result, audit, self.entries[video_id], variant.key, {
            "load": (opened - loading) * 1000, "encode_and_search": (done - opened) * 1000,
            "total": (done - started) * 1000})

    @property
    def state(self):
        with self._state_lock:
            return self._state

    @property
    def error(self):
        with self._state_lock:
            return self._error

    @property
    def steps(self):
        with self._state_lock:
            return [dict(step) for step in self._steps]

    def _finish(self, name, progress):
        with self._state_lock:
            for step in self._steps:
                if step["name"] == name:
                    step["done"] = True
        if progress is not None:
            progress(name, done=True)

    def warm(self, progress=None):
        with self._state_lock:
            self._state, self._error = "warming", None
            self._steps = [{"name": name, "done": False} for name in WARM_STEPS]
        try:
            self.encoders.load_speech()
            self._finish(WARM_STEPS[0], progress)
            self.encoders.load_frame()
            self._finish(WARM_STEPS[1], progress)
            for video_id in self.entries:
                self.get(video_id)
            self._finish(WARM_STEPS[2], progress)
            for video_id, entry in self.entries.items():
                if entry.get("has_speech"):
                    self.search(video_id, "warm up", "candidate")
            self._finish(WARM_STEPS[3], progress)
            first = next(iter(self.entries.values()))
            questions = first.get("example_questions") or ["warm up"]
            self.search(first["id"], questions[0])
            self._finish(WARM_STEPS[4], progress)
        except Exception as exc:  # warm() reports failure through state and never raises
            with self._state_lock:
                self._state, self._error = "error", f"{type(exc).__name__}: {exc}"
            return
        with self._state_lock:
            self._state = "ready"
