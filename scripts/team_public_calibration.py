"""Fit the frozen release on independently verified YTCommentQA originals."""

import argparse
from collections import Counter
import csv
from pathlib import Path
import re

from scripts import team_final_dev as release, team_final_inputs as inputs
from scripts.team_final_holdout import build_inputs, operating_point
from vi.eval.validate_labels import check_gold_window_bounds
from vi.schema import QueryLabel, SplitManifest, VideoMetadata
from vi.search.release import route_query
from vi.transcript_pilot import file_sha256, probe_media


DATASET = "ytcommentqa"
ANNOTATIONS_SHA = "b6cd61581c2e5e2e15b0ed8ee0bd6e6d45abdd5ba7af5558cf1d5f9bb0dcc368"
FIELDS = ("row_id", "video_id", "judgment", "reviewer", "full_with_sound", "start_s", "end_s", "evidence")
REQUIRED = {(route, answerable) for route in ("spoken", "visual", "mixed") for answerable in (True, False)}


def reviewed_labels(sheet, source):
    labels = []
    seen = set()
    with sheet.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        release.require(tuple(reader.fieldnames or ()) == FIELDS, "Unexpected review sheet columns")
        for line in reader:
            if not any(line.values()):
                continue
            release.require(set(line) == set(FIELDS) and None not in line.values(), "Malformed review row")
            row = {key: value.strip() for key, value in line.items()}
            qid = row["row_id"]
            release.require(qid in source and qid not in seen, f"Unknown or duplicate source row {qid}")
            seen.add(qid)
            item = source[qid]
            release.require(row["video_id"] == item["videoID"], f"Video ID mismatch for {qid}")
            status = row["judgment"]
            if status in {"", "ambiguous", "unavailable"}:
                continue
            release.require(status in {"positive confirmed", "answer found", "absent verified"}
                            and row["reviewer"] and row["evidence"], f"Incomplete review for {qid}")
            answerable = status != "absent verified"
            if answerable:
                bounds = [(float(row["start_s"]), float(row["end_s"]))]
            else:
                release.require(item["answerability"] == [0] and row["full_with_sound"] == "yes"
                                and not (row["start_s"] or row["end_s"]),
                                f"Negative {qid} requires full viewing with sound and no answer bounds")
                bounds = []
            labels.append(QueryLabel(video_id=item["videoID"], qid=qid, query=item["question"],
                                     answerable=answerable, gold_windows=bounds,
                                     neg_type=None if answerable else "near_miss",
                                     author="YTCommentQA", verifier=row["reviewer"]))
    return labels


def media_inputs(labels, source_dir):
    inventory = inputs.read(source_dir / "shortlist-media.json")
    release.require(inventory["annotations_sha256"] == ANNOTATIONS_SHA, "Media inventory release mismatch")
    entries = {(entry["row_id"], entry["video_id"]): entry for entry in inventory["videos"]}
    release.require(all((q.qid, q.video_id) in entries for q in labels),
                    "A reviewed row is missing from the acquisition inventory")
    videos, audio = {}, {}
    for vid in sorted({q.video_id for q in labels}):
        path = source_dir / f"{vid}.mp4"
        metadata = inputs.read(path.with_suffix(".info.json"))
        release.require(metadata["id"] == vid and metadata["webpage_url"] == f"https://www.youtube.com/watch?v={vid}",
                        f"Original source identity mismatch for {vid}")
        duration, audio[vid] = probe_media(path)
        release.require(abs(duration - metadata["duration"]) <= 1.0, f"Original duration mismatch for {vid}")
        digest = file_sha256(path)
        release.require(all(entries[q.qid, vid]["sha256"] == digest
                            for q in labels if q.video_id == vid),
                        f"Reviewed media changed for {vid}")
        videos[vid] = VideoMetadata(video_id=vid, path=path.as_posix(), duration_s=duration,
                                    sha256=digest, dataset=DATASET, split="cal")
    return videos, audio


def route_counts(labels, audio):
    return Counter((route_query(q.query, speech=audio[q.video_id], frames=True)[1], q.answerable)
                   for q in labels)


