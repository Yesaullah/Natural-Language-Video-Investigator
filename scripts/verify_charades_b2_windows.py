"""Independently check the saved playback experiment and the two CLI regressions."""

import argparse
from hashlib import sha256
from math import isclose, isfinite
from pathlib import Path
from random import Random
from statistics import mean, median

import numpy as np

from scripts.charades_inputs import ROOT
from scripts.verify_charades_results import ensure, read
from vi.eval.run_eval import _write_report


METHODS = ("original", "fixed", "neighbor")
PAIRS = (("fixed", "original"), ("neighbor", "original"), ("neighbor", "fixed"),
         ("fixed", "B0"), ("neighbor", "B0"), ("original", "B0"))


def iou(interval, gold):
    start, end = interval
    intersection = max(0, min(end, gold[1]) - max(start, gold[0]))
    return intersection / ((end - start) + (gold[1] - gold[0]) - intersection)


def without_timings(report):
    for system in report.get("system_reports", {"standalone": report}).values():
        system.pop("cpu_timing", None)
    return report


def verify(root, output_dir):
    path = output_dir / "out-of-fold.json"
    report = read(path)
    for name, expected in (report["inputs_sha256"] | report["implementation_sha256"]).items():
        ensure(sha256(Path(name).read_bytes()).hexdigest() == expected, f"Input hash mismatch: {name}")
    sources = [Path(name) for name in report["inputs_sha256"]]
    combined_path, = (p for p in sources if p.name.startswith("dev_B0,B2,B3_"))
    published_path, = (p for p in sources if p.name.startswith("dev_B2_B2-"))
    reference_path, = (p for p in sources if p.name == "verification.json")
    combined, reference = read(combined_path), read(reference_path)
    rows = report["queries"]
    keys = [row["key"] for row in rows]
    ensure(keys == combined["query_keys"] and len(set(map(tuple, keys))) == 70, "Query key mismatch")
    spec = report["spec"]
    ids = sorted({key[0] for key in keys})
    shuffled = ids.copy()
    Random(spec["fold_seed"]).shuffle(shuffled)
    for fold in range(1, 6):
        held = shuffled[6 * (fold - 1):6 * fold]
        detail = report["fold_choices"][str(fold)]
        fit = set(ids) - set(held)
        ensure(detail["held_out"] == held and set(detail["fitting"]) == fit
               and detail["fitting_query_count"] == sum(key[0] in fit for key in keys)
               and all(report["fold_membership"][video] == fold for video in held), f"Wrong split in fold {fold}")
        for method, choice in detail["choices"].items():
            best = sorted(choice["training_hits"], key=lambda x: (-x["hits"], x["parameter"]))[0]
            ensure(choice["selected"] == best["parameter"], f"Wrong setting in fold {fold} for {method}")

    inside = []
    counts = {method: {"ious": [], "lengths": [], "too_short_or_long": []} for method in METHODS}
    values = {"B0": []}
    for row, expected, saved, random_row in zip(
        rows, reference["queries"], combined["system_reports"]["B2"]["predictions"],
        combined["system_reports"]["B0"]["trial_means_r1_iou0.5"], strict=True,
    ):
        key = row["key"]
        original = saved["results"][0]
        timestamp = row["anchor"]["t_s"]
        gold = expected["gold_windows"]
        ensure(gold == row["gold_windows"] and row["query"] == expected["query"]
               and row["fold"] == report["fold_membership"][key[0]]
               and row["B0"] == random_row["trial_mean"]
               and row["original"]["interval"] == [original["start_s"], original["end_s"]]
               and row["frozen_scores"] == {"window": original["score"], "frame": original["path_scores"]["frame"]}
               and timestamp == expected["B2"]["top_frame_time_s"]
               and Path(row["anchor"]["jpg_path"]).name == Path(original["evidence"]["frames"][0]).name,
               f"Frozen data mismatch: {key}")
        inside.append(any(start <= timestamp < end for start, end in gold))
        ensure(inside[-1] == row["anchor_inside_gold"], f"Wrong anchor subgroup: {key}")
        values["B0"].append(random_row["trial_mean"])
        for method in METHODS:
            prediction = row[method]
            start, end = prediction["interval"]
            ensure(isfinite(start) and isfinite(end) and 0 <= start <= timestamp < end <= row["duration_s"],
                   f"Bounds or anchor mismatch: {key} {method}")
            best = max(iou((start, end), window) for window in gold)
            length = end - start
            lengths = [b - a for a, b in gold]
            ceiling = max(min(length, value) / max(length, value) for value in lengths)
            ensure(isclose(best, prediction["iou"], abs_tol=1e-12, rel_tol=0)
                   and ceiling == prediction["length_only_iou_ceiling"]
                   and (best >= 0.5) == prediction["hit"], f"Incorrect metrics: {key} {method}")
            counts[method]["ious"].append(best)
            counts[method]["lengths"].append(length)
            counts[method]["too_short_or_long"].append(ceiling < 0.5)

    ensure(sum(inside) == report["anchor_inside_gold_count"] == 39, "Anchor subgroup size mismatch")
    metrics = {}
    for method in METHODS:
        data = counts[method]
        values[method] = [int(value >= 0.5) for value in data["ious"]]
        metrics[method] = {
            "hits": sum(values[method]), "recall": mean(values[method]), "mean_iou": mean(data["ious"]),
            "median_duration_s": median(data["lengths"]), "length_precludes_hit": sum(data["too_short_or_long"]),
            "hits_inside": sum(hit for hit, flag in zip(values[method], inside, strict=True) if flag),
            "hits_outside": sum(hit for hit, flag in zip(values[method], inside, strict=True) if not flag),
        }
        for metric, value in metrics[method].items():
            ensure(isclose(value, report["metrics"][method][metric], rel_tol=0, abs_tol=1e-12),
                   f"Aggregate mismatch: {method} {metric}")
    changes = {}
    for method in METHODS:
        changes[method] = {
            "gains_vs_original": [k for k, old, new in zip(keys, values["original"], values[method], strict=True)
                                  if not old and new],
            "losses_vs_original": [k for k, old, new in zip(keys, values["original"], values[method], strict=True)
                                   if old and not new],
        }
        ensure(all(value == report["metrics"][method][name] for name, value in changes[method].items()),
               f"Paired query changes mismatch: {method}")

    # Independently convert sampled video indices to a multiplicity for each query.
    rng = np.random.default_rng(spec["bootstrap_seed"])
    draws = rng.integers(len(ids), size=(spec["bootstrap_draws"], len(ids)))
    weights = np.stack([(draws == ids.index(key[0])).sum(axis=1) for key in keys], axis=1)
    paired = {}
    for left, right in PAIRS:
        differences = np.subtract(values[left], values[right])
        samples = (weights @ differences) / weights.sum(axis=1)
        interval = np.percentile(samples, [2.5, 97.5]).tolist()
        name = f"{left}_minus_{right}"
        saved = (report["paired"][name] if left != "original"
                 else combined["charades_comparison"]["paired_differences"]["B2_minus_B0"])
        ensure(np.allclose([differences.mean(), *interval], [saved["point"], saved["ci_lower"], saved["ci_upper"]],
                           rtol=0, atol=1e-13), f"Wrong paired summary: {name}")
        paired[name] = {"point": float(differences.mean()), "interval": interval}

    original_path, = (output_dir / "original-regression/charades-sta").glob("dev_B2_B2-*.json")
    fixture_name = "fixture-regression/dev_B0,B1,B2,B3.json"
    fixture_path = output_dir / fixture_name
    ensure(without_timings(read(original_path)) == without_timings(read(published_path)),
           "Original real B2 report differs after excluding runtime timings")
    ensure(without_timings(read(fixture_path)) == without_timings(read(root / fixture_name)),
           "Synthetic fixture differs after excluding runtime timings")
    _write_report(output_dir / "verification.json", {
        "out_of_fold_sha256": sha256(path.read_bytes()).hexdigest(),
        "anchor_subgroup_count": sum(inside), "metrics": metrics, "paired_changes": changes, "paired": paired,
        "regression_report_sha256": {p.as_posix(): sha256(p.read_bytes()).hexdigest()
                                     for p in (original_path, published_path, fixture_path, root / fixture_name)},
        "regression_comparison": "Real B2 and synthetic B0/B1/B2/B3 reports exactly match excluding CPU timings.",
    })
    print(f"Independently verified {len(keys)} predictions per method, paired intervals, and both CLI regressions")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "b2-window-growth")
    args = parser.parse_args()
    verify(args.root, args.output_dir)
