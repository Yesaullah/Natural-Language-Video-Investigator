"""O7: count the abstention options on the saved dev comparison. Nothing is searched again.

Thresholds come only from the seven public calibration questions. The rule and the choice
criterion were written in EXPERIMENTS.md (O7 entry) before any new threshold was applied to dev.

  python -B -m scripts.abstention_options
  python -B -m scripts.abstention_options --heldout-report <private report>   (custodian: counts only)
"""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

CALIBRATION = Path("index/public-calibration/ytcommentqa/calibration.json")
REVIEW = Path("index/public-calibration/ytcommentqa/verified-review.csv")
PAIRED = Path("index/team-final-dev/paired-report.json")
OUTPUT = Path("results/o7-abstention/dev-options.json")
SYSTEMS = ("baseline", "candidate")
MAX_FALSE_ANSWER_RATE = 0.2
MIN_NEGATIVES_PER_SOURCE = 5


def source_of(route):
    """The confidence of a spoken route is the transcript's; visual and mixed use the frame score."""
    return "speech" if route == "spoken" else "frame"


def threshold_for(negative_scores):
    """Lowest threshold (inclusive acceptance) answering at most 20% of these unanswerable questions."""
    if not negative_scores:
        return None
    allowed = int(MAX_FALSE_ANSWER_RATE * len(negative_scores) + 1e-9)
    ordered = sorted(negative_scores, reverse=True)
    return math.nextafter(ordered[allowed], math.inf)


def per_source_thresholds(predictions, answerable):
    negatives = {"speech": [], "frame": []}
    for item in predictions:
        if not answerable[item["key"][1]]:
            negatives[source_of(item["result"]["route"])].append(item["result"]["confidence"])
    return ({source: threshold_for(scores) for source, scores in negatives.items()},
            {source: len(scores) for source, scores in negatives.items()})


def counts(rows, system, accept):
    result = dict.fromkeys(("positives", "negatives", "raw_hits", "accepted_hits",
                            "false_answers", "false_abstentions"), 0)
    for row in rows:
        side, answerable = row[system], row["answerable"]
        accepted = accept(side)
        hit = bool(answerable and side["hit"])
        result["positives" if answerable else "negatives"] += 1
        result["raw_hits"] += hit
        result["accepted_hits"] += hit and accepted
        result["false_answers"] += not answerable and accepted
        result["false_abstentions"] += answerable and not accepted
    return result


def at_least(threshold_by_source):
    def accept(side):
        return (side["confidence"] is not None and not side["raw_abstention"]
                and side["confidence"] >= threshold_by_source[source_of(side["route"])])
    return accept


def never_abstain(side):
    return side["confidence"] is not None and not side["raw_abstention"]


def build(calibration, answerable, report):
    result = {"options": {}, "per_source": {}}
    for system in SYSTEMS:
        single = calibration["thresholds"][system]
        split, negatives = per_source_thresholds(calibration["predictions"][system], answerable)
        result["per_source"][system] = {"thresholds": split, "public_negatives": negatives}
        rows = report["paired_rows"]
        result["options"][system] = {
            "0_single_threshold": counts(rows, system, at_least({"speech": single, "frame": single})),
            "1_per_source": counts(rows, system, at_least(split)),
            "2_never_abstain": counts(rows, system, never_abstain),
        }
    enough = all(n >= MIN_NEGATIVES_PER_SOURCE
                 for entry in result["per_source"].values() for n in entry["public_negatives"].values())
    result["choice"] = "1_per_source" if enough else "2_never_abstain"
    return result


ANSWERABLE_QIDS = {"q01", "q02", "q03", "q04"}  # enforced by team_final_holdout.heldout_labels


def never_abstain_counts(report):
    """Primary held-out counts from the saved report; raw hits come from its own counts."""
    result = {"positives": 0, "negatives": 0, "false_answers": 0, "false_abstentions": 0}
    for item in report["predictions"]:
        answerable = item["key"][1] in ANSWERABLE_QIDS
        answered = bool(item["result"]["results"]) and not item["result"]["abstained"]
        result["positives" if answerable else "negatives"] += 1
        result["false_answers"] += not answerable and answered
        result["false_abstentions"] += answerable and not answered
    saved = report["counts"]
    if (result["positives"], result["negatives"]) != (saved["positives"], saved["negatives"]):
        raise ValueError("The question numbers disagree with the report's own counts")
    result["raw_hits"] = result["accepted_hits"] = saved["raw_hits"]
    # A hit needs a returned result, so every raw hit counts as accepted when nothing is withheld.
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--heldout-report", type=Path)
    args = parser.parse_args()
    if args.heldout_report:
        report = json.loads(args.heldout_report.read_bytes())
        print(json.dumps({"primary_never_abstain": never_abstain_counts(report),
                          "secondary_at_frozen_threshold":
                              {k: v for k, v in report["counts"].items() if k != "route_label_counts"}}))
        return
    calibration = json.loads(CALIBRATION.read_bytes())
    with REVIEW.open(encoding="utf-8-sig", newline="") as handle:
        answerable = {row["row_id"]: not row["judgment"].startswith("absent")
                      for row in csv.DictReader(handle)}
    for system in SYSTEMS:
        keys = [item["key"][1] for item in calibration["predictions"][system]]
        recorded = calibration["operating_points"][system]
        if (sum(answerable[k] for k in keys), sum(not answerable[k] for k in keys)) != (
                recorded["positives"], recorded["negatives"]):
            raise ValueError("The review sheet disagrees with the saved calibration counts")
    report = json.loads(PAIRED.read_bytes())
    result = build(calibration, answerable, report)
    result["sources_sha256"] = {path.as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
                                for path in (CALIBRATION, REVIEW, PAIRED)}
    result["note"] = "Dev counts describe the options; they do not decide the choice."
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("per_source", "options", "choice")}))


if __name__ == "__main__":
    main()
