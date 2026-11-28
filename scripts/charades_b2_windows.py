"""Replay and evaluate rank-one playback windows on the frozen Charades development slice."""

import argparse
from collections import Counter
from importlib.metadata import version
import math
from pathlib import Path
from random import Random
from statistics import median
import sys

import numpy as np

from scripts.charades_inputs import ROOT
from scripts.verify_charades_results import ensure, read
from vi.eval.metrics import temporal_iou
from vi.eval.run_eval import _write_report
from vi.eval.transcript_eval import VideoDraws, key_for
from vi.eval.validate_labels import load_labels_from_jsonl, validate_labels_and_indexes
from vi.eval.visual_eval import fit_path, frozen_fit, prepare, visual_configs
from vi.manifest import verify_manifest_integrity
from vi.schema import SplitManifest
from vi.search.b2_playback import fixed_window, neighbor_window
from vi.search.index import _file_hash
from vi.search.settings import FIXTURE_SETTINGS
from vi.search.visual_models import query_cache_identity
from vi.search.windows import standardize_bins

REFERENCE = "results/full-8c48622d52fb5ba9-a7f93ea7d0b3a210"
FRAME_CONFIG = "config-47e36134ae570a28.json"
PAIRS = (("fixed", "original"), ("neighbor", "original"), ("neighbor", "fixed"),
         ("fixed", "B0"), ("neighbor", "B0"))


def endpoint_stops(bins, window, cutoff):
    left, right = int(window.start_s), math.ceil(window.end_s)
    stops = []
    for position in (left - 1, right):
        if not 0 <= position < len(bins):
            stops.append("media_boundary")
        elif not np.isfinite(bins[position]):
            stops.append("uncovered_bin")
        else:
            ensure(bins[position] <= cutoff, "Covered endpoint passes strict original cutoff")
            stops.append("score_cutoff")
    return stops


