"""Prepare Charades visual retrieval and verify development fit provenance."""

from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter
from types import SimpleNamespace

import numpy as np

from vi.eval.metrics import recall_at_k
from vi.eval.transcript_eval import key_for
from vi.search.caption_index import load_caption_index
from vi.search.caption_search import CaptionSearch
from vi.search.frame_index import load_frame_index
from vi.search.frame_search import FrameSearch
from vi.search.index import _file_hash
from vi.search.settings import FIXTURE_SETTINGS, Standardization, fit_standardization
from vi.search.visual_models import query_cache_identity, query_vectors
from vi.search.visual_provenance import VisualConfig, digest

# SHA-256 of the combined real report attested by the saved Charades playback verification.
CHARADES_REFERENCE_SHA256 = "43eb4f8d3ba1df71dd51390918d4ec25ecde8938b8d40536f2fc1e753f127f9d"


def visual_configs(paths):
    configs = {}
    for path in paths:
        config = VisualConfig.model_validate_json(path.read_bytes())
        if config.system in configs:
            raise ValueError(f"Duplicate visual configuration for {config.system}")
        configs[config.system] = config
    return configs


def read_query_vectors(config, texts, cache_dir, *, persist=False):
    identity, name = query_cache_identity(config, texts)
    path = cache_dir / f"{name}.json" if cache_dir else None
    if path is None:
        return query_vectors(config, texts)
    if not path.exists():
        if not persist:
            return query_vectors(config, texts)
        from vi.eval.run_eval import _write_report

        vectors, encoder, model, seconds = query_vectors(config, texts)
        payload = {"population": identity, "vectors": [vectors[t].tolist() for t in sorted(set(texts))],
                   "encoder": encoder, "encode_seconds": seconds}
        if config.system == "B2":
            payload.update(logit_scale=model.scale, logit_bias=model.bias)
        _write_report(path, payload)
    data = path.read_bytes()
    cached = json.loads(data)
    if cached["population"] != identity:
        raise ValueError(f"Visual query cache provenance mismatch at {path}")
    matrix = np.asarray(cached["vectors"], dtype=np.float32)
    ordered = sorted(set(texts))
    if (matrix.shape != (len(ordered), config.dimension) or not np.isfinite(matrix).all()
            or not np.allclose(np.linalg.norm(matrix, axis=1), 1.0, atol=1e-4, rtol=0)):
        raise ValueError(f"Invalid query vectors at {path}")
    encoder = cached["encoder"]
    frame = config.system == "B2"
    role = "siglip" if frame else "text_embed"
    expected = {
        "model": config.models[role], "revision": config.revisions[role], "dimension": config.dimension,
        "synthetic": False, "query_prompt": None if frame else "query",
        "device": config.indexing["query_device" if frame else "embedding_device"],
        "precision": config.precision if frame else config.indexing["embedding_precision"],
    }
    if encoder != expected:
        raise ValueError(f"Pinned query encoder identity mismatch at {path}")
    model = SimpleNamespace(scale=float(cached["logit_scale"]), bias=float(cached["logit_bias"])) if frame else None
    return (dict(zip(ordered, matrix, strict=True)), {**encoder, "query_cache_sha256": sha256(data).hexdigest()},
            model, cached["encode_seconds"])


