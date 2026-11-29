from scripts.report_tables import THRESHOLD, tables


def row(qtype, answerable, hit, confidence):
    side = {"route": "spoken", "hit": hit, "confidence": confidence, "raw_abstention": False}
    return {"qtype": qtype, "answerable": answerable, "baseline": side, "candidate": side}


def test_counts_by_type_apply_the_threshold_inclusively():
    result = tables({"paired_rows": [
        row("spoken", True, True, THRESHOLD),
        row("spoken", True, True, 0.6),
        row(None, False, False, 0.9999),
    ]})
    spoken = result["spoken"]["candidate"]
    assert (spoken["raw_hits"], spoken["accepted_hits"], spoken["false_abstentions_at_threshold"]) == (2, 1, 1)
    unanswerable = result["unanswerable"]["baseline"]
    assert (unanswerable["false_answers_raw"], unanswerable["false_answers_at_threshold"]) == (1, 1)
    assert unanswerable["raw_hits"] == 0 and unanswerable["routes"] == {"spoken": 1}


def test_an_empty_result_is_an_abstention():
    empty = row("visual", True, False, None)
    assert tables({"paired_rows": [empty]})["visual"]["baseline"]["false_abstentions_at_threshold"] == 1
