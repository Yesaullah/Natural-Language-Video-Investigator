"""Reranker attempt 1, tested with stand-in scorers. No model is loaded or downloaded."""

import pytest

from experiments.rerank import rerank
from vi.schema import CandidateWindow, Evidence, QueryLabel, SearchResult


def row(texts, route="spoken", modality="transcript"):
    found = [CandidateWindow(start_s=10.0 * i, end_s=10.0 * i + 5, score=1.0 - i / 10,
                             evidence=Evidence(transcript=[text])) for i, text in enumerate(texts)]
    ranked = [{"modality": modality, "rank": i + 1,
               "playback_bounds_s": [window.start_s, window.end_s]}
              for i, window in enumerate(found)]
    return {"result": SearchResult(abstained=False, confidence=0.7, route=route, results=found),
            "audit": {"ranked": ranked, "winning_modality": modality}}


def fixed(*values):
    return lambda query, texts: list(values)


def starts(found):
    return [window.start_s for window in found["result"].results]


def test_sorts_by_score_and_moves_the_audit_with_the_windows():
    before = row(["a", "b", "c"])
    after = rerank.reorder(before, "q", fixed(0.1, 2.0, -1.0))
    assert starts(after) == [10.0, 0.0, 20.0]
    assert [entry["rank"] for entry in after["audit"]["ranked"]] == [2, 1, 3]
    assert after["audit"]["rerank"] == {"order": [1, 0, 2], "scores": [0.1, 2.0, -1.0]}
    assert (after["result"].confidence, after["result"].abstained, after["result"].route) == (0.7, False, "spoken")
    assert starts(before) == [0.0, 10.0, 20.0] and "rerank" not in before["audit"]


def test_ties_keep_the_candidate_order():
    after = rerank.reorder(row(["a", "b", "c"]), "q", fixed(0.5, 1.0, 1.0))
    assert after["audit"]["rerank"]["order"] == [1, 2, 0]


def test_the_scorer_gets_the_query_and_each_window_text():
    seen = []

    def score(query, texts):
        seen.append((query, texts))
        return [0.0] * len(texts)

    rerank.reorder(row([" first ", "second"]), "why here", score)
    assert seen == [("why here", ["first", "second"])]


@pytest.mark.parametrize("route", ["visual", "mixed"])
def test_other_routes_are_untouched_and_never_scored(route):
    before = row(["a", "b"], route=route, modality="frame")

    def score(query, texts):
        raise AssertionError("the scorer must not run")

    assert rerank.reorder(before, "q", score) is before


@pytest.mark.parametrize("values", [(1.0,), (1.0, 2.0, 3.0), (1.0, float("nan"))])
def test_bad_scores_are_refused(values):
    with pytest.raises(ValueError, match="one finite score"):
        rerank.reorder(row(["a", "b"]), "q", fixed(*values))


def test_misaligned_audit_is_refused():
    broken = row(["a", "b"])
    broken["audit"]["ranked"].reverse()
    with pytest.raises(ValueError, match="different order"):
        rerank.reorder(broken, "q", fixed(1.0, 2.0))
    short = row(["a", "b"])
    short["audit"]["ranked"].pop()
    with pytest.raises(ValueError, match="differ in length"):
        rerank.reorder(short, "q", fixed(1.0, 2.0))


@pytest.mark.parametrize("broken, message", [(row(["a"], modality="frame"), "not speech"),
                                             (row(["  "]), "no transcript text")])
def test_a_spoken_row_must_hold_speech_text(broken, message):
    with pytest.raises(ValueError, match=message):
        rerank.reorder(broken, "q", fixed(1.0))


def labelled(qid, gold):
    return QueryLabel(qid=qid, video_id="v", query=qid, answerable=bool(gold), gold_windows=gold,
                      neg_type=None if gold else "near_miss")


def run_evaluation(gold_by_qid, values):
    labels = [labelled(qid, gold) for qid, gold in gold_by_qid.items()]
    rows = {("v", qid): row(["a", "b"]) for qid in gold_by_qid}
    return rerank.evaluate(labels, rows, rows, lambda query, texts: list(values[query]))


def test_a_gain_without_a_loss_meets_criterion_a():
    body, reranked = run_evaluation({"q1": [(10, 15)], "q2": [(0, 5)], "q3": []},
                                    {"q1": (0, 1), "q2": (1, 0), "q3": (0, 1)})
    assert body["summaries"]["candidate"]["rank_one_hits"] == 1
    assert body["summaries"][rerank.ARM]["rank_one_hits"] == 2
    assert body["paired"]["candidate"] == {"gained": ["v q1"], "lost": []}
    assert body["changed_first_window"] == ["v q1", "v q3"]
    assert body["spoken_rows_reranked"] == 3
    assert body["verdict"]["criterion_a_more_hits_and_none_lost"] is True
    assert body["verdict"]["criterion_b_completeness"] == "not reviewed"
    assert body["verdict"]["held_out_system"].startswith("baseline")
    assert len(reranked) == 3


def test_a_loss_fails_criterion_a_even_with_more_hits():
    body, _ = run_evaluation({"q1": [(10, 15)], "q2": [(10, 15)], "q3": [(0, 5)]},
                             {"q1": (0, 1), "q2": (0, 1), "q3": (0, 1)})
    assert body["summaries"][rerank.ARM]["rank_one_hits"] == 2
    assert body["paired"]["candidate"]["lost"] == ["v q3"]
    assert body["verdict"]["criterion_a_more_hits_and_none_lost"] is False
    assert body["verdict"]["release_localization_gate_against_baseline"] is False


def test_no_change_fails_criterion_a():
    body, _ = run_evaluation({"q1": [(0, 5)]}, {"q1": (1, 0)})
    assert body["changed_first_window"] == []
    assert body["verdict"]["criterion_a_more_hits_and_none_lost"] is False


def test_scoring_refuses_to_write_over_a_result(tmp_path):
    with pytest.raises(ValueError, match="scored once"):
        rerank.run(tmp_path)


def test_changed_inputs_stop_the_run_before_the_model_loads(tmp_path, monkeypatch):
    monkeypatch.setattr(rerank, "RUN", tmp_path)
    (tmp_path / "candidate-predictions.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(rerank, "load_scorer", lambda: pytest.fail("the model must not load"))
    with pytest.raises(ValueError, match="predictions changed"):
        rerank.run(tmp_path / "out")
    assert not (tmp_path / "out").exists()
