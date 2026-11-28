"""Freeze and verify the four team development videos without reading queries."""

import argparse
import csv
from datetime import datetime, timezone
from fractions import Fraction
import json
from pathlib import Path
import subprocess
from tempfile import NamedTemporaryFile

from scripts.charades_indexes import LOADERS, build_indexes, caption_windows, decode_frame_times
from scripts.charades_inputs import ROOT as CHARADES
from vi.eval.run_eval import _write_report
from vi.manifest import verify_manifest_integrity
from vi.eval.validate_labels import check_gold_window_bounds, check_unique_query_keys
from vi.schema import QueryLabel, SplitManifest, VideoMetadata
from vi.search.index import _file_hash
from vi.search.visual_provenance import VisualConfig

ROOT = Path("index/team-dev-visual")
MANIFEST = Path("data/tl/manifest.json")
ROSTER = Path("data/tl/videos.csv")
MEDIA = Path("index/team-media")
IDS = ("ac-09-origami", "ac-03-lacemaking", "mx-02-motion-capture", "mx-09-fantasy-art")
CONFIGS = {"B2": "47e36134ae570a28", "B3": "0e837fb426ee865b"}
REFERENCE = CHARADES / (
    "results/full-8c48622d52fb5ba9-a7f93ea7d0b3a210/charades-sta/"
    "dev_B0,B2,B3_B2-4698ae309084cf8a_B3-c3a95da72982b73e.json"
)
SNAPSHOT = ROOT / "frozen-queries-dev.jsonl"
SNAPSHOT_AUDIT = ROOT / "frozen-queries-dev.audit.json"


def freeze():
    manifest = SplitManifest.model_validate_json(MANIFEST.read_bytes())
    verify_manifest_integrity(manifest)
    with ROSTER.open(encoding="utf-8-sig", newline="") as stream:
        roster = list(csv.DictReader(stream))
    records = {r.video_id: r for r in manifest.records}
    videos = {}
    for vid in IDS:
        record = records[vid]
        matches = [row for row in roster if row["video_id"] == vid]
        if ((record.dataset, record.split) != ("team", "dev") or len(matches) != 1
                or any(matches[0][key] != getattr(record, key) for key in ("source", "category", "licence"))):
            raise ValueError(f"Invalid team dev roster membership for {vid}")
        row = matches[0]
        files = list(MEDIA.glob(vid + ".*"))
        path = MEDIA / row["filename"]
        if files != [path] or path.suffix not in {".ogv", ".webm"} or not path.is_file():
            raise ValueError(f"Missing or ambiguous media for {vid}")
        probe = json.loads(subprocess.check_output([
            "ffprobe", "-v", "error", "-show_entries",
            "format=duration,start_time,format_name:stream=codec_type,codec_name,time_base,start_time,duration,width,height",
            "-of", "json", str(path),
        ]))
        visual = [stream for stream in probe["streams"] if stream["codec_type"] == "video"]
        if len(visual) != 1 or Fraction(visual[0]["time_base"]) <= 0:
            raise ValueError(f"Invalid video stream for {vid}")
        video = VideoMetadata(video_id=vid, path=path.as_posix(), duration_s=float(probe["format"]["duration"]),
                              sha256=_file_hash(path), dataset="team", split="dev")
        videos[vid] = {"video": video.model_dump(), "source": record.source, "probe": probe}
    if len({item["video"]["sha256"] for item in videos.values()}) != len(IDS):
        raise ValueError("Selected files have duplicate media content")
    configs = {}
    for system, short_hash in CONFIGS.items():
        path = CHARADES / f"config-{short_hash}.json"
        config = VisualConfig.model_validate_json(path.read_bytes())
        if config.system != system or config.config_hash[:16] != short_hash:
            raise ValueError(f"Unexpected frozen config: {path}")
        configs[system] = {"path": path.as_posix(), "sha256": _file_hash(path), "config_hash": config.config_hash}
    return {"manifest": MANIFEST.as_posix(), "manifest_sha256": _file_hash(MANIFEST),
            "roster": ROSTER.as_posix(), "roster_sha256": _file_hash(ROSTER),
            "video_ids": IDS, "videos": videos, "configs": configs,
            "prior_indexing": {"ac-03-lacemaking": {"late": True, "prior_completion_time": None,
                                                  "source": "plans/team-video-labeling.md"}}}


def selection(create=False):
    current = freeze()
    path = ROOT / "selection.json"
    if path.exists():
        frozen = json.loads(path.read_bytes())
        if frozen != json.loads(json.dumps(current)):
            raise ValueError(f"Frozen engineering inputs changed: {path}")
    elif create:
        _write_report(path, current)
    else:
        raise FileNotFoundError(path)
    return current