def replay(root, output):
    reference = root / REFERENCE
    verification_path = reference / "verification.json"
    verified = read(verification_path)
    report_paths = {}
    for name, digest in verified["reports"].items():
        path = root / "results/charades-sta/dev_B0.json" if Path(name).name == "dev_B0.json" else (
            reference / "charades-sta" / Path(name).name
        )
        ensure(_file_hash(path) == digest, f"Published report hash mismatch: {path}")
        report_paths[path.name] = path
    combined_path, = (path for name, path in report_paths.items() if name.startswith("dev_B0,"))
    combined = read(combined_path)
    b0, b2, b3 = (combined["system_reports"][system] for system in ("B0", "B2", "B3"))
    label_path = root / "queries_dev.jsonl"
    manifest_path = root / "manifest.json"
    frozen_path = root / "inputs.json"
    audit_path = root / "annotation-audit.json"
    frozen, audit = read(frozen_path), read(audit_path)
    manifest_hash, label_hash = map(_file_hash, (manifest_path, label_path))
    ensure(manifest_hash == combined["manifest_sha256"] == frozen["manifest_sha256"], "Manifest mismatch")
    ensure(label_hash == combined["label_sha256"] == frozen["labels_sha256"], "Label mismatch")
    manifest = SplitManifest.model_validate_json(manifest_path.read_bytes())
    verify_manifest_integrity(manifest)
    ids = sorted(row.video_id for row in manifest.records if row.split == "dev")
    labels = sorted(load_labels_from_jsonl(label_path), key=key_for)
    keys = [key_for(q) for q in labels]
    ensure(ids == combined["video_ids"] == sorted(frozen["videos"]) and len(ids) == 30
           and len(keys) == 70 and all(q.answerable for q in labels)
           and [list(key) for key in keys] == combined["query_keys"], "Frozen population mismatch")
    directories = {video: root / "indexes" / video for video in ids}
    videos = validate_labels_and_indexes(labels, directories)
    label_by_key = dict(zip(keys, labels, strict=True))
    ensure(not audit["errors"] and len(audit["corrections"]) == 12, "Expected 12 audited clips")
    for clip in audit["corrections"]:
        video = clip["video_id"]
        gold = label_by_key[video, f"sta-{clip['row']:05d}"].gold_windows
        ensure(clip["reason"] == "clip_to_media_end" and clip["released_end"] > clip["end"]
               and videos[video].duration_s == clip["end"] and (clip["start"], clip["end"]) in gold,
               f"Audited clipping mismatch: {clip}")

    config_path = root / FRAME_CONFIG
    config = visual_configs([config_path])["B2"]
    cache_dir = root / "query-vectors"
    _, cache_name = query_cache_identity(config, [q.query for q in labels])
    cache_path = cache_dir / f"{cache_name}.json"
    ensure(_file_hash(cache_path) == b2["fit"]["population"]["query_encoder"]["query_cache_sha256"],
           "Saved pinned SigLIP query vectors differ from published provenance")
    searches, indexes, population, _ = prepare(
        config, labels, directories, videos, manifest_hash=manifest_hash, label_hash=label_hash,
        query_cache=cache_dir,
    )
    stats_path = fit_path(root / "fits/full", "B2", population)
    ensure(indexes == b2["indexes"] and frozen_fit(stats_path, searches, population) == b2["fit"],
           "Reopened indexes or frozen fit differ from published provenance")
    records = []
    stop_counts = Counter()
    short_stops = Counter()
    max_error = Counter()
    for label, saved, audit_row, random_row in zip(
        labels, b2["predictions"], verified["queries"], b0["trial_means_r1_iou0.5"], strict=True,
    ):
        key = key_for(label)
        ensure(list(key) == audit_row["key"] and all(
            (row["video_id"], row["qid"]) == key for row in (saved, random_row)
        ) and [list(w) for w in label.gold_windows] == audit_row["gold_windows"], f"Query mismatch: {key}")
        ensure(random_row["trial_mean"] == audit_row["B0_trial_hits"] / b0["trial_count"],
               f"B0 mean mismatch: {key}")
        search = searches[label.video_id]
        bins, support, _ = search.project(label.query)
        ensure(len(support) == len(search.index.frames), f"Multiple frame rows in a bin: {key}")
        candidates = search.rank_projection(bins, support)
        anchor = None
        for current, original in zip(candidates, saved["results"], strict=True):
            now = current.model_dump()
            for name, actual, expected in (
                ("window_score", now["score"], original["score"]),
                ("frame_score", now["path_scores"]["frame"], original["path_scores"]["frame"]),
            ):
                error = abs(actual - expected)
                max_error[name] = max(max_error[name], error)
                ensure(error <= 1e-12, f"Replay score mismatch: {key}, {name}")
            ensure((current.start_s, current.end_s, now["evidence"]) ==
                   (original["start_s"], original["end_s"], original["evidence"]),
                   f"Replay interval/evidence mismatch: {key}")
            if anchor is None:
                frame_name = Path(original["evidence"]["frames"][0]).name
                anchor = next(frame for frame in support.values() if Path(frame.jpg_path).name == frame_name)
        top = candidates[0]
        ensure(saved["route"] == "frame" and not saved["abstained"]
               and saved["confidence"] == saved["results"][0]["path_scores"]["frame"]
               and anchor.t_s == audit_row["B2"]["top_frame_time_s"]
               and saved["results"][0] == audit_row["B2"]["top"], f"Published top frame mismatch: {key}")
        standardized = standardize_bins(bins, search.standardization)
        start, end = int(top.start_s), math.ceil(top.end_s)
        seed = next(i for i in range(start, end) if standardized[i] == top.score)
        cutoff = FIXTURE_SETTINGS.alpha * top.score
        stops = endpoint_stops(standardized, top, cutoff)
        stop_counts.update(stops)
        if end - start == 1:
            short_stops.update(stops)
        frame_bin = math.floor(anchor.t_s)
        ensure(support[frame_bin] == anchor and top.start_s <= anchor.t_s < top.end_s,
               f"Frame does not support replayed top window: {key}")
        records.append({
            "key": key, "query": label.query, "gold_windows": label.gold_windows,
            "duration_s": search.index.video.duration_s, "B0": random_row["trial_mean"],
            "original": saved["results"][0], "anchor": anchor.model_dump(), "seed_bin": seed,
            "cutoff": cutoff, "endpoint_stops": stops, "B3_iou": audit_row["B3"]["iou"],
            "bins": [
                None if i not in support else {"frame_id": support[i].frame_id, "t_s": support[i].t_s,
                                               "raw": float(bins[i]), "z": float(standardized[i])}
                for i in range(len(bins))
            ],
        })
    b2_audit = [row["B2"] for row in verified["queries"]]
    ensure(sum(round(row["B0"] * 1000) for row in records) == verified["trial_hits"] == 8887
           and b0["trial_count"] == verified["trials_per_query"] == 1000
           and sum(row["hit"] for row in b2_audit) == 1
           and median(row["original"]["end_s"] - row["original"]["start_s"] for row in records) == 1
           and sum(row["top_frame_inside_gold"] for row in b2_audit) == 39
           and sum(row["length_only_iou_ceiling"] < 0.5 for row in b2_audit) == 65
           and all(row["length_only_iou_ceiling"] < 0.5 for row in b2_audit if row["top_frame_inside_gold"])
           and sum(row["B3_iou"] >= 0.5 for row in records) ==
           b3["retrieval"]["raw"]["R@1_iou0.5"]["hits"] == 15, "Published outcomes differ")
    source_paths = [verification_path, *report_paths.values(), label_path, manifest_path, frozen_path,
                    audit_path, config_path, cache_path, stats_path]
    _write_report(output, {
        "inputs_sha256": {path.as_posix(): _file_hash(path) for path in source_paths},
        "frame_index_sha256": {video: info["artifact_sha256"] for video, info in indexes.items()},
        "query_encoder": population["query_encoder"], "scoring": population["scoring"],
        "standardization": b2["fit"]["standardization"],
        "runtime": {"python": sys.version.split()[0], **{pkg: version(pkg) for pkg in ("numpy", "scipy")}},
        "score_absolute_tolerance": 1e-12, "max_score_abs_error": dict(max_error),
        "diagnostics": {
            "original_stops": dict(stop_counts), "single_bin_stops": dict(short_stops),
            "single_bin_windows": sum(math.ceil(r["original"]["end_s"]) - r["original"]["start_s"] == 1
                                      for r in records),
            "nonpositive_peaks": sum(r["cutoff"] <= 0 for r in records),
            "clipped_original_windows": sum(r["original"]["end_s"] == r["duration_s"]
                                            and r["duration_s"] % 1 != 0 for r in records),
            "uncovered_bins_by_video": {
                video: [i for i, b in enumerate(next(r["bins"] for r in records if r["key"][0] == video))
                        if b is None] for video in ids
            },
        },
        "queries": records,
    })
    print(f"Replayed {len(records)} B2 rankings across {len(ids)} videos: {output}")


