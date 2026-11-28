"""Regression coverage for experimental B2 playback and held-out setting selection."""

import numpy as np
import pytest
from scipy.special import expit

from scripts.charades_b2_windows import endpoint_stops, fit_fold, pick_setting, video_folds
from vi.search.b2_playback import fixed_window, neighbor_window
from vi.search.settings import FIXTURE_SETTINGS, Standardization
from vi.search.windows import extract_windows, standardize_bins


def test_nonpositive_peak_prevents_original_growth_even_with_strong_neighbors():
    raw = expit(np.array([-5.4, -5.1, -5.3, -5.5]))
    standardized = standardize_bins(raw, Standardization(mean=0.0248, sd=0.102, covered_bins=4))
    original, = extract_windows(standardized, 4, FIXTURE_SETTINGS)
    assert original.score < 0
    assert (original.start_s, original.end_s) == (1, 2)
    assert endpoint_stops(standardized, original, 0.7 * original.score) == ["score_cutoff", "score_cutoff"]
    assert neighbor_window(1.2, 4, raw, 0.75) == (0, 4)


@pytest.mark.parametrize("anchor,duration,width,expected", [
    (0.25, 10.5, 4, (0, 4)),
    (10.25, 10.5, 4, (6.5, 10.5)),
    (1.2, 2.5, 4, (0, 2.5)),
    (5.1, 10.5, 4, (3.1, 7.1)),
])
def test_fixed_width_retains_timestamp_and_shifts_at_boundaries(anchor, duration, width, expected):
    bounds = fixed_window(anchor, duration, width)
    assert bounds == pytest.approx(expected)
    assert 0 <= bounds[0] <= anchor < bounds[1] <= duration


def test_neighbor_can_grow_asymmetrically_and_clip_final_bin():
    raw = expit(np.array([-10, -10, -4, -4, -4, -3.6]))
    assert neighbor_window(4.3, 5.6, raw, 0.75) == (3, 5.6)


def test_neighbor_gap_is_a_hard_stop_for_smoothing_and_growth():
    raw = np.array([1.0, np.nan, 0.005, 0.006, 0.005, np.nan, 1.0])
    assert neighbor_window(3.1, 7, raw, 0.75) == (2, 5)
    assert neighbor_window(2.1, 7, raw, 0.75) == (2, 5)
    assert neighbor_window(6.1, 6.5, raw, 0.75) == (6, 6.5)
    with pytest.raises(ValueError, match="covered bin"):
        neighbor_window(1.1, 7, raw, 0.75)


def test_video_folds_and_tuning_ignore_held_out_gold():
    videos = [f"{i:02d}" for i in range(30)]
    folds = video_folds(videos, 5, 42)
    assert folds == video_folds(reversed(videos), 5, 42)
    assert [len(fold) for fold in folds] == [6] * 5
    assert sorted(video for fold in folds for video in fold) == videos
    labels = {(video, str(i)): [(0, 4) if video not in folds[0] else (8, 12)]
              for video in videos for i in range(2)}
    intervals = {4: {key: (0, 4) for key in labels}, 8: {key: (8, 12) for key in labels}}
    held = set(folds[0])
    expected = (48, {"fixed": {"selected": 4,
                              "training_hits": [{"parameter": 4, "hits": 48}, {"parameter": 8, "hits": 0}]}})
    assert fit_fold(held, labels, {"fixed": intervals}) == expected
    for key in labels:
        if key[0] in held:
            labels[key] = [(0, 4)]
    assert fit_fold(held, labels, {"fixed": intervals}) == expected
    assert pick_setting([8, 4], {next(iter(labels)): [(20, 21)]}, intervals)[0] == 4
