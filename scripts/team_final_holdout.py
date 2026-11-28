"""Prepare and score the frozen release in the held-out custodian's workspace."""

import argparse
from collections import Counter
from datetime import datetime, timezone
from importlib.metadata import version
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from scripts import team_final_dev as release, team_final_inputs as inputs
from vi.eval.validate_labels import (
    check_gold_window_bounds, check_unique_query_keys, check_video_coverage, load_labels_from_jsonl,
)
from vi.manifest import verify_manifest_integrity
from vi.schema import IndexMeta, SplitManifest, VideoMetadata
from vi.transcript_pilot import file_sha256, index_audio, probe_media, write_index

ORIGINALS = (
    "ac-02-skate-paris.webm", "ac-08-farm-drive.ogv", "mx-03-desert-painter.webm",
    "mx-10-whiskers.webm", "sp-02-pale-red-dot.webm", "sp-04-jimmy-wales.ogv",
)


def build_inputs(protocol, media_paths, out, *, dataset, split):
    """Build pinned B1/B2 indexes from explicit originals, before loading labels."""
    import torch

    torch.set_num_threads(4)
    nmsqa = inputs.nmsqa
    release.require(protocol["encoders"] == {**inputs.REVISIONS,
                    "siglip": inputs.B2_CONFIG.revisions["siglip"]}, "Builder revisions changed")
    metadata = {}
    for path in media_paths:
        duration, has_audio = probe_media(path)
        video = VideoMetadata(video_id=path.stem, path=path.as_posix(), duration_s=duration,
                              sha256=file_sha256(path), dataset=dataset, split=split)
        metadata[video.video_id] = (video, has_audio)
    release.require(len(metadata) == len(media_paths), "Duplicate media video IDs")
    release.require(len({video.sha256 for video, _ in metadata.values()}) == len(metadata),
                    "Duplicate media content")
    frame_config = inputs.B2_CONFIG
    frame_paths = {vid: frame_config.directory(out / "indexes" / vid, video)
                   for vid, (video, _) in metadata.items()}
    missing_frames = []
    for vid, (video, _) in metadata.items():
        if frame_paths[vid].is_dir():
            continue
        # Public calibration may reuse a GPU-built index with the same pinned configuration.
        gpu_path = frame_config.model_copy(update={"device": "cuda"}).directory(out / "indexes" / vid, video)
        if (dataset, split) == ("ytcommentqa", "cal") and gpu_path.is_dir():
            frame_paths[vid] = gpu_path
        else:
            missing_frames.append(video)
    if missing_frames:
        inputs.build_indexes(out, {"B2": frame_config}, ["B2"], missing_frames, allow_reserved=True)
    parent = out / "transcripts"
    parent.mkdir(exist_ok=True)
    config_hash = nmsqa.config_digest(nmsqa.indexing_config())
    encoder = release.SpeechEncoder(nmsqa.QWEN_REV)
    recognize = None
    result = {}
    for vid, (video, has_audio) in metadata.items():
        path = Path(video.path)
        b1 = parent / vid
        if not b1.exists():
            if has_audio:
                if recognize is None:
                    recognize = nmsqa.transcriber()
                nmsqa.build_index(path, b1, video, recognize, encoder.load(), config_hash)
            else:
                passages, timeline = index_audio(path, video.duration_s, False, None)
                packages = ("faster-whisper", "sentence-transformers", "numpy")
                meta = IndexMeta(video_id=vid, synthetic=False,
                                 models={"whisper": nmsqa.WHISPER, "text_embed": nmsqa.MODEL_ID},
                                 revisions=inputs.REVISIONS, config_hash=config_hash,
                                 library_versions={pkg: version(pkg) for pkg in packages},
                                 created_at=datetime.now(timezone.utc).isoformat())
                with TemporaryDirectory(dir=parent) as scratch:
                    stage = Path(scratch) / "index"
                    vectors = np.empty((0, nmsqa.MODEL_DIMENSION), dtype=np.float32)
                    write_index(stage, video, passages, vectors, meta, timeline)
                    stage.rename(b1)
        b2 = frame_paths[vid]
        artifacts = {system: inputs.artifact(vid, video, system, index_path, allow_reserved=True)
                     for system, index_path in (("B1", b1), ("B2", b2))}
        release.require(artifacts["B1"]["config_hash"] == config_hash, f"{vid}: speech settings changed")
        result[vid] = {"video": video.model_dump(), "inputs": artifacts}
    return result


def operating_point(labels, results, threshold, cutoff):
    """Count decisions against rank-one localization, using inclusive acceptance."""
    release.check_prediction_keys(labels, results)
    counts = Counter(false_answers=0, false_abstentions=0, accepted_correct_hits=0,
                     positives=0, negatives=0, raw_hits=0)
    routes = Counter()
    for label in labels:
        result = results[release.key_for(label)]
        accepted = bool(result.results) and not result.abstained and result.confidence >= threshold
        hit = label.answerable and release.top_iou(label, result.results[:1]) >= cutoff
        counts["positives" if label.answerable else "negatives"] += 1
        counts["raw_hits"] += hit
        counts["false_answers"] += not label.answerable and accepted
        counts["false_abstentions"] += label.answerable and not accepted
        counts["accepted_correct_hits"] += hit and accepted
        routes[result.route, label.answerable] += 1
    return {**counts, "route_label_counts": [
        {"route": route, "answerable": answerable, "count": count}
        for (route, answerable), count in sorted(routes.items())
    ]}


