"""Verify normal CLI playback against the frozen Charades-STA window experiment."""

import argparse
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
from statistics import mean

from scripts.charades_inputs import ROOT
from scripts.verify_charades_b2_windows import iou, without_timings
from scripts.verify_charades_results import ensure, read
from vi.eval.run_eval import _write_report
from vi.search.visual_provenance import digest


def file_hash(path):
    return sha256(path.read_bytes()).hexdigest()


def unique_rows(rows, key_for, name):
    keyed = {}
    for row in rows:
        key = key_for(row)
        ensure(key not in keyed, f"{name} contains duplicate key {key}")
        keyed[key] = row
    return keyed


def prediction_key(row):
    return row["video_id"], row["qid"]


def exact(actual, expected, field, key):
    if actual != expected:
        raise ValueError(f"First mismatch at {key} ({field}): expected {expected!r}, got {actual!r}")


def verify(root, output):
    experiment_dir = root / "b2-window-growth"
    experiment_path = experiment_dir / "out-of-fold.json"
    experiment = read(experiment_path)
    historical_check = experiment_dir / "verification.json"
    ensure(file_hash(experiment_path) == read(historical_check)["out_of_fold_sha256"],
           "Frozen experiment differs from its verification record")
    sources = {Path(name).name: Path(name) for name in experiment["inputs_sha256"]}
    for name, expected_hash in experiment["inputs_sha256"].items():
        ensure(file_hash(Path(name)) == expected_hash, f"Frozen input hash mismatch: {name}")
    label_path = root / "queries_dev.jsonl"
    labels = unique_rows((json.loads(line) for line in label_path.read_text(encoding="utf-8").splitlines()
                          if line.strip()), prediction_key, "Frozen labels")
    expected = unique_rows(experiment["queries"], lambda row: tuple(row["key"]), "Frozen experiment")
    ensure(expected.keys() == labels.keys() and len(expected) == 70, "Expected the exact 70 frozen query keys")
    ensure(all(fold["choices"]["fixed"]["selected"] == 8 for fold in experiment["fold_choices"].values()),
           "Saved out-of-fold predictions must all use eight seconds")

    published_path, = (path for name, path in sources.items() if name.startswith("dev_B2_B2-"))
    reference_combined_path, = (path for name, path in sources.items() if name.startswith("dev_B0,B2,B3_"))
    original = read(published_path)
    combined_reference = read(reference_combined_path)
    original_rows = unique_rows(original["predictions"], prediction_key, "Published classical B2")
    ensure(original_rows.keys() == expected.keys(), "Published B2 query coverage differs")
    reports_dir = output / "charades-sta"
    fixed_path, = reports_dir.glob("dev_B2_playback-fixed-8s-*_B2-*.json")
    combined_path, = reports_dir.glob("dev_B0,B2,B3_playback-fixed-8s-*_B2-*_B3-*.json")
    explicit_path = reports_dir / published_path.name
    default_path = output / "classical-default" / "charades-sta" / published_path.name
    fixture_path = output / "fixture" / "dev_B0,B1,B2,B3.json"
    fixture_reference_path = root / "fixture-regression" / fixture_path.name
    standalone, combined = read(fixed_path), read(combined_path)
    identity = None
    matches = {}
    for name, path, report, b2 in (
        ("standalone", fixed_path, standalone, standalone),
        ("combined", combined_path, combined, combined["system_reports"]["B2"]),
    ):
        for field in ("manifest_sha256", "label_sha256", "video_ids", "query_keys",
                      "video_count", "query_count", "answerable_count"):
            ensure(report[field] == original[field], f"{name} changed evaluation population field {field}")
        ensure(b2["fit"] == original["fit"] and b2["indexes"] == original["indexes"],
               f"{name} changed frozen B2 scoring or frame indexes")
        playback = b2["settings"]["playback"]
        ensure(playback["policy"] == "fixed-8s" and playback["width_s"] == 8
               and all(playback.get(key) for key in ("anchor", "boundary", "rank_scope")),
               f"{name} is missing playback settings")
        configuration = digest({"fit_sha256": b2["fit"]["fit_sha256"], "playback": playback})
        ensure(report["b2_playback_config_sha256"] == configuration
               and f"_playback-fixed-8s-{configuration[:16]}_" in path.name,
               f"{name} playback configuration identity differs from report name")
        ensure(identity is None or identity == configuration, "Real B2 playback configuration changed in combined run")
        identity = configuration
        actual = unique_rows(b2["predictions"], prediction_key, name)
        ensure(actual.keys() == expected.keys(),
               f"{name} missing {sorted(expected.keys() - actual.keys())}, extra {sorted(actual.keys() - expected.keys())}")
        ious = []
        hits_inside = inside_count = 0
        for key in sorted(expected):
            frozen, label = expected[key], labels[key]
            video, _ = key
            current = actual[key]
            baseline = original_rows[key]
            expected_start, expected_end = frozen["fixed"]["interval"]
            current_top = current["results"][0]
            top = baseline["results"][0]
            exact(current_top, {**top, "start_s": expected_start, "end_s": expected_end}, f"{name} rank one", key)
            start, end = current_top["start_s"], current_top["end_s"]
            exact(current["results"][1:], baseline["results"][1:], f"{name} lower ranks", key)
            for field in ("confidence", "route", "abstained"):
                exact(current[field], baseline[field], f"{name} {field}", key)
            index = b2["indexes"][video]
            # The experiment stores an index-relative JPEG. CLI evidence is absolute and
            # the corresponding frame record carries its ID and timestamp.
            anchor = frozen["anchor"]
            jpeg = (PurePosixPath(index["directory"]) / anchor["jpg_path"]).as_posix()
            exact(current_top["evidence"]["frames"], [jpeg], f"{name} supporting JPEG", key)
            frame, = (frame for frame in index["frames"] if frame["jpg_path"] == anchor["jpg_path"])
            exact(frame, anchor, f"{name} anchor ID, timestamp and relative JPEG", key)
            exact({"window": current_top["score"], "frame": current_top["path_scores"]["frame"]},
                  frozen["frozen_scores"], f"{name} frozen scores", key)
            exact(current["confidence"], frozen["frozen_scores"]["frame"], f"{name} frame confidence", key)
            gold = label["gold_windows"]
            exact(gold, frozen["gold_windows"], "audited gold", key)
            exact(index["video"]["duration_s"], frozen["duration_s"], "media duration", key)
            ensure(0 <= start <= frame["t_s"] < end <= frozen["duration_s"], f"Invalid playback bounds at {key}")
            best = max(iou((start, end), gold_interval) for gold_interval in gold)
            ious.append(best)
            inside = any(lo <= frame["t_s"] < hi for lo, hi in gold)
            exact(inside, frozen["anchor_inside_gold"], "anchor in gold", key)
            inside_count += inside
            hits_inside += inside and best >= 0.5
        hits = sum(value >= 0.5 for value in ious)
        ensure((hits, hits_inside, inside_count) == (36, 35, 39), f"{name} independent fixed-width metrics differ")
        metric = b2["retrieval"]["raw"]["R@1_iou0.5"]
        ensure((metric["hits"], metric["denominator"]) == (hits, len(expected)), f"{name} CLI hit metric differs")
        matches[name] = {"exact_matches": len(actual), "hits": hits, "recall": hits / len(actual),
                         "anchor_inside_gold": inside_count, "hits_inside_gold": hits_inside, "mean_iou": mean(ious)}
    ensure(standalone["predictions"] == combined["system_reports"]["B2"]["predictions"],
           "Standalone and combined B2 predictions differ")

    without_timings(original)
    classical_matches = {}
    for name, path in (("explicit", explicit_path), ("default", default_path)):
        report = without_timings(read(path))
        actual = unique_rows(report["predictions"], prediction_key, f"Classical {name}")
        ensure(actual.keys() == original_rows.keys(), f"Classical {name} key coverage differs")
        hits = 0
        for key in sorted(actual):
            exact(actual[key], original_rows[key], f"classical {name} prediction", key)
            top = actual[key]["results"][0]
            hits += max(iou((top["start_s"], top["end_s"]), gold) for gold in labels[key]["gold_windows"]) >= 0.5
        ensure(report == original and hits == 1, f"Classical {name} report differs beyond CPU timing")
        classical_matches[name] = {"exact_matches": len(actual), "hits": hits}
    without_timings(combined)
    without_timings(combined_reference)
    for system in ("B0", "B3"):
        ensure(combined["system_reports"][system] == combined_reference["system_reports"][system],
               f"{system} report changed beyond CPU timings in the combined fixed-width run")
    ensure(without_timings(read(fixture_path)) == without_timings(read(fixture_reference_path)),
           "Synthetic fixture differs beyond CPU timing")

    _write_report(output / "verification.json", {
        "fixed_8s": matches, "classical": classical_matches, "b2_playback_config_sha256": identity,
        "standalone_combined_prediction_parity": True, "b0_b3_report_parity": True, "synthetic_fixture_parity": True,
        "comparison": "Exact numeric equality. Relative anchor JPEGs joined to CLI frame rows and absolute evidence.",
        "artifact_sha256": {path.as_posix(): file_hash(path) for path in (
            experiment_path, historical_check, label_path, fixed_path, combined_path, explicit_path, default_path,
            fixture_path, fixture_reference_path, published_path, reference_combined_path,
        )},
    })
    print("Verified fixed-width B2 70/70 standalone and combined, classical 70/70 explicit and default, and B0/B3/fixture parity")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "b2-playback-cli-verification")
    args = parser.parse_args()
    verify(args.root, args.output_dir)