def video_folds(ids, count, seed):
    shuffled = sorted(set(ids))
    size, remainder = divmod(len(shuffled), count)
    ensure(size and not remainder, "Expected equally sized nonempty video folds")
    Random(seed).shuffle(shuffled)
    return [shuffled[i:i + size] for i in range(0, len(shuffled), size)]


def pick_setting(options, fitting, intervals):
    """Tie toward the smaller setting after comparing only the fitting queries."""
    hits = {option: sum(best_iou(intervals[option][key], gold) >= 0.5
                        for key, gold in fitting.items()) for option in options}
    return min(hits, key=lambda option: (-hits[option], option)), hits


def fit_fold(held, gold_by_key, grid):
    fitting = {key: gold for key, gold in gold_by_key.items() if key[0] not in held}
    choices = {}
    for method, intervals in grid.items():
        picked, hits = pick_setting(intervals, fitting, intervals)
        choices[method] = {"selected": picked, "training_hits": [
            {"parameter": value, "hits": count} for value, count in hits.items()
        ]}
    return len(fitting), choices


def best_iou(interval, gold):
    return max(temporal_iou(interval, window) for window in gold)


def checked_interval(interval, row):
    start, end = interval
    anchor = row["anchor"]["t_s"]
    ensure(math.isfinite(start) and math.isfinite(end) and
           0 <= start <= anchor < end <= row["duration_s"], f"Invalid interval for {row['key']}")
    return interval


