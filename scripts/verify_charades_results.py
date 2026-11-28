"""Independently verify Charades predictions, random trials and paired confidence intervals."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
from statistics import median

import numpy as np

from scripts.charades_inputs import ROOT
from vi.eval.run_eval import _write_report


def overlap(lo, hi, gold):
    return max(max(0.0, min(hi, b) - max(lo, a)) / (max(hi, b) - min(lo, a)) for a, b in gold)


def random_hits(key, video, gold, pool, seeds, trials):
    seed_bytes = json.dumps([seeds["generation"], *key], separators=(",", ":")).encode()
    rng = np.random.default_rng(int.from_bytes(hashlib.sha256(seed_bytes).digest()[:16], "big"))
    count = 0
    for _ in range(trials):
        for rank in range(5):
            length = min(pool[int(rng.integers(len(pool)))], video)
            start = rng.uniform(0, video - length) if length < video else 0.0
            if rank == 0:
                count += overlap(start, min(video, start + length), gold) >= 0.5
    return count


def read(path):
    return json.loads(path.read_bytes())


def ensure(condition, message):
    if not condition:
        raise ValueError(message)


def verify(root, combined_path, b0_path, b2_path, b3_path, output):
    combined, b0, b2, b3 = map(read, (combined_path, b0_path, b2_path, b3_path))
    frozen = read(root / "inputs.json")
    ensure(combined["manifest_sha256"] == frozen["manifest_sha256"], "Combined manifest changed")
    for report in (combined, b0, b2, b3):
        ensure(report["label_sha256"] == frozen["labels_sha256"], "Label SHA-256 mismatch")
        ensure(report["manifest_sha256"] == frozen["manifest_sha256"], "Manifest SHA-256 mismatch")
        ensure(report["video_count"] == len(frozen["videos"]) and report["query_count"] == frozen["query_count"],
               "Incomplete frozen population")
    label_bytes = (root / "queries_dev.jsonl").read_bytes()
    ensure(hashlib.sha256(label_bytes).hexdigest() == frozen["labels_sha256"], "Current label file changed")
    labels = {}
    for line in label_bytes.decode("utf-8").splitlines():
        row = json.loads(line)
        ensure(row["answerable"] and row["qtype"] == "temporal", "Expected answerable temporal labels")
        labels[(row["video_id"], row["qid"])] = row
    keys = sorted(labels)
    for report in (combined, b0, b2, b3):
        ensure(report["query_keys"] == [list(key) for key in keys], "Ordered query keys differ")
    systems = combined["system_reports"]
    ensure(systems["B0"]["trial_means_r1_iou0.5"] == b0["trial_means_r1_iou0.5"], "B0 trial means differ")
    for key, report in (("B2", b2), ("B3", b3)):
        ensure(systems[key]["predictions"] == report["predictions"], f"{key} standalone predictions differ")
        ensure(systems[key]["fit"] == report["fit"], f"{key} standalone fit differs")
        ensure([(item["video_id"], item["qid"]) for item in report["predictions"]] == keys,
               f"{key} prediction order or coverage differs")
    videos = frozen["videos"]
    pool = sorted(end - start for row in labels.values() for start, end in row["gold_windows"])
    means = {(row["video_id"], row["qid"]): row["trial_mean"] for row in b0["trial_means_r1_iou0.5"]}
    trials = b0["trial_count"]
    rows = []
    for i, key in enumerate(keys):
        label = labels[key]
        duration = videos[key[0]]["duration_s"]
        gold = label["gold_windows"]
        count = random_hits(key, duration, gold, pool, b0["seeds"], trials)
        ensure(count / trials == means[key], f"B0 independently recomputed mean differs for {key}")
        row = {"key": key, "query": label["query"], "gold_windows": gold, "B0_trial_hits": count}
        for system, standalone in (("B2", b2), ("B3", b3)):
            prediction = standalone["predictions"][i]
            for result in prediction["results"]:
                ensure(0 <= result["start_s"] < result["end_s"] <= duration, f"Out-of-bounds {system} {key}")
            top = prediction["results"][0] if prediction["results"] else None
            iou = overlap(top["start_s"], top["end_s"], gold) if top else 0.0
            length = top["end_s"] - top["start_s"] if top else 0.0
            length_ceiling = max(min(length, hi - lo) / max(length, hi - lo) for lo, hi in gold)
            index = standalone["indexes"][key[0]]
            diagnostic = {}
            if system == "B2" and top:
                basename = Path(top["evidence"]["frames"][0]).name
                timestamp = next(frame["t_s"] for frame in index["frames"]
                                 if Path(frame["jpg_path"]).name == basename)
                diagnostic["top_frame_time_s"] = timestamp
                diagnostic["top_frame_inside_gold"] = any(lo <= timestamp < hi for lo, hi in gold)
                diagnostic["any_indexed_frame_inside_gold"] = any(
                    lo <= frame["t_s"] < hi for frame in index["frames"] for lo, hi in gold
                )
            if system == "B3":
                windows = index["caption_windows"]
                diagnostic["gold_overlapping_captions"] = [
                    {**caption, "iou": overlap(caption["start_s"], caption["end_s"], gold)}
                    for caption in windows
                    if overlap(caption["start_s"], caption["end_s"], gold) > 0
                ]
            row[system] = {"iou": iou, "hit": iou >= 0.5, "top": top,
                           "length_only_iou_ceiling": length_ceiling, **diagnostic}
        rows.append(row)
    for system in ("B2", "B3"):
        metric = systems[system]["retrieval"]["raw"]["R@1_iou0.5"]
        hits = sum(row[system]["hit"] for row in rows)
        ensure((metric["hits"], metric["denominator"]) == (hits, len(keys)), f"{system} hit counts differ")
    trial_hits = sum(row["B0_trial_hits"] for row in rows)
    ensure(np.isclose(trial_hits / (trials * len(keys)), b0["retrieval"]["trial_mean"]["R@1_iou0.5"],
                      atol=1e-15, rtol=0), "B0 aggregate rate differs")
    ids = sorted(videos)
    queried = np.array([sum(key[0] == vid for key in keys) for vid in ids])
    draws = np.random.default_rng(42).integers(len(ids), size=(10000, len(ids)))
    denominator = queried[draws].sum(axis=1)
    scores = {
        "B0": np.array([row["B0_trial_hits"] / trials for row in rows]),
        **{system: np.array([float(row[system]["hit"]) for row in rows]) for system in ("B2", "B3")},
    }
    paired = {}
    for left, right in (("B2", "B0"), ("B3", "B0"), ("B3", "B2")):
        name = f"{left}_minus_{right}"
        per_query = scores[left] - scores[right]
        totals = np.array([sum(v for (vid, _), v in zip(keys, per_query, strict=True) if vid == video)
                           for video in ids])
        interval = np.percentile(totals[draws].sum(axis=1) / denominator, [2.5, 97.5])
        reported = combined["charades_comparison"]["paired_differences"][name]
        expected = [reported["point"], reported["ci_lower"], reported["ci_upper"]]
        ensure(np.allclose([per_query.mean(), *interval], expected, atol=1e-13, rtol=0),
               f"Independent bootstrap differs for {name}")
        paired[name] = {"point": float(per_query.mean()), "interval": interval.tolist()}
    diagnostics = {}
    for system in ("B2", "B3"):
        windows = [row[system]["top"] for row in rows if row[system]["top"]]
        elapsed = Counter()
        for index in systems[system]["indexes"].values():
            elapsed.update(index["timings_s"])
        diagnostics[system] = {
            "hits": int(scores[system].sum()),
            "rank_one_windows": len(windows),
            "length_ceiling_below_0.5": sum(row[system]["length_only_iou_ceiling"] < 0.5 for row in rows),
            "median_rank_one_length_s": median(w["end_s"] - w["start_s"] for w in windows) if windows else None,
            "total_index_stage_seconds": dict(elapsed),
        }
    diagnostics["B2"].update(
        top_frame_inside_gold=sum(row["B2"].get("top_frame_inside_gold", False) for row in rows),
        indexed_frame_inside_gold=sum(row["B2"].get("any_indexed_frame_inside_gold", False) for row in rows),
    )
    caption_windows = [window for index in b3["indexes"].values() for window in index["caption_windows"]]
    diagnostics["B3"].update(
        caption_count=len(caption_windows), truncated=sum(window["truncated"] for window in caption_windows),
        max_visual_tokens=max(window["visual_tokens"] for window in caption_windows),
    )
    _write_report(output, {
        "trial_hits": trial_hits, "trials_per_query": trials,
        "video_count": len(ids), "query_count": len(keys),
        "reports": {path.as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
                    for path in (combined_path, b0_path, b2_path, b3_path)},
        "paired_differences": paired, "diagnostics": diagnostics, "queries": rows,
    })
    print(f"Verified {len(ids)} videos, {len(keys)} queries, and 10,000 paired draws: {output}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    for option in ("combined", "b0", "b2", "b3", "output"):
        parser.add_argument(f"--{option}", required=True, type=Path)
    args = parser.parse_args()
    verify(args.root, args.combined, args.b0, args.b2, args.b3, args.output)


if __name__ == "__main__":
    main()