def heldout_labels(path, videos):
    labels = sorted(load_labels_from_jsonl(path), key=release.key_for)
    release.check_unique_query_keys(labels)
    release.check_video_coverage(labels, list(videos))
    release.check_gold_window_bounds(labels, videos)
    expected = Counter({(vid, positive): count for vid in videos
                        for positive, count in ((True, 4), (False, 2))})
    release.require(Counter((q.video_id, q.answerable) for q in labels) == expected,
                    "Expected four positives and two negatives on each held-out video")
    for vid in videos:
        release.require(all(q.answerable == (q.qid in {"q01", "q02", "q03", "q04"})
                            for q in labels if q.video_id == vid)
                        and {q.qid for q in labels if q.video_id == vid}
                        == {f"q{i:02}" for i in range(1, 7)}, f"{vid}: invalid question assignment")
        checked = [q for q in labels if q.video_id == vid and q.author and q.verifier
                   and q.author.strip() and q.verifier.strip()
                   and q.author.strip().casefold() != q.verifier.strip().casefold()]
        release.require(Counter(q.answerable for q in checked)[False] == 2
                        and any(q.answerable for q in checked)
                        and any(q.qid == "q05" and q.neg_type == "near_miss" for q in checked),
                        f"{vid}: missing independent label verification")
    release.require(all(q.query.strip() and not q.late for q in labels), "Invalid held-out label metadata")
    return labels


def heldout_manifest():
    manifest = SplitManifest.model_validate_json(inputs.MANIFEST.read_bytes())
    verify_manifest_integrity(manifest)
    ids = {Path(name).stem for name in ORIGINALS}
    release.require(ids <= {r.video_id for r in manifest.records if r.split == "test"},
                    "Held-out assignment differs from the team test split")
    return ids


def run(args, protocol, protocol_hash, ids):
    attestation_path = args.out / "heldout-inputs.json"
    attestation = inputs.read(attestation_path)
    freeze = inputs.read(args.freeze)
    variant, threshold = freeze["variant"], freeze["threshold"]
    for key, expected in {
        "protocol_sha256": protocol_hash,
        "inputs_sha256": file_sha256(attestation_path),
        "labels_sha256": file_sha256(args.labels),
        "calibration_sha256": file_sha256(args.calibration),
    }.items():
        release.require(freeze[key] == expected, f"Freeze mismatch: {key}")
    calibration = inputs.read(args.calibration)
    thresholds = calibration["thresholds"]
    release.require(calibration["protocol_sha256"] == protocol_hash
                    and calibration["status"] == "validated"
                    and set(thresholds) == set(release.SYSTEMS)
                    and all(type(value) in (float, int) and 0 <= value <= 1
                            for value in thresholds.values())
                    and variant in release.SYSTEMS and type(threshold) in (float, int)
                    and thresholds[variant] == threshold,
                    "Frozen release requires a validated public threshold")
    release.require(attestation["protocol_sha256"] == protocol_hash
                    and set(attestation["videos"]) == ids
                    and attestation["manifest_sha256"] == file_sha256(inputs.MANIFEST),
                    "Held-out input provenance changed")
    videos = {vid: VideoMetadata.model_validate(row["video"]) for vid, row in attestation["videos"].items()}
    release.require(all(v.video_id == vid and v.dataset == "team" and v.split == "test"
                        for vid, v in videos.items()), "Invalid held-out video metadata")
    labels = heldout_labels(args.labels, videos)
    report_path = args.out / "heldout-report.json"
    lock = args.out / ".heldout-running"
    lock.mkdir()
    try:
        release.require(not report_path.exists(), "The held-out report already exists")
        searches = release.LocalSearches(protocol, attestation, args.out, allow_reserved=True)
        predicted = release.infer(searches, [(q.video_id, q.query) for q in labels], variant)
        results = {release.key_for(q): result for q, (result, _) in zip(labels, predicted, strict=True)}
        cutoff = protocol["metrics"]["iou_cutoff"]
        per_video = {}
        for vid in videos:
            subset = [q for q in labels if q.video_id == vid]
            per_video[vid] = operating_point(subset, {release.key_for(q): results[release.key_for(q)]
                                                     for q in subset}, threshold, cutoff)
        release.immutable(report_path, {
            "freeze_sha256": file_sha256(args.freeze), "freeze": freeze, "iou_cutoff": cutoff,
            "counts": operating_point(labels, results, threshold, cutoff), "per_video": per_video,
            "predictions": [{"key": key, "result": result.model_dump()} for key, result in results.items()],
        })
    finally:
        lock.rmdir()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("prepare", "run"))
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--media", type=Path)
    parser.add_argument("--freeze", type=Path)
    parser.add_argument("--calibration", type=Path)
    parser.add_argument("--labels", type=Path)
    args = parser.parse_args()
    protocol, protocol_hash, _ = release.protocol_at(args.protocol)
    ids = heldout_manifest()
    os.environ.setdefault("HF_HOME", str(Path("index/pilot-model-cache").resolve()))
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    if args.stage == "prepare":
        if not args.media:
            parser.error("prepare requires --media")
        args.out.mkdir(parents=True, exist_ok=True)
        videos = build_inputs(protocol, [args.media / name for name in ORIGINALS],
                              args.out, dataset="team", split="test")
        release.immutable(args.out / "heldout-inputs.json", {
            "protocol_sha256": protocol_hash, "manifest_sha256": file_sha256(inputs.MANIFEST),
            "videos": videos,
        })
    else:
        if not (args.freeze and args.calibration and args.labels):
            parser.error("run requires --freeze, --calibration and --labels")
        run(args, protocol, protocol_hash, ids)


if __name__ == "__main__":
    main()
