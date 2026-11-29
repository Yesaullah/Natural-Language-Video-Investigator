"""Dev-arm report acceptance rule and the blinded packet builder's safeguards."""
from types import SimpleNamespace

import pytest

from scripts import dev_arm_report as report
from scripts import overnight_ab_packet as packet


def result(confidence, abstained=False, results=(1,)):
    return SimpleNamespace(confidence=confidence, abstained=abstained, results=list(results))


def test_accepted_applies_abstention_and_threshold():
    assert report.accepted(result(0.5), None)
    assert not report.accepted(result(0.5, abstained=True), None)
    assert not report.accepted(result(0.5, results=()), None)
    assert not report.accepted(result(0.99), report.THRESHOLD)
    assert report.accepted(result(report.THRESHOLD), report.THRESHOLD)


def test_window_comparison():
    assert report.same_windows([(1.0, 2.0)], [(1.0, 2.0 + 1e-9)])
    assert not report.same_windows([(1.0, 2.0)], [(1.0, 2.5)])
    assert not report.same_windows([(1.0, 2.0)], [])


def test_packet_words_use_word_midpoints():
    words = [SimpleNamespace(text=t, start_s=s, end_s=e)
             for t, s, e in ((" one", 0.0, 1.0), (" two.", 1.0, 2.0), (" three", 2.0, 3.0))]
    assert packet.words_between(words, 0.0, 2.0) == "one two."
    assert packet.words_between(words, 1.6, 3.0) == "three"
    assert packet.context_text(words).splitlines()[0].endswith("one two.")


def test_arm_key_must_sit_outside_the_packet(tmp_path):
    with pytest.raises(ValueError, match="outside the packet"):
        packet.main([str(tmp_path / "report"), str(tmp_path / "p"), str(tmp_path / "p" / "key.json")])
