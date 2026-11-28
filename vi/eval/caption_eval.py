"""Evaluate caption retrieval for synthetic fixtures and real development videos."""

from dataclasses import asdict
from pathlib import Path
from time import perf_counter

from vi.eval.transcript_eval import QueryKey, VideoDraws, evaluate_predictions, key_for
from vi.schema import QueryLabel, SearchResult, VideoMetadata
from vi.search.caption_index import load_caption_index
from vi.search.caption_search import CaptionSearch
from vi.search.settings import FIXTURE_SETTINGS, FIXTURE_STANDARDIZATION


def run_b3(
    labels: list[QueryLabel], directories: dict[str, Path], expected_videos: dict[str, VideoMetadata],
    draws: VideoDraws, bootstrap_seed: int, *, prepared=None,
) -> tuple[dict, dict[QueryKey, SearchResult]]:
    if prepared is None:
        start = perf_counter()
        searches = {}
        indexes = {}
        for vid, directory in sorted(directories.items()):
            index = load_caption_index(directory, vid)
            if index.video != expected_videos[vid]:
                raise ValueError(f"Video metadata changed while loading B3 index for {vid}")
            search = CaptionSearch(index)
            searches[vid] = search
            indexes[vid] = {
                "video": index.video.model_dump(),
                "caption_model": index.meta.models["caption"],
                "caption_model_revision": index.meta.revisions["caption"],
                "caption_embedding_model": index.meta.models["text_embed"],
                "caption_embedding_revision": index.meta.revisions["text_embed"],
                "query_encoder": {**asdict(search.encoder.identity), "algorithm": "SHAKE-256"},
                "index_config_hash": index.meta.config_hash,
                "artifact_sha256": index.file_hashes,
                "caption_count": len(index.captions),
            }
        load_seconds = perf_counter() - start
        fit = None
        timing = {"load_indexes_s": load_seconds}
    else:
        searches, indexes, fit, timing = prepared
    start = perf_counter()
    predictions = {key_for(q): searches[q.video_id].search(q.query) for q in labels}
    query_seconds = perf_counter() - start
    return {
        "settings": {
            **FIXTURE_SETTINGS.scoring_identity(),
            "lexical_weight": 1 - FIXTURE_SETTINGS.dense_weight,
            "dense_scoring": "Raw cosine similarity",
            "zero_token_lexical_score": 0,
            "confidence": "Sigmoid of top window score, or zero for an empty index",
            "standardization": fit["standardization"] if fit else FIXTURE_STANDARDIZATION.model_dump(),
            "window_policy": {
                "alpha": FIXTURE_SETTINGS.alpha,
                "include_cutoff": FIXTURE_SETTINGS.include_cutoff,
                "seed": "Earliest bin of each local-maximum plateau",
                "ties": "Earliest start, then earliest end",
                "coverage": "Positive overlap with a half-open caption interval. Gaps are uncovered.",
                "evidence": "All captions supplying a bin maximum, in unit ID order",
                "component_scores": "Raw BM25 and cosine of the lowest-ID contributor matching the window score",
                "suppression_iou_strictly_above": 0.5,
                "limit": 5,
            },
        },
        "indexes": indexes,
        **({"fit": fit} if fit else {}),
        **evaluate_predictions(labels, predictions, draws, bootstrap_seed),
        "predictions": [
            {"video_id": video, "qid": qid, **result.model_dump(exclude={"timings_ms"})}
            for (video, qid), result in sorted(predictions.items())
        ],
        "cpu_timing": {**timing, "search_s": query_seconds},
    }, predictions
