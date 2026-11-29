import math

from scripts.abstention_options import (at_least, build, counts, never_abstain, never_abstain_counts,
                                        per_source_thresholds, threshold_for)


def prediction(row, route, confidence):
    return {"key": ["v", row], "result": {"route": route, "confidence": confidence}}


def test_threshold_answers_at_most_a_fifth_of_the_unanswerable_questions():
    scores = [0.1, 0.2, 0.3, 0.4, 0.5]
    threshold = threshold_for(scores)
    assert sum(s >= threshold for s in scores) == 1 and threshold == math.nextafter(0.4, math.inf)
    two = threshold_for([0.3, 0.9])
    assert two == math.nextafter(0.9, math.inf)
    assert threshold_for([]) is None


def test_mixed_routes_calibrate_the_frame_threshold():
    predictions = [prediction("1", "mixed", 0.9), prediction("2", "visual", 0.3),
                   prediction("3", "spoken", 0.6)]
    thresholds, negatives = per_source_thresholds(predictions, {"1": False, "2": False, "3": False})
    assert negatives == {"speech": 1, "frame": 2}
    assert thresholds["speech"] > 0.6 and thresholds["frame"] > 0.9


def side(hit, confidence, route="spoken", raw=False):
    return {"hit": hit, "confidence": confidence, "route": route, "raw_abstention": raw}


def test_counts_and_inclusive_acceptance():
    rows = [{"answerable": True, "s": side(True, 0.6)}, {"answerable": False, "s": side(False, 0.7)},
            {"answerable": True, "s": side(False, None, raw=True)}]
    result = counts(rows, "s", at_least({"speech": 0.6, "frame": 0.9}))
    assert result == {"positives": 2, "negatives": 1, "raw_hits": 1, "accepted_hits": 1,
                      "false_answers": 1, "false_abstentions": 1}
    assert counts(rows, "s", never_abstain)["false_abstentions"] == 1


def test_per_source_is_chosen_only_with_enough_public_negatives():
    def run(negatives_per_source):
        predictions, answerable = [], {}
        for route in ("spoken", "visual"):
            for i in range(negatives_per_source):
                key = f"{route}{i}"
                predictions.append(prediction(key, route, i / 10))
                answerable[key] = False
        calibration = {"thresholds": {"baseline": 0.99, "candidate": 0.99},
                       "predictions": {"baseline": predictions, "candidate": predictions}}
        return build(calibration, answerable, {"paired_rows": []})["choice"]

    assert run(4) == "2_never_abstain"
    assert run(5) == "1_per_source"


def test_primary_heldout_counts_use_the_question_numbers_and_no_threshold():
    def item(qid, results, abstained=False):
        return {"key": ["v", qid], "result": {"results": results, "abstained": abstained}}

    report = {"predictions": [item("q01", [1]), item("q02", [], True), item("q05", [1]), item("q06", [], True)],
              "counts": {"positives": 2, "negatives": 2, "raw_hits": 1}}
    assert never_abstain_counts(report) == {"positives": 2, "negatives": 2, "false_answers": 1,
                                            "false_abstentions": 1, "raw_hits": 1, "accepted_hits": 1}
