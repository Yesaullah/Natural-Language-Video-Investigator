"""Recall@K, MRR, timestamp error, query-type and routing counts from saved predictions.

    python -B experiments/report/extra_metrics.py

Nothing is searched again. The script reads saved predictions and labels, checks that it
reproduces the recorded hit counts, and writes aggregate numbers only: no question text,
labeled times or returned windows. The held-out part needs the private custodian folder and is
skipped without it. That folder is only read.

This folder is outside vi/, scripts/ and app/, so the freeze record still applies.
"""

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from vi.eval import metrics  # noqa: E402
from vi.schema import QueryLabel, SearchResult  # noqa: E402
from vi.transcript_pilot import file_sha256  # noqa: E402

DEV_LABELS = ROOT / "data/tl/queries_dev.jsonl"
DEV = ROOT / "index/team-final-dev"
CUSTODY = Path.home() / "Documents" / "vi-heldout"
OUTPUT = ROOT / "results/report/extra-metrics.json"
CUTOFF = 0.5
TYPES = ("spoken", "visual", "temporal", "mixed")
# The router has no temporal route, so a temporal question can never be routed "correctly".
ROUTE_FOR_TYPE = {"spoken": "spoken", "visual": "visual", "mixed": "mixed"}


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def labels_from(path):
    rows = []
    for number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        if line.strip():
            try:
                rows.append(QueryLabel.model_validate_json(line))
            except Exception:  # the message would quote the label
                raise SystemExit(f"{path.name}: invalid label on line {number}") from None
    return rows


def predictions_from(path):
    rows = json.loads(path.read_bytes())["predictions"]
    return {tuple(row["key"]): SearchResult.model_validate(row["result"]) for row in rows}


def ranking(labels, results):
    """Metrics over the answerable rows, ignoring any abstention threshold."""
    found = [results[(q.video_id, q.qid)] for q in labels]
    answerable = sum(q.answerable for q in labels)
    if not answerable:
        return {"answerable": 0}
    error = metrics.start_time_error(labels, found)
    recall = {f"hits_at_{k}": metrics.recall_at_k(labels, found, k, CUTOFF).numerator for k in (1, 3, 5)}
    return {
        "answerable": answerable,
        **recall,
        "mrr_at_5": round(metrics.mean_reciprocal_rank(labels, found, 5, CUTOFF), 4),
        "mean_top_window_iou": round(metrics.top_window_mean_iou(labels, found), 4),
        "start_time_error_s": {
            "overlapping_first_results": error.count,
            "median": None if error.median is None else round(error.median, 2),
            "q25": None if error.q25 is None else round(error.q25, 2),
            "q75": None if error.q75 is None else round(error.q75, 2),
        },
    }


def summarize(labels, results):
    keys = [(q.video_id, q.qid) for q in labels]
    require(len(set(keys)) == len(keys) and set(keys) == set(results), "Labels and predictions do not match")
    answerable = [q for q in labels if q.answerable]
    negative = [q for q in labels if not q.answerable]
    types = sorted({q.qtype or "no_type" for q in labels}, key=lambda t: (t not in TYPES, t))
    by_type = {}
    for name in types:
        rows = [q for q in labels if (q.qtype or "no_type") == name]
        routes = {}
        for q in rows:
            route = results[(q.video_id, q.qid)].route
            routes[route] = routes.get(route, 0) + 1
        by_type[name] = {"rows": len(rows), "unanswerable": sum(not q.answerable for q in rows),
                         "routes": dict(sorted(routes.items())), **ranking(rows, results)}
    routable = [q for q in labels if q.qtype in ROUTE_FOR_TYPE]
    matched = sum(results[(q.video_id, q.qid)].route == ROUTE_FOR_TYPE[q.qtype] for q in routable)
    return {
        "rows": len(labels),
        "unanswerable": len(negative),
        "all_answerable": ranking(answerable, results),
        "by_type": by_type,
        "routing": {"rows_with_a_matching_route": len(routable), "routed_to_it": matched,
                    "temporal_rows_without_a_route": sum(q.qtype == "temporal" for q in labels)},
    }


def development():
    paired = json.loads((DEV / "paired-report.json").read_bytes())
    labels = labels_from(DEV_LABELS)
    systems, hashes = {}, {"labels": file_sha256(DEV_LABELS)}
    for system in ("baseline", "candidate"):
        path = DEV / f"{system}-predictions.json"
        digest = file_sha256(path)
        require(digest == paired["prediction_sha256"][system], f"{system} predictions changed")
        results = predictions_from(path)
        systems[system] = summarize(labels, results)
        got, recorded = systems[system]["all_answerable"], paired["groups"]["all"][system]
        require((got["hits_at_1"], got["hits_at_5"]) ==
                (recorded["rank_one_hits"], recorded["top_five_oracle_hits"]),
                f"{system}: recorded hit counts were not reproduced")
        hashes[f"{system}_predictions"] = digest
    return {"systems": systems, "inputs_sha256": hashes}


def held_out():
    labels_path = CUSTODY / "queries_test.jsonl"
    report_path = CUSTODY / "out" / "heldout-report.json"
    if not (labels_path.is_file() and report_path.is_file()):
        return None
    report = json.loads(report_path.read_bytes())
    digest = file_sha256(labels_path)
    require(digest == report["freeze"]["labels_sha256"], "Held-out labels differ from the scored ones")
    require(report["iou_cutoff"] == CUTOFF, "Unexpected IoU cutoff")
    system = report["freeze"]["variant"]
    results = predictions_from(report_path)
    summary = summarize(labels_from(labels_path), results)
    got = summary["all_answerable"]
    require((got["answerable"], got["hits_at_1"], summary["unanswerable"]) ==
            (report["counts"]["positives"], report["counts"]["raw_hits"], report["counts"]["negatives"]),
            "Recorded held-out counts were not reproduced")
    return {"systems": {system: summary},
            "inputs_sha256": {"labels": digest, "report": file_sha256(report_path)}}


def main():
    output = {
        "note": "Computed after the held-out run from saved predictions. No search was repeated and "
                "no system, threshold or label changed. Thresholds are ignored: every returned window counts.",
        "iou_cutoff": CUTOFF,
        "dev": development(),
        "held_out": held_out(),
    }
    require(output["held_out"] is not None or not OUTPUT.exists(),
            "The custodian folder is missing; keeping the existing output")
    OUTPUT.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(output, indent=1))


if __name__ == "__main__":
    main()
