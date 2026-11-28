"""Combine aligned, standardized retrieval timelines."""

import numpy as np


def fuse_visual_timelines(frame: np.ndarray, caption: np.ndarray) -> np.ndarray:
    """Give both paths equal weight where covered and use available evidence elsewhere."""
    if frame.shape != caption.shape:
        raise ValueError("Frame and caption timelines must share the same bins")
    frame_present = np.isfinite(frame)
    caption_present = np.isfinite(caption)
    fused = np.maximum(frame, caption)
    both = frame_present & caption_present
    fused[both] = 0.5 * frame[both] + 0.5 * caption[both]
    return fused
