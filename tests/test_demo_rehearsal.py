import json
from pathlib import Path

import pytest

from scripts import demo_rehearsal as rehearsal

OLD = Path(__file__).resolve().parent.parent / "results/demo-rehearsal/rehearsal-2026-11-27.json"


def window(rank, start, end, why="Speech passage matched your question."):
    return {"rank": rank, "start_s": start, "end_s": end, "why": why}


def test_repeated_ranks_follows_the_ui_rule():
    results = [window(1, 0, 10), window(2, 1, 9), window(3, 0, 20), window(4, 12, 22), window(5, 2, 12)]
    assert rehearsal.repeated_ranks(results) == [None, 1, 1, None, None]  # 80% exactly is not a repeat


def test_compact_check_catches_a_kept_repeat_and_a_wrong_removal():
    candidate = [window(1, 0, 10), window(2, 1, 9), window(3, 30, 40)]
    assert rehearsal.check_compact(candidate, [candidate[0], candidate[2]]) == []
    assert len(rehearsal.check_compact(candidate, candidate)) == 2
    assert rehearsal.check_compact(candidate, [candidate[0]])


def test_complete_check_requires_the_note_only_when_a_window_moved():
    candidate = [window(1, 5, 8), window(2, 4, 9)]
    moved = [window(1, 4, 9, "Shown first because it contains the top match."), window(2, 5, 8)]
    assert rehearsal.check_complete(candidate, moved) == []
    assert rehearsal.check_complete(candidate, candidate) == []
    assert rehearsal.check_complete(candidate, [window(1, 4, 9), window(2, 5, 8)])
    assert rehearsal.check_complete(candidate, [window(1, 5, 8, "Shown first because x"), candidate[1]])


def test_both_check_matches_the_question_cues():
    video = {"has_speech": True, "has_frames": True}
    assert rehearsal.expects_both("When does the dog jump?", video)
    assert not rehearsal.expects_both("When is the dog shown?", video)
    assert not rehearsal.expects_both("When does the dog jump?", {"has_speech": False, "has_frames": True})
    candidate = {"route": {"note": None, "used": "spoken"}, "results": [window(1, 0, 1)]}
    both = {"route": {"note": rehearsal.UNCERTAIN_NOTE, "used": "mixed"}, "results": [window(1, 2, 3)]}
    assert rehearsal.check_both(candidate, both, True) == []
    assert rehearsal.check_both(candidate, candidate, False) == []
    assert rehearsal.check_both(candidate, candidate, True)
    assert rehearsal.check_both(candidate, both, False)


@pytest.mark.skipif(not OLD.is_file(), reason="earlier rehearsal not present")
def test_anomaly_rules_reproduce_the_earlier_rehearsal():
    for row in json.loads(OLD.read_bytes()):
        found = rehearsal.anomalies(row["status"], row["response"])
        assert sorted(found) == sorted(row["anomalies"]), (row["video"], row["question"], row["variant"])


def test_only_local_servers_are_rehearsed(tmp_path):
    with pytest.raises(SystemExit):
        rehearsal.main(["--url", "http://example.com", "--out", str(tmp_path / "x")])
