"""Caption-only retrieval over one preloaded video index."""

from collections.abc import Callable
from dataclasses import dataclass
import math
from time import perf_counter

import numpy as np
from scipy.special import expit

from vi.schema import CandidateWindow, Evidence, SearchResult
from vi.search.caption_index import CaptionIndex
from vi.search.dense import SyntheticEncoder, cosine_scores
from vi.search.lexical import LexicalIndex, tokenize, weighted_bm25
from vi.search.settings import FIXTURE_SETTINGS, FIXTURE_STANDARDIZATION
from vi.search.windows import extract_windows, project_passages, standardize_bins


@dataclass(frozen=True)
class CaptionScores:
    bm25: np.ndarray
    cosine: np.ndarray
    combined: np.ndarray
    lexical_term_count: int
    encode_ms: float


class CaptionSearch:
    def __init__(self, index: CaptionIndex, encoder: Callable[[str], np.ndarray] | None = None, *,
                 standardization=FIXTURE_STANDARDIZATION):
        self.index = index
        if not index.meta.synthetic and encoder is None:
            raise ValueError("Real caption retrieval requires the matching text encoder")
        self.encoder = SyntheticEncoder(index.embeddings.shape[1]) if encoder is None else encoder
        self.standardization = standardization
        self.lexical = LexicalIndex([unit.text for unit in index.captions], FIXTURE_SETTINGS.lexical)
        embeddings = index.embeddings.astype(np.float64)
        self.embeddings = embeddings / np.linalg.norm(embeddings, axis=1, keepdims=True)

    def score(self, query: str) -> CaptionScores:
        if not query.strip():
            raise ValueError("B3 query must contain non-whitespace text")
        terms = tokenize(query)
        bm25 = self.lexical.score(terms)
        cosine = np.empty(0)
        encode_ms = 0.0
        if self.index.captions:
            started = perf_counter()
            vector = self.encoder(query)
            encode_ms = (perf_counter() - started) * 1000
            cosine = cosine_scores(self.embeddings, vector)
        weight = FIXTURE_SETTINGS.dense_weight
        combined = weighted_bm25(bm25, len(terms), 1 - weight) + weight * cosine
        return CaptionScores(bm25, cosine, combined, len(terms), encode_ms)

    def project(self, query: str) -> tuple[np.ndarray, CaptionScores]:
        scores = self.score(query)
        return project_passages(self.index.captions, scores.combined, self.index.video.duration_s), scores

    def search(self, query: str) -> SearchResult:
        started = perf_counter()
        duration = self.index.video.duration_s
        raw_bins, scores = self.project(query)
        bins = standardize_bins(raw_bins, self.standardization)
        standardized_scores = standardize_bins(scores.combined, self.standardization)
        candidates = []
        for window in extract_windows(bins, duration, FIXTURE_SETTINGS):
            contributors = []
            for unit, score in zip(self.index.captions, scores.combined, strict=True):
                start = max(unit.start_s, window.start_s)
                end = min(unit.end_s, window.end_s)
                if start < end and np.any(raw_bins[math.floor(start):math.ceil(end)] == score):
                    contributors.append(unit)
            # Growth can reach a higher peak. Report the components at this window's score.
            peak = next(unit.unit_id for unit in contributors if standardized_scores[unit.unit_id] == window.score)
            candidates.append(CandidateWindow(
                start_s=window.start_s, end_s=window.end_s, score=window.score,
                path_scores={
                    "caption": float(scores.combined[peak]),
                    "bm25": float(scores.bm25[peak]),
                    "cosine": float(scores.cosine[peak]),
                },
                evidence=Evidence(captions=[unit.text for unit in contributors]),
            ))
        return SearchResult(
            abstained=not candidates,
            confidence=float(expit(candidates[0].score)) if candidates else 0.0,
            route="caption", results=candidates,
            timings_ms={"encode": scores.encode_ms, "search": (perf_counter() - started) * 1000 - scores.encode_ms},
        )
