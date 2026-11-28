"""Frame-only retrieval over a preloaded video index."""

from collections.abc import Callable
import math
from time import perf_counter

import numpy as np
from scipy.special import expit

from vi.schema import CandidateWindow, Evidence, FrameRecord, SearchResult
from vi.search.b2_playback import B2_PLAYBACK_CHOICES, B2Playback, FIXED_PLAYBACK_WIDTH_S, fixed_window
from vi.search.dense import SyntheticEncoder, cosine_scores
from vi.search.frame_index import FrameIndex
from vi.search.settings import FIXTURE_SETTINGS, FIXTURE_STANDARDIZATION
from vi.search.windows import extract_windows, standardize_bins

FRAME_LOGIT_SCALE = 1.0
FRAME_LOGIT_BIAS = 0.0


class FrameSearch:
    def __init__(self, index: FrameIndex, encoder: Callable[[str], np.ndarray] | None = None, *,
                 logit_scale=FRAME_LOGIT_SCALE, logit_bias=FRAME_LOGIT_BIAS,
                 standardization=FIXTURE_STANDARDIZATION):
        self.index = index
        if not index.meta.synthetic and encoder is None:
            raise ValueError("Real frame retrieval requires the matching SigLIP text encoder")
        self.encoder = SyntheticEncoder(index.embeddings.shape[1]) if encoder is None else encoder
        self.logit_scale = logit_scale
        self.logit_bias = logit_bias
        self.standardization = standardization
        embeddings = index.embeddings.astype(np.float64)
        self.embeddings = embeddings / np.linalg.norm(embeddings, axis=1, keepdims=True)

    def project(self, query: str) -> tuple[np.ndarray, dict, float]:
        if not query.strip():
            raise ValueError("B2 query must contain non-whitespace text")
        start = perf_counter()
        encode_ms = 0.0
        duration = self.index.video.duration_s
        bins = np.full(math.ceil(duration), -np.inf)
        supporting_frames = {}
        if self.index.frames:
            encoded = self.encoder(query)
            encode_ms = (perf_counter() - start) * 1000
            cosine = np.clip(cosine_scores(self.embeddings, encoded), -1, 1)
            scores = expit(self.logit_scale * cosine + self.logit_bias)
            for frame, score in zip(self.index.frames, scores, strict=True):
                position = math.floor(frame.t_s)
                if score > bins[position]:
                    bins[position] = score
                    supporting_frames[position] = frame
        return bins, supporting_frames, encode_ms

    def rank_projection(
        self, bins: np.ndarray, supporting_frames: dict, *, playback: B2Playback = "classical",
    ) -> list[CandidateWindow]:
        """Rank a score projection, then apply the playback policy to rank one."""
        if playback not in B2_PLAYBACK_CHOICES:
            raise ValueError(f"Unknown B2 playback policy: {playback!r}")
        anchors = self.ranked_anchors(bins, supporting_frames)
        candidates = [window for window, _ in anchors]
        if playback == "fixed-8s" and anchors:
            window, frame = anchors[0]
            start, end = fixed_window(frame.t_s, self.index.video.duration_s, FIXED_PLAYBACK_WIDTH_S)
            candidates[0] = window.model_copy(update={"start_s": start, "end_s": end})
        return candidates

    def ranked_anchors(
        self, bins: np.ndarray, supporting_frames: dict[int, FrameRecord],
    ) -> list[tuple[CandidateWindow, FrameRecord]]:
        """Return classical ranked windows and the actual supporting frame for each peak."""
        duration = self.index.video.duration_s
        candidates = []
        standardized = standardize_bins(bins, self.standardization)
        for window in extract_windows(standardized, duration, FIXTURE_SETTINGS):
            eligible = range(int(window.start_s), math.ceil(window.end_s))
            if not self.index.meta.synthetic:
                eligible = [position for position in eligible if standardized[position] == window.score]
            best_bin = min(
                eligible,
                key=lambda position: (-bins[position], supporting_frames[position].frame_id),
            )
            frame = supporting_frames[best_bin]
            candidates.append((CandidateWindow(
                start_s=window.start_s, end_s=window.end_s, score=window.score,
                path_scores={"frame": float(bins[best_bin])},
                evidence=Evidence(frames=[(self.index.directory / frame.jpg_path).as_posix()]),
            ), frame))
        return candidates

    def search(self, query: str, *, playback: B2Playback = "classical") -> SearchResult:
        start = perf_counter()
        bins, supporting_frames, encode_ms = self.project(query)
        candidates = self.rank_projection(bins, supporting_frames, playback=playback)
        return SearchResult(
            abstained=not candidates,
            confidence=candidates[0].path_scores["frame"] if candidates else 0.0,
            route="frame", results=candidates,
            timings_ms={"encode": encode_ms, "search": (perf_counter() - start) * 1000 - encode_ms},
        )