def checked_snapshot(data, frozen, *, select_from_full_file=False):
    selected = []
    labels = []
    for line in data.splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        if item["video_id"] not in IDS and select_from_full_file:
            continue
        labels.append(QueryLabel.model_validate(item))
        selected.append(line)
    check_unique_query_keys(labels)
    videos = {vid: VideoMetadata.model_validate(frozen["videos"][vid]["video"]) for vid in IDS}
    if {q.video_id for q in labels} != set(videos):
        raise ValueError("Frozen labels must cover exactly the four selected dev videos")
    check_gold_window_bounds(labels, videos)
    for vid in IDS:
        rows = {q.qid: q for q in labels if q.video_id == vid}
        if rows.keys() != {f"q{i:02d}" for i in range(1, 7)}:
            raise ValueError(f"Expected six frozen query keys (q01–q06) for {vid}")
        positives = [rows[f"q{i:02d}"] for i in range(1, 5)]
        negatives = [rows["q05"], rows["q06"]]
        if (any(not q.answerable for q in positives) or any(q.answerable for q in negatives)
                or any(q.qtype is None for q in positives)
                or any(not (q.author or "").strip() or not q.query.strip() for q in rows.values())):
            raise ValueError(f"Invalid answerability or authorship for {vid}")
        def reviewed(q):
            verifier = (q.verifier or "").strip().casefold()
            return verifier and verifier != q.author.strip().casefold()

        if (not any(reviewed(q) for q in positives) or not all(reviewed(q) for q in negatives)
                or negatives[0].neg_type != "near_miss"):
            raise ValueError(f"Missing required second review or negative type for {vid}")
        if frozen["prior_indexing"].get(vid, {}).get("late") and not all(q.late for q in rows.values()):
            raise ValueError(f"Frozen labels must carry prior-index exposure for {vid}")
    return b"\n".join(selected) + b"\n", labels


def freeze_labels(source, frozen):
    from hashlib import sha256

    raw = source.read_bytes()
    data, labels = checked_snapshot(raw, frozen, select_from_full_file=True)
    audit = {"snapshot_sha256": sha256(data).hexdigest(), "source_sha256": sha256(raw).hexdigest(),
             "selection_sha256": _file_hash(ROOT / "selection.json"), "query_count": len(labels)}
    if SNAPSHOT_AUDIT.exists():
        existing = json.loads(SNAPSHOT_AUDIT.read_bytes())
        if any(existing[key] != value for key, value in audit.items()) or SNAPSHOT.read_bytes() != data:
            raise ValueError("Existing frozen snapshot differs from the supplied labels")
        return
    if SNAPSHOT.exists():
        if SNAPSHOT.read_bytes() != data:
            raise ValueError("Existing frozen snapshot differs from the supplied labels")
    else:
        with NamedTemporaryFile(dir=ROOT, delete=False) as stream:
            staging = Path(stream.name)
            stream.write(data)
        try:
            staging.replace(SNAPSHOT)
        finally:
            staging.unlink(missing_ok=True)
    _write_report(SNAPSHOT_AUDIT, {**audit, "recorded_at_utc": datetime.now(timezone.utc).isoformat()})


def clock_origins(video, probe):
    """FFmpeg versions may use the first Opus packet or playback start as time zero."""
    start = float(probe["format"]["start_time"])
    origins = [0.0]
    if any(stream.get("codec_name") == "opus" for stream in probe["streams"]):
        audio = json.loads(subprocess.check_output([
            "ffprobe", "-v", "error", "-select_streams", "a:0", "-read_intervals", "%+#1",
            "-show_entries", "packet=pts_time", "-of", "json", video.path,
        ]))
        first_packet = float(audio["packets"][0]["pts_time"])
        if first_packet < start:
            origins.append(start - first_packet)
    return origins


