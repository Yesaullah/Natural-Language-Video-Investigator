"""Map a per-route standardized score (z) to a three-level band for display.

Raw probabilities are never shown. Cut-offs come from ``app/fits.json`` key ``bands``
when it is non-null; otherwise the PLACEHOLDER defaults below apply.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

FITS = Path(__file__).resolve().parent / "fits.json"

# PLACEHOLDER cut-offs (z under each route's own saved fit). They are NOT calibrated and are
# to be tuned in task 8 from the saved dev audit. They are never the 0.9908 threshold.
PLACEHOLDER_BANDS = {
    "transcript": {"strong": 2.0, "possible": 1.0},
    "frame": {"strong": 3.0, "possible": 1.5},
}
_WHAT = {"transcript": "speech", "frame": "frames"}
_NAME = {"strong": "Strong", "possible": "Possible", "weak": "Weak"}

_cache: dict | None = None


def load_cutoffs(path: Path | str = FITS) -> dict:
    """Cut-offs from fits.json ``bands`` when non-null, else the placeholders."""
    try:
        bands = json.loads(Path(path).read_bytes()).get("bands")
    except (OSError, ValueError):
        bands = None
    if not bands:
        return {k: dict(v) for k, v in PLACEHOLDER_BANDS.items()}
    merged = {k: dict(v) for k, v in PLACEHOLDER_BANDS.items()}
    for route, cut in bands.items():
        if route in merged:
            merged[route].update({k: float(cut[k]) for k in ("strong", "possible") if k in cut})
    return merged


def cutoffs() -> dict:
    global _cache
    if _cache is None:
        _cache = load_cutoffs()
    return _cache


def band_label(level: str, matched_on: str) -> str:
    return f"{_NAME[level]} match on {matched_on}"


def band(route: str, z: float | None, bands: dict | None = None) -> tuple[str, str]:
    if route not in _WHAT:
        raise ValueError(f"unknown route {route!r}")
    cut = (bands or cutoffs())[route]
    if z is None or not math.isfinite(z):
        level = "weak"
    elif z >= cut["strong"]:
        level = "strong"
    elif z >= cut["possible"]:
        level = "possible"
    else:
        level = "weak"
    return level, band_label(level, _WHAT[route])


def relative_strengths(zs: list[float | None]) -> list[float]:
    """Min-max of the scores of one query's results; None counts as 0.0.

    The best score maps to 1.0, a lone result or all-equal scores give 1.0. Always in [0, 1].
    """
    valid = [z for z in zs if z is not None and math.isfinite(z)]
    if not valid:
        return [0.0 for _ in zs]
    lo, hi = min(valid), max(valid)
    out = []
    for z in zs:
        if z is None or not math.isfinite(z):
            out.append(0.0)
        elif hi == lo:
            out.append(1.0)
        else:
            out.append(min(1.0, max(0.0, (z - lo) / (hi - lo))))
    return out