def fit(args, labels, videos, protocol, protocol_hash, review_hash):
    release.require(args.reserved is not None, "Fit requires the custodian's reserved identity inventory")
    reserved_hash = file_sha256(args.reserved)
    reserved = inputs.read(args.reserved)
    release.require(isinstance(reserved.get("verified_by"), str) and reserved["verified_by"].strip()
                    and isinstance(reserved.get("video_ids"), list) and reserved["video_ids"]
                    and all(isinstance(vid, str) and vid.strip() for vid in reserved["video_ids"])
                    and isinstance(reserved.get("media_sha256"), list) and reserved["media_sha256"]
                    and all(isinstance(digest, str) and re.fullmatch(r"[0-9a-f]{64}", digest)
                            for digest in reserved["media_sha256"]),
                    "Reserved inventory needs verifier, source IDs and media hashes")
    media_hashes = {vid: v.sha256 for vid, v in videos.items()}
    release.require(not (videos.keys() & set(reserved["video_ids"]))
                    and not (set(media_hashes.values()) & set(reserved["media_sha256"])),
                    "Calibration source identity overlaps reserved media")
    manifest = SplitManifest(
        dataset=DATASET, seed=0, sampling_convention="independently reviewed YTCommentQA subset",
        split_counts=dict(dev=0, cal=len(videos), test=0, total=len(videos)),
        records=[dict(dataset=DATASET, video_id=vid, split="cal",
                      source=f"https://www.youtube.com/watch?v={vid}") for vid in videos],
    )
    args.out.mkdir(parents=True, exist_ok=True)
    attestation = build_inputs(protocol, [Path(v.path) for v in videos.values()], args.out,
                               dataset=DATASET, split="cal")
    release.require(all(videos[vid].model_dump() == item["video"] for vid, item in attestation.items()),
                    "Indexed media differs from the reviewed source inventory")
    effective = route_counts(labels, {vid: item["inputs"]["B1"]["status"] == "speech"
                                     and item["inputs"]["B1"]["count"] > 0
                                     for vid, item in attestation.items()})
    release.require(REQUIRED <= effective.keys(), "Indexed calibration inputs lack a required route and class")
    searches = release.LocalSearches(protocol, {"videos": attestation}, args.out, allow_reserved=True)
    thresholds, results, scores = {}, {}, {}
    cutoff = protocol["metrics"]["iou_cutoff"]
    for variant in release.SYSTEMS:
        predictions = {release.key_for(q): result for q, (result, _) in zip(
            labels, release.infer(searches, [(q.video_id, q.query) for q in labels], variant), strict=True)}
        fitted = release.fit_threshold(labels, predictions, manifest, reserved["media_sha256"], media_hashes)
        thresholds[variant] = fitted["threshold"]
        results[variant] = operating_point(labels, predictions, thresholds[variant], cutoff)
        scores[variant] = [{"key": key, "result": value.model_dump(exclude={"timings_ms"})}
                           for key, value in predictions.items()]
    release.require(file_sha256(args.review) == review_hash and file_sha256(args.reserved) == reserved_hash,
                    "Review or reserved inventory changed during calibration")
    release.immutable(args.out / "calibration.json", {
        "status": "validated", "protocol_sha256": protocol_hash, "thresholds": thresholds,
        "annotations_sha256": ANNOTATIONS_SHA, "review_sha256": review_hash,
        "reserved_sha256": reserved_hash, "manifest": manifest.model_dump(),
        "media_inventory_sha256": file_sha256(args.source / "shortlist-media.json"),
        "source_rows": [q.qid for q in labels], "videos": attestation, "operating_points": results,
        "predictions": scores,
    })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("check", "fit"))
    parser.add_argument("--source", type=Path, default=Path("index/public-calibration/ytcommentqa"))
    parser.add_argument("--review", type=Path, required=True)
    parser.add_argument("--reserved", type=Path)
    parser.add_argument("--protocol", type=Path, default=inputs.OUT / "protocol.json")
    parser.add_argument("--out", type=Path, default=Path("index/public-calibration/ytcommentqa/release-fit"))
    args = parser.parse_args()
    annotations = args.source / "dataset.json"
    release.require(file_sha256(annotations) == ANNOTATIONS_SHA, "YTCommentQA annotation release changed")
    review_hash = file_sha256(args.review)
    labels = reviewed_labels(args.review, inputs.read(annotations))
    videos, audio = media_inputs(labels, args.source)
    check_gold_window_bounds(labels, videos)
    counts = route_counts(labels, audio)
    for route, answerable in sorted(REQUIRED):
        print(f"{route} {'positive' if answerable else 'negative'}: {counts[route, answerable]}", flush=True)
    missing = sorted(REQUIRED - counts.keys())
    if args.stage == "check":
        print(f"Eligible reviewed rows: {len(labels)}. Missing provisional route/class cells: {missing}")
        return
    release.require(not missing, f"Missing provisional route/class cells: {missing}")
    protocol, protocol_hash, _ = release.protocol_at(args.protocol)
    fit(args, labels, videos, protocol, protocol_hash, review_hash)


if __name__ == "__main__":
    main()
