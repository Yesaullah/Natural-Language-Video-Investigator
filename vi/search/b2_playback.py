"""Rank-one B2 playback bounds with a frozen evidence timestamp."""

import math
from typing import Literal, get_args

import numpy as np
from scipy.special import logit

B2Playback = Literal["classical", "fixed-8s"]
B2_PLAYBACK_CHOICES = get_args(B2Playback)
FIXED_PLAYBACK_WIDTH_S = 8


def fixed_playback_settings() -> dict:
    return {
        "policy": "fixed-8s",
        "width_s": FIXED_PLAYBACK_WIDTH_S,
        "anchor": "Actual timestamp of the supporting frame in the classical rank-one result",
        "boundary": "Shift the centered window to preserve width at media edges. Use the full media if shorter.",
        "rank_scope": "Replace only rank-one bounds after classical ranking and suppression",
    }


def fixed_window(anchor_s: float, duration_s: float, width_s: float) -> tuple[float, float]:
    """Shift at media edges to preserve width whenever the media is long enough."""
    width = min(width_s, duration_s)
    start = max(0.0, min(anchor_s - width / 2, duration_s - width))
    return start, min(start + width, duration_s)


def neighbor_window(
    anchor_s: float, duration_s: float, raw_bins: np.ndarray, margin: float,
) -> tuple[float, float]:
    """Grow from the anchor using local logit support, stopping at uncovered bins."""
    anchor = math.floor(anchor_s)
    if not np.isfinite(raw_bins[anchor]):
        raise ValueError("Playback anchor must be in a covered bin")
    first, stop = anchor, anchor + 1
    while first > 0 and np.isfinite(raw_bins[first - 1]):
        first -= 1
    while stop < len(raw_bins) and np.isfinite(raw_bins[stop]):
        stop += 1

    logits = logit(np.clip(raw_bins[first:stop], 1e-12, 1 - 1e-12))
    kernel = np.ones(3)
    totals = np.convolve(np.pad(logits, 1), kernel, mode="valid")
    counts = np.convolve(np.pad(np.ones_like(logits), 1), kernel, mode="valid")
    smoothed = totals / counts
    center = anchor - first
    cutoff = smoothed[center] - margin
    left, right = center, center + 1
    while left > 0 and smoothed[left - 1] >= cutoff:
        left -= 1
    while right < len(smoothed) and smoothed[right] >= cutoff:
        right += 1
    return float(first + left), min(float(first + right), duration_s)
