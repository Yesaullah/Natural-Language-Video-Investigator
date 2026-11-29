import pytest

from scripts import caption_compare as cc
from scripts.charades_indexes import caption_windows

BASE = {"window_s": 3, "stride_s": 1.5, "long_side": 336, "max_new_tokens": 48, "batch": 12,
        "prompt": "current", "frames_per_window": 4}


def test_only_the_listed_videos_with_their_recorded_bytes_may_be_sent():
    video_id, video = next(iter(cc.VIDEOS.items()))
    cc.check_job(video_id, "A", video["sha256"])
    for bad in (("ac-02-skate-paris", "A", video["sha256"]), (video_id, "A", "0" * 64),
                (video_id, "F", video["sha256"])):
        with pytest.raises(ValueError):
            cc.check_job(*bad)


def test_arm_settings_change_only_what_the_arm_names():
    assert cc.arm_settings(BASE, "A") == BASE
    changed = cc.arm_settings(BASE, "E")
    assert {k for k in BASE if changed[k] != BASE[k]} == {"long_side", "max_new_tokens", "prompt"}
    assert BASE["long_side"] == 336


def test_the_probe_duration_gives_exactly_the_first_windows():
    frames = [(i / 2, None) for i in range(400)]
    short = cc.probe_duration(BASE)
    full = list(caption_windows(frames, 199.8, BASE))
    head = list(caption_windows([f for f in frames if f[0] < short], short, BASE))
    assert len(head) == cc.PROBE_WINDOWS
    assert head == full[:cc.PROBE_WINDOWS]


def test_sample_indices_are_spread_and_in_range():
    assert cc.sample_indices(80) == [5, 15, 25, 35, 45, 55, 65, 75]
    assert max(cc.sample_indices(133)) < 133


def test_a_halved_run_counts_every_other_window_and_keeps_the_sample():
    indices = cc.run_windows(133)
    assert set(cc.sample_indices(133)) <= set(indices) and len(indices) < 80
    result = {"indices": indices, "captions": [{"i": i} for i in indices]}
    assert [c["i"] for c in cc.rate_captions(result)] == list(range(0, 133, 2))
    assert cc.by_index(result)[indices[-1]] == {"i": indices[-1]}
    assert cc.rate_captions({"captions": [{"i": 0}, {"i": 1}]}) == [{"i": 0}, {"i": 1}]


def test_check_scores_follow_the_key_not_the_label_position():
    key = {"w1": ["B", "A", "C", "D", "E"]}
    counts = cc.score_check({"w1": ["c", "i", "", "cu", ""]}, key)
    assert counts["B"]["correct"] == 1 and counts["A"]["invented"] == 1
    assert counts["D"] == {"correct": 1, "invented": 0, "unverifiable": 1}
    with pytest.raises(ValueError):
        cc.score_check({}, key)


def test_the_strict_count_drops_correct_detail_beside_invented_text():
    key = {"w1": ["B", "A", "C", "D", "E"]}
    flags = {"w1": ["ci", "c", "i", "cu", ""]}
    strict = cc.strict_check(flags, key)
    assert [strict[a]["correct"] for a in "BACDE"] == [0, 1, 0, 1, 0]
    assert strict["B"]["invented"] == 1 and strict["D"]["unverifiable"] == 1
    assert cc.score_check(flags, key)["B"]["correct"] == 1


def test_a_local_frame_matches_only_within_the_tolerance():
    frames = [(1.0, "a"), (1.5, "b")]
    assert cc.nearest_frame(frames, 1.507) == "b"
    with pytest.raises(ValueError):
        cc.nearest_frame(frames, 1.25)


def arm(truncated=0, seconds=1.0, peak=10.0, empty=0):
    return {"windows": 100, "truncated": truncated, "empty": empty,
            "seconds_per_window": seconds, "peak_allocated_gib": peak}


def judged(correct, invented=1):
    return {"correct": correct, "invented": invented, "unverifiable": 0}


def test_the_rule_picks_the_cheapest_arm_that_meets_every_condition():
    summary = {"A": arm(55), "B": arm(1, 1.2), "C": arm(1, 1.9), "D": arm(2, 1.0), "E": arm(0, 2.1)}
    check = {a: judged(10) for a in cc.ARMS}
    check["A"] = judged(5)
    check["B"] = judged(9)
    result = cc.apply_rule(summary, check)
    assert result["recommended"] == "B" and result["passing"] == ["B", "C"]
    assert result["failed"]["D"] == ["truncation"] and result["failed"]["E"] == ["time"]


def test_the_rule_keeps_the_current_setting_when_nothing_passes():
    summary = {a: arm(0) for a in cc.ARMS}
    check = {a: judged(8) for a in cc.ARMS}
    assert cc.apply_rule(summary, check)["recommended"] == "A"
    assert "not judged" in cc.apply_rule(summary, None)["failed"]["B"]
    check = {a: judged(20, invented=2) for a in cc.ARMS}
    check["A"] = judged(8, invented=1)
    assert cc.apply_rule(summary, check)["failed"]["C"] == ["invented text"]


def test_ocr_words_are_gathered_from_the_window_frames_only():
    ocr = {"1.000": ["Dashboard,", "of"], "2.000": ["SETTINGS"], "9.000": ["elsewhere"]}
    assert cc.ocr_vocabulary(ocr, [1.0, 2.0]) == {"dashboard", "settings"}