def evaluate(output_dir):
    spec_path = output_dir / "spec.json"
    replay_path = output_dir / "replay.json"
    spec, frozen = read(spec_path), read(replay_path)
    rows = frozen["queries"]
    folds = video_folds((row["key"][0] for row in rows), spec["fold_count"], spec["fold_seed"])
    membership = {video: number for number, held in enumerate(folds, 1) for video in held}
    ensure(len(rows) == 70 and len(membership) == 30 and len(folds) == 5,
           "Expected 70 queries and five folds of six videos")
    options = {"fixed": spec["fixed_width_s"], "neighbor": spec["neighbor_logit_margin"]}
    grid = {method: {value: {} for value in values} for method, values in options.items()}
    for row in rows:
        key = tuple(row["key"])
        anchor, duration = row["anchor"]["t_s"], row["duration_s"]
        raw = np.array([item["raw"] if item else np.nan for item in row["bins"]])
        for width in options["fixed"]:
            grid["fixed"][width][key] = checked_interval(fixed_window(anchor, duration, width), row)
        for margin in options["neighbor"]:
            grid["neighbor"][margin][key] = checked_interval(neighbor_window(anchor, duration, raw, margin), row)

    fold_choices = {}
    gold_by_key = {tuple(row["key"]): row["gold_windows"] for row in rows}
    for number, held in enumerate(folds, 1):
        fitting_count, choices = fit_fold(set(held), gold_by_key, grid)
        fold_choices[number] = {"held_out": held, "fitting": sorted(set(membership) - set(held)),
                                "fitting_query_count": fitting_count, "choices": choices}

    predictions = []
    for row in rows:
        key = tuple(row["key"])
        fold = membership[key[0]]
        chosen = fold_choices[fold]["choices"]
        original = row["original"]
        intervals = {"original": (original["start_s"], original["end_s"]),
                     **{method: grid[method][choice["selected"]][key] for method, choice in chosen.items()}}
        anchor = row["anchor"]["t_s"]
        gold = row["gold_windows"]
        by_method = {}
        for method, interval in intervals.items():
            checked_interval(interval, row)
            length = interval[1] - interval[0]
            ceiling = max(min(length, hi - lo) / max(length, hi - lo) for lo, hi in gold)
            iou = best_iou(interval, gold)
            by_method[method] = {
                "interval": interval, "iou": iou, "hit": iou >= 0.5, "duration_s": length,
                "length_only_iou_ceiling": ceiling,
            }
        centered = fixed_window(anchor, row["duration_s"], by_method["neighbor"]["duration_s"])
        oracle = max((hi - lo) / (max(hi, anchor) - min(lo, anchor)) for lo, hi in gold)
        predictions.append({
            **{name: row[name] for name in ("key", "query", "duration_s", "gold_windows", "anchor", "B0")},
            "fold": fold, "frozen_scores": {"window": original["score"], "frame": original["path_scores"]["frame"]},
            "anchor_inside_gold": any(lo <= anchor < hi for lo, hi in gold),
            "original": by_method["original"], "fixed": by_method["fixed"], "neighbor": by_method["neighbor"],
            "diagnostics": {"neighbor_width_centered_interval": centered,
                            "neighbor_width_centered_iou": best_iou(centered, gold),
                            "anchor_retaining_iou_supremum": oracle},
        })

    metrics = {}
    for method in ("original", *options):
        hits = sum(row[method]["hit"] for row in predictions)
        metrics[method] = {
            "hits": hits, "recall": hits / len(rows),
            "mean_iou": sum(row[method]["iou"] for row in predictions) / len(rows),
            "median_duration_s": median(row[method]["duration_s"] for row in predictions),
            "length_precludes_hit": sum(row[method]["length_only_iou_ceiling"] < 0.5 for row in predictions),
            "hits_inside": sum(row[method]["hit"] and row["anchor_inside_gold"] for row in predictions),
            "hits_outside": sum(row[method]["hit"] and not row["anchor_inside_gold"] for row in predictions),
            "gains_vs_original": [r["key"] for r in predictions if r[method]["hit"] and not r["original"]["hit"]],
            "losses_vs_original": [r["key"] for r in predictions if not r[method]["hit"] and r["original"]["hit"]],
        }
    label_path, = (Path(path) for path in frozen["inputs_sha256"] if Path(path).name == "queries_dev.jsonl")
    ensure(_file_hash(label_path) == frozen["inputs_sha256"][label_path.as_posix()],
           "Labels changed after the replay")
    labels = load_labels_from_jsonl(label_path)
    draws = VideoDraws(labels, spec["bootstrap_draws"], spec["bootstrap_seed"])
    values = {method: {tuple(r["key"]): float(r[method]["hit"]) for r in predictions} for method in metrics}
    values["B0"] = {tuple(r["key"]): r["B0"] for r in predictions}
    paired = {
        f"{left}_minus_{right}": draws.summarize({
            key: value - values[right][key] for key, value in values[left].items()
        }) for left, right in PAIRS
    }
    _write_report(output_dir / "out-of-fold.json", {
        "spec": spec, "inputs_sha256": {**frozen["inputs_sha256"],
                                       **{path.as_posix(): _file_hash(path) for path in (spec_path, replay_path)}},
        "implementation_sha256": {
            name: _file_hash(Path(name)) for name in (
                "scripts/charades_b2_windows.py", "vi/search/b2_playback.py", "vi/search/frame_search.py",
            )
        },
        "runtime": frozen["runtime"], "queries": predictions, "fold_membership": membership,
        "fold_choices": fold_choices, "metrics": metrics, "paired": paired,
        "anchor_inside_gold_count": sum(r["anchor_inside_gold"] for r in predictions),
    })
    print(f"Scored {len(predictions)} out-of-fold predictions per method: {output_dir / 'out-of-fold.json'}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["replay", "evaluate"])
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "b2-window-growth")
    args = parser.parse_args()
    if args.stage == "replay":
        replay(args.root, args.output_dir / "replay.json")
    else:
        evaluate(args.output_dir)


if __name__ == "__main__":
    main()
