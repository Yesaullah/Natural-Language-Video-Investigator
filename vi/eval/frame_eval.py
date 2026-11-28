"""Evaluate frame retrieval for synthetic fixtures and real development videos."""

from dataclasses import asdict
from pathlib import Path
from time import perf_counter

from vi.eval.transcript_eval import QueryKey, VideoDraws, evaluate_predictions, key_for
from vi.schema import QueryLabel, SearchResult, VideoMetadata
from vi.search.b2_playback import B2Playback, fixed_playback_settings
from vi.search.frame_index import load_frame_index
from vi.search.frame_search import FRAME_LOGIT_BIAS, FRAME_LOGIT_SCALE, FrameSearch
from vi.search.settings import FIXTURE_SETTINGS, FIXTURE_STANDARDIZATION


def run_b2(
    labels: list[QueryLabel], directories: dict[str, Path], expected_videos: dict[str, VideoMetadata],
    draws: VideoDraws, bootstrap_seed: int, *, prepared=None, playback: B2Playback = "classical",
) -> tuple[dict, dict[QueryKey, SearchResult]]:
    if prepared is None:
        start = perf_counter()
        searches = {}
        indexes = {}
        for vid, directory in sorted(directories.items()):
            index = load_frame_index(directory, vid)
            if index.video != expected_videos[vid]:
                raise ValueError(f"Video metadata changed while loading B2 index for {vid}")
            search = FrameSearch(index)
            searches[vid] = search
            indexes[vid] = {
                "video": index.video.model_dump(),
                "frame_encoder": index.meta.models["siglip"],
                "frame_encoder_revision": index.meta.revisions["siglip"],
                "query_encoder": {**asdict(search.encoder.identity), "algorithm": "SHAKE-256"},
                "index_config_hash": index.meta.config_hash,
                "artifact_sha256": index.file_hashes,
                "frame_count": len(index.frames),
            }
        load_seconds = perf_counter() - start
        fit = None
        timing = {"load_indexes_s": load_seconds}
    else:
        searches, indexes, fit, timing = prepared
    start = perf_counter()
    predictions = {key_for(q): searches[q.video_id].search(q.query, playback=playback) for q in labels}
    query_seconds = perf_counter() - start
    return {
        "settings": {
            "logit_scale": fit["population"]["scoring"]["logit_scale"] if fit else FRAME_LOGIT_SCALE,
            "logit_bias": fit["population"]["scoring"]["logit_bias"] if fit else FRAME_LOGIT_BIAS,
            "scoring": "Sigmoid of scaled cosine plus bias",
            "confidence": "Top supporting frame score, or zero for an empty index",
            "projection": "Max score in the 1s bin containing the timestamp. Unsampled bins are uncovered.",
            "standardization": fit["standardization"] if fit else FIXTURE_STANDARDIZATION.model_dump(),
            **({"playback": fixed_playback_settings()} if playback == "fixed-8s" else {}),
            "window_policy": {
                "alpha": FIXTURE_SETTINGS.alpha,
                "include_cutoff": FIXTURE_SETTINGS.include_cutoff,
                "seed": "Earliest bin of each local-maximum plateau",
                "ties": "Earliest start, then earliest end",
                "evidence_ties": "Lowest frame ID",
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
