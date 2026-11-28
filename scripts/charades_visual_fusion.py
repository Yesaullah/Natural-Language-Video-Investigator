"""Compare equal-weight visual fusion with frozen Charades development baselines."""

import argparse
import json
from itertools import combinations
from pathlib import Path

import numpy as np

from vi.eval.metrics import temporal_iou
from vi.eval.run_eval import _write_report
from vi.eval.transcript_eval import VideoDraws, key_for
from vi.eval.validate_labels import load_labels_from_jsonl, validate_labels_and_indexes
from vi.eval.visual_eval import fit_path, frozen_fit, prepare, visual_configs
from vi.search.fusion import fuse_visual_timelines
from vi.search.index import _file_hash
from vi.search.settings import FIXTURE_SETTINGS
from vi.search.windows import extract_windows, standardize_bins


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("index/charades-sta-dev"))
    args = parser.parse_args()
    root = args.root
    reference_dir = root / "b2-playback-cli-verification/charades-sta"
    reference_path, = reference_dir.glob("dev_B0,B2,B3_playback-fixed-8s-*.json")
    reference = json.loads(reference_path.read_bytes())
    manifest_hash = _file_hash(root / "manifest.json")
    label_path = root / "queries_dev.jsonl"
    label_hash = _file_hash(label_path)
    labels = sorted(load_labels_from_jsonl(label_path), key=key_for)
    keys = [key_for(label) for label in labels]
    if (
        len(keys) != 70 or len(set(keys)) != 70 or not all(label.answerable for label in labels)
        or [list(key) for key in keys] != reference["query_keys"]
        or manifest_hash != reference["manifest_sha256"] or label_hash != reference["label_sha256"]
    ):
        raise ValueError("Charades development inputs differ from the frozen comparison")
    directories = {video: root / "indexes" / video for video in reference["video_ids"]}
    videos = validate_labels_and_indexes(labels, directories)
    config_paths = [root / name for name in ("config-47e36134ae570a28.json", "config-0e837fb426ee865b.json")]
    configs = visual_configs(config_paths)
    searches = {}
    for system in ("B2", "B3"):
        models, indexes, population, _ = prepare(
            configs[system], labels, directories, videos, manifest_hash=manifest_hash,
            label_hash=label_hash, query_cache=root / "query-vectors",
        )
        fit = frozen_fit(fit_path(root / "fits/full", system, population), models, population)
        saved = reference["system_reports"][system]
        if fit != saved["fit"] or indexes != saved["indexes"]:
            raise ValueError(f"{system} fit or index provenance differs from the saved run")
        searches[system] = models

    rows = []
    ious = {system: {} for system in ("B2", "B3", "fusion")}
    for label in labels:
        video, qid = key_for(label)
        frame, caption = (searches[system][video] for system in ("B2", "B3"))
        raw_frame, frames, _ = frame.project(label.query)
        raw_caption, _ = caption.project(label.query)
        frame_bins = standardize_bins(raw_frame, frame.standardization)
        caption_bins = standardize_bins(raw_caption, caption.standardization)
        fused = fuse_visual_timelines(frame_bins, caption_bins)
        windows = extract_windows(fused, videos[video].duration_s, FIXTURE_SETTINGS)
        candidates = {
            "B2": frame.rank_projection(raw_frame, frames, playback="fixed-8s")[0],
            "B3": caption.search(label.query).results[0],
            "fusion": windows[0],
        }
        position = len(rows)
        for system in ("B2", "B3"):
            saved = reference["system_reports"][system]["predictions"][position]
            if (saved["video_id"], saved["qid"]) != (video, qid) or candidates[system].model_dump() != saved["results"][0]:
                raise ValueError(f"{system} reference prediction mismatch for {video}/{qid}")
        intervals = {name: (w.start_s, w.end_s) for name, w in candidates.items()}
        for name, interval in intervals.items():
            ious[name][video, qid] = max(temporal_iou(interval, gold) for gold in label.gold_windows)
        start, end = map(int, np.ceil(intervals["fusion"]))
        rows.append({
            "video_id": video, "qid": qid, "query": label.query, "gold_windows": label.gold_windows,
            "intervals": intervals,
            "iou": {name: values[video, qid] for name, values in ious.items()},
            "fusion_frame_times": [frames[i].t_s for i in range(start, end) if i in frames],
            "fusion_captions": [
                unit.text for unit in caption.index.captions
                if unit.start_s < intervals["fusion"][1] and unit.end_s > intervals["fusion"][0]
            ],
        })
    draws = VideoDraws(labels, 10_000, 42)
    hits = {system: {key: int(value >= 0.5) for key, value in scores.items()} for system, scores in ious.items()}
    summary = {
        system: {"hits": sum(hits[system].values()), "mean_iou": float(np.mean(list(scores.values())))}
        for system, scores in ious.items()
    }
    paired = {}
    for baseline, candidate in combinations(hits, 2):
        changes = {key: hits[candidate][key] - hits[baseline][key] for key in keys}
        paired[f"{candidate}_minus_{baseline}"] = {
            **draws.summarize(changes),
            "gains": sum(delta == 1 for delta in changes.values()),
            "losses": sum(delta == -1 for delta in changes.values()),
        }
    output = root / "visual-fusion-dev/report.json"
    _write_report(output, {
        "video_count": len(videos), "query_count": len(keys), "manifest_sha256": manifest_hash,
        "labels_sha256": label_hash, "reference_sha256": _file_hash(reference_path),
        "config_sha256": {path.name: _file_hash(path) for path in config_paths},
        "weights": {"frame": 0.5, "caption": 0.5},
        "coverage": "Average covered paths per bin. Leave jointly uncovered bins uncovered.",
        "window_policy": {"alpha": FIXTURE_SETTINGS.alpha, "include_cutoff": FIXTURE_SETTINGS.include_cutoff},
        "bootstrap_seed": 42, "summary": summary, "paired": paired, "predictions": rows,
    })
    print(json.dumps({"summary": summary, "paired": paired}, indent=2))


if __name__ == "__main__":
    main()