def prepare(config, labels, directories, videos, *, manifest_hash, label_hash, query_cache=None,
            persist_query_cache=False):
    start = perf_counter()
    is_frame = config.system == "B2"
    loader = load_frame_index if is_frame else load_caption_index
    loaded = {}
    metadata = {}
    for vid in sorted(directories):
        video = videos[vid]
        media = Path(video.path)
        if _file_hash(media) != video.sha256:
            raise ValueError(f"Frozen visual media changed for {vid}")
        directory = config.directory(directories[vid], video)
        index = loader(directory, vid, config=config, expected=video)
        loaded[vid] = index
        metadata[vid] = json.loads((directory / "meta.json").read_bytes())
    load_seconds = perf_counter() - start
    vectors, encoder, model, encode_seconds = read_query_vectors(
        config, [q.query for q in labels], query_cache, persist=persist_query_cache,
    )
    searches = {}
    records = {}
    for vid, index in loaded.items():
        raw = metadata[vid]
        if is_frame:
            if not np.allclose([raw["logit_scale"], raw["logit_bias"]], [model.scale, model.bias],
                               atol=1e-6, rtol=1e-6):
                raise ValueError(f"SigLIP logit parameters differ from the pinned model for {vid}")
            searches[vid] = FrameSearch(index, vectors.__getitem__, logit_scale=model.scale, logit_bias=model.bias)
            details = {"frame_count": len(index.frames), "parity": raw["parity"],
                       "frames": [item.model_dump() for item in index.frames],
                       "directory": index.directory.as_posix()}
        else:
            searches[vid] = CaptionSearch(index, vectors.__getitem__)
            details = {"caption_count": len(index.captions), "caption_windows": raw["caption_windows"],
                       "caption_worker": raw.get("caption_worker")}
        records[vid] = {
            "video": index.video.model_dump(), "query_encoder": encoder, "config_hash": config.config_hash,
            "artifact_sha256": index.file_hashes, "timings_s": index.meta.timings_s,
            "peak_memory_mib": index.meta.peak_memory_mib, "library_versions": index.meta.library_versions,
            **details,
        }
    population = {
        "manifest_sha256": manifest_hash, "label_sha256": label_hash,
        "video_ids": sorted(videos), "query_keys_sha256": digest([key_for(q) for q in labels]),
        "index_artifacts_sha256": digest({vid: index.file_hashes for vid, index in loaded.items()}),
        "fit_weighting": "equal_covered_bins_population_sd",
        "config": config.model_dump(mode="json"),
        "query_encoder": encoder,
        "scoring": ({"logit_scale": model.scale, "logit_bias": model.bias} if is_frame
                    else FIXTURE_SETTINGS.scoring_identity()),
    }
    return searches, records, population, {"load_indexes_s": load_seconds, "query_encoding_s": encode_seconds}


def fit_path(directory, system, population):
    return directory / f"{system}-{digest(population)[:24]}.json"


def fit_searches(searches, labels, population):
    started = perf_counter()
    stats = fit_standardization(searches[q.video_id].project(q.query)[0] for q in labels)
    return {"population": population, "standardization": stats.model_dump(), "fit_s": perf_counter() - started}


def frozen_fit(path, searches, population):
    data = path.read_bytes()
    fit = json.loads(data)
    if fit["population"] != population:
        raise ValueError(f"Visual fit provenance mismatch in {path}")
    apply_standardization(fit, searches)
    return {**fit, "fit_sha256": sha256(data).hexdigest()}


def apply_standardization(fit, searches):
    stats = Standardization.model_validate(fit["standardization"])
    if not stats.covered_bins:
        raise ValueError("Visual standardization requires a nonempty covered-bin fit")
    for search in searches.values():
        search.standardization = stats


def charades_reference(path):
    data = path.read_bytes()
    if sha256(data).hexdigest() != CHARADES_REFERENCE_SHA256:
        raise ValueError("Visual transfer reference SHA-256 differs from the verified Charades report")
    report = json.loads(data)
    if (report["dataset"], report["split"], report["synthetic"]) != ("charades-sta", "dev", False):
        raise ValueError("Visual transfer requires a real Charades dev reference")
    return report


def transferred_fit(path, system, searches, target, reference):
    data = path.read_bytes()
    source = reference["system_reports"][system]["fit"]
    fit_hash = sha256(data).hexdigest()
    if {**json.loads(data), "fit_sha256": fit_hash} != source:
        raise ValueError(f"Visual transfer {system} fit does not match the verified reference")
    population = source["population"]
    for key in ("config", "scoring", "fit_weighting"):
        if population[key] != target[key]:
            raise ValueError(f"Visual transfer {system} {key} compatibility mismatch")

    def encoder_identity(population):
        return {key: value for key, value in population["query_encoder"].items() if key != "query_cache_sha256"}

    if encoder_identity(population) != encoder_identity(target):
        raise ValueError(f"Visual transfer {system} query encoder compatibility mismatch")
    apply_standardization(source, searches)
    return {**source, "source_dataset": "charades-sta", "source_split": "dev",
            "reference_sha256": CHARADES_REFERENCE_SHA256, "target_evaluation_population": target}


def visual_comparisons(labels, predictions, draws, b0):
    values = {
        system: {key_for(q): float(recall_at_k([q], [results[key_for(q)]], 1, 0.5).numerator)
                 for q in labels if q.answerable}
        for system, results in predictions.items()
    }
    if b0 is not None:
        values["B0"] = b0
    pairs = (("B2", "B0"), ("B3", "B0"), ("B3", "B2"))
    return {
        "metric": "Answerable raw R@1 at temporal IoU ≥ 0.5",
        "query_count": sum(q.answerable for q in labels), "video_count": len(draws.videos),
        "systems": {system: draws.summarize(scores) for system, scores in values.items()},
        "paired_differences": {
            f"{left}_minus_{right}": draws.summarize({
                key: score - values[right][key] for key, score in values[left].items()
            }) for left, right in pairs if left in values and right in values
        },
    }