def verify(frozen, ids, *, independent_parity=False):
    from math import isfinite

    import numpy as np
    from PIL import Image
    from scipy.special import expit

    from vi.eval.visual_eval import read_query_vectors
    from vi.search.dense import cosine_scores
    from vi.search.visual_models import PROBE_TEXT, query_cache_identity

    def times_match(actual, expected, offset):
        return len(actual) == len(expected) and np.allclose(
            actual, np.asarray(expected) + offset, atol=1e-9, rtol=0,
        )

    probe_vector = None
    verified_fits = {}
    if independent_parity:
        from vi.eval.visual_eval import charades_reference, fit_path, transferred_fit
        from vi.search.settings import FIXTURE_SETTINGS

        cache = ROOT / "parity-probe-vectors"
        reference = charades_reference(REFERENCE)
        for system, info in frozen["configs"].items():
            source = reference["system_reports"][system]["fit"]["population"]
            path = fit_path(CHARADES / "fits/full", system, source)
            configured = VisualConfig.model_validate_json(Path(info["path"]).read_bytes())
            _, name = query_cache_identity(configured, [PROBE_TEXT])
            if not (cache / f"{name}.json").is_file():
                raise FileNotFoundError(f"Independent {system} probe cache is missing")
            vectors, encoder_identity, probe_model, _ = read_query_vectors(configured, [PROBE_TEXT], cache)
            if system == "B2":
                probe_vector = vectors[PROBE_TEXT]
                probe_encoder = probe_model
                scoring = {"logit_scale": probe_encoder.scale, "logit_bias": probe_encoder.bias}
            else:
                scoring = FIXTURE_SETTINGS.scoring_identity()
            target_settings = {**source, "config": configured.model_dump(), "scoring": scoring,
                               "query_encoder": encoder_identity}
            checked = transferred_fit(path, system, {}, target_settings, reference)
            verified_fits[system] = {"path": path.as_posix(), "sha256": checked["fit_sha256"],
                                     "standardization": checked["standardization"]}

    results = {}
    for vid in ids:
        video = VideoMetadata.model_validate(frozen["videos"][vid]["video"])
        source_times = None
        origin_offset = None
        for system, identity in frozen["configs"].items():
            config = VisualConfig.model_validate_json(Path(identity["path"]).read_bytes())
            directory = config.directory(ROOT / "indexes" / vid, video)
            if not directory.exists():
                continue
            if independent_parity and source_times is None:
                source_times = decode_frame_times(video.path, video.duration_s, config.indexing["decode"])
                origins = clock_origins(video, frozen["videos"][vid]["probe"])
            index = LOADERS[system](directory, vid, config=config, expected=video)
            raw = json.loads((directory / "meta.json").read_bytes())
            if system == "B2":
                timestamps = [row.t_s for row in index.frames]
                step = config.indexing["frame_step_s"]
                bins = [int(t // step) for t in timestamps]
                all_bins = set(range(int(np.ceil(video.duration_s / step))))
                gaps = sorted(all_bins - set(bins))
                if len(bins) != len(set(bins)) or gaps not in ([], [max(all_bins)]):
                    raise ValueError(f"Unexpected B2 coverage for {vid}")
                if source_times is not None:
                    expected_frames = {}
                    for t in source_times:
                        expected_frames.setdefault(int(t // step), t)
                    expected = list(expected_frames.values())
                    origin_offset = next((offset for offset in origins if times_match(timestamps, expected, offset)), None)
                    if origin_offset is None:
                        raise ValueError(f"B2 evidence timestamps differ from the source clock for {vid}")
                for frame in index.frames:
                    with Image.open(directory / frame.jpg_path) as image:
                        if image.format != "JPEG":
                            raise ValueError(f"Expected JPEG evidence for {vid}")
                        image.verify()
                parity = raw["parity"]
                probe_rows = min(4, len(timestamps))
                direct, rebuilt = [np.asarray(parity[key], dtype=float) for key in ("direct", "reconstructed")]
                error = float(np.max(np.abs(direct - rebuilt)))
                if (parity["frame_times_s"] != timestamps[:probe_rows]
                        or direct.shape != rebuilt.shape or direct.shape != (probe_rows,)
                        or not all(isfinite(raw[k]) for k in ("logit_scale", "logit_bias"))
                        or not np.all((0 <= direct) & (direct <= 1) & (0 <= rebuilt) & (rebuilt <= 1))
                        or parity["tolerance"] != 2e-5 or error != parity["max_abs_error"] or error > 2e-5):
                    raise ValueError(f"B2 direct score parity failed for {vid}")
                counts = {"rows": len(timestamps), "uncovered_bins": gaps, "parity_max_error": error}
                if probe_vector is not None:
                    stored = index.embeddings[:probe_rows].astype(np.float64)
                    stored /= np.linalg.norm(stored, axis=1, keepdims=True)
                    probabilities = expit(probe_encoder.scale * cosine_scores(stored, probe_vector)
                                          + probe_encoder.bias)
                    independent_error = float(np.max(np.abs(probabilities - direct)))
                    if independent_error > 2e-5:
                        raise ValueError(f"Independent SigLIP score parity failed for {vid}")
                    counts["independent_parity_max_error"] = independent_error
            else:
                rows = raw["caption_windows"]
                settings = config.indexing
                # The interval schedule depends only on the frozen clock and settings.
                stride = settings["stride_s"]
                count = max(1, int(np.ceil((video.duration_s - settings["window_s"]) / stride)) + 1)
                if len(rows) != count or rows[-1]["end_s"] != video.duration_s:
                    raise ValueError(f"Unexpected B3 coverage for {vid}")
                for i, row in enumerate(rows):
                    if ((row["start_s"], row["end_s"]) !=
                        (i * stride, min(video.duration_s, i * stride + settings["window_s"]))
                            or not 1 <= len(row["sample_times_s"]) <= settings["frames_per_window"]
                            or row["repeated_frames"] != 0 or type(row["truncated"]) is not bool
                            or not 0 < row["visual_tokens"] <= 320):
                        raise ValueError(f"Unexpected B3 audit metadata for {vid}")
                if source_times is not None:
                    expected_samples = list(caption_windows([(t, None) for t in source_times], video.duration_s, settings))
                    candidates = [origin_offset] if origin_offset is not None else origins
                    origin_offset = next((offset for offset in candidates if all(
                        times_match(row["sample_times_s"], [t for t, _ in samples], offset)
                        for row, (_, _, samples) in zip(rows, expected_samples, strict=True)
                    )), None)
                    if origin_offset is None:
                        raise ValueError(f"B3 sample timestamps differ from the source clock for {vid}")
                counts = {"rows": count, "truncated": sum(row["truncated"] for row in rows),
                          "clipped_tail": rows[-1]["end_s"] - rows[-1]["start_s"] < settings["window_s"],
                          "tail_frames": len(rows[-1]["sample_times_s"])}
            results[f"{vid}/{system}"] = {
                **counts, "directory": directory.as_posix(), "sha256": index.file_hashes,
                "hashed_content_files": len(raw["content_sha256"]), "completed_utc": index.meta.created_at,
                "metadata_written_utc": datetime.fromtimestamp((directory / "meta.json").stat().st_mtime,
                                                               timezone.utc).isoformat(),
                "published_by_utc": datetime.fromtimestamp(directory.parent.stat().st_mtime,
                                                          timezone.utc).isoformat(),
                "source_clock_offset_s": origin_offset,
                "timings_s": index.meta.timings_s, "stage_total_s": sum(index.meta.timings_s.values()),
                "local_peak_mib": index.meta.peak_memory_mib if system == "B3" else None,
                "worker_peak_mib": raw.get("caption_worker", raw).get("peak_memory_mib"),
                "embedding_worker": raw.get("embedding_worker"),
            }
    expected = len(ids) * len(CONFIGS)
    return {"verified_at_utc": datetime.now(timezone.utc).isoformat(), "verified": len(results),
            "expected": expected, "indexes": results, "selection_sha256": _file_hash(ROOT / "selection.json"),
            "independent_parity": independent_parity, "verified_source_fits": verified_fits}


def retry(frozen, ids):
    configs = {system: VisualConfig.model_validate_json(Path(info["path"]).read_bytes())
               for system, info in frozen["configs"].items()}
    videos = [VideoMetadata.model_validate(frozen["videos"][vid]["video"]) for vid in ids]
    before = verify(frozen, ids)
    if before["verified"] != before["expected"]:
        raise ValueError("Retry requires all requested indexes to have been published")

    def unexpected_inference(*args):
        raise ValueError("Retry attempted inference instead of reusing a validated index")

    build_indexes(ROOT, configs, tuple(configs), videos, remote=unexpected_inference)
    after = verify(frozen, ids)
    if after["indexes"] != before["indexes"]:
        raise ValueError("An index changed during the reuse check")
    _write_report(ROOT / ("origami-retry.json" if ids == IDS[:1] else "retry.json"),
                  {"reused": after["verified"], "selection_sha256": after["selection_sha256"],
                   "reused_at_utc": after["verified_at_utc"], "indexes": after["indexes"]})
    print(f"Reused {after['verified']}/{after['expected']} indexes")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("freeze", "verify", "retry", "snapshot"))
    parser.add_argument("--origami-only", action="store_true")
    parser.add_argument("--independent-parity", action="store_true")
    parser.add_argument("--label-source", type=Path)
    parser.add_argument("--confirm-frozen", action="store_true")
    args = parser.parse_args()
    if args.action == "snapshot" and not (args.label_source and args.confirm_frozen):
        parser.error("Snapshot requires --label-source and explicit --confirm-frozen after annotation freeze")
    frozen = selection(create=args.action == "freeze")
    ids = IDS[:1] if args.origami_only else IDS
    if args.action == "freeze":
        print(f"Frozen {len(IDS)} media inputs")
    elif args.action == "snapshot":
        freeze_labels(args.label_source, frozen)
        print("Verified 24 frozen labels across 4 development videos")
    elif args.action == "retry":
        retry(frozen, ids)
    else:
        report = verify(frozen, ids, independent_parity=args.independent_parity)
        _write_report(ROOT / ("origami-verification.json" if args.origami_only else "verification.json"), report)
        print(f"Verified {report['verified']}/{report['expected']} indexes")
        if report["verified"] != report["expected"]:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
