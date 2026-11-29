"""Adapter from an EngineResult (vi SearchResult plus release audit) to the HTTP SearchResponse.

This is the only module that knows the audit field names of ``vi.search.release.Ranked``.
Nothing here emits file paths; frame evidence is exposed only as ``/api/frames/...`` URLs.
"""
from __future__ import annotations

import math

from app.confidence import band, band_label, relative_strengths
from app.dto_models import (Caption, Diagnostics, FrameEvidence, Result, RouteInfo,
                            SearchResponse, VariantRef)
from app.media import FrameStore, format_timestamp
from app.variants import get_variant

NO_SPEECH_NOTE = "This video has no speech, so only the picture was searched."
EMPTY_REASON = "No moment found. The index has no usable speech or frames for this question."
MIXED_NOTE = "Both speech and frames were searched."
UNCERTAIN_NOTE = "The question did not say whether to search speech or picture, so both were searched."
_ROUTES = {"spoken", "visual", "mixed", "empty"}
_ROUTE_OF = {"transcript": "transcript", "frame": "frame"}


def _finite(value):
    return float(value) if isinstance(value, (int, float)) and math.isfinite(value) else None


def _bounds(value):
    return [float(value[0]), float(value[1])] if value is not None else None


def _z(audit: dict, window, modality: str):
    z = _finite(audit.get("standardized_score"))
    if z is None and modality == "frame" and audit.get("selection_reason") == "B2 playback":
        z = _finite(window.score)  # baseline frame audits omit it; window.score is that same z
    return z


def _captions(audit: dict, window, anchor: float) -> list[Caption]:
    local = audit.get("local_captions")
    if local is None and audit.get("corroboration"):
        local = audit["corroboration"].get("local_captions")
    if local:
        return [Caption(timestamp_s=max(0.0, float(c["timestamp_s"])), text=str(c["text"])) for c in local]
    return [Caption(timestamp_s=max(0.0, anchor), text=str(t)) for t in window.evidence.captions]


def _frame(video_id, modality, audit, window, frames: FrameStore):
    """Matched frame for frame hits (or a frame partner of a corroborated hit), else nearest."""
    matched = None
    if modality == "frame":
        matched = audit
    elif (audit.get("corroboration") or {}).get("modality") == "frame":
        matched = audit["corroboration"]
    if matched is not None and matched.get("source"):
        fid = int(matched["source"][0])
        try:
            t_s = frames.frame_time(video_id, fid)
        except KeyError:
            t_s = _finite(matched.get("anchor_timestamp_s"))
            if t_s is None:
                matched = None
        if matched is not None:
            return FrameEvidence(url=f"/api/frames/{video_id}/{fid}", t_s=max(0.0, t_s), kind="matched")
    try:
        fid, t_s = frames.nearest_frame(video_id, (window.start_s + window.end_s) / 2)
    except KeyError:
        return None
    return FrameEvidence(url=f"/api/frames/{video_id}/{fid}", t_s=t_s, kind="nearest")


def _why(modality, audit, frame: FrameEvidence | None, anchor) -> str:
    if audit.get("corroboration"):
        return "Speech and frames agree on this moment."
    if modality == "frame":
        t = frame.t_s if frame is not None and frame.kind == "matched" else anchor
        return (f"Frame at {format_timestamp(t)} matched your question." if t is not None
                else "A frame matched your question.")
    why = "Speech passage matched your question."
    if audit.get("promoted_from_rank"):
        why += " Shown first because it contains the top match and a neighbouring sentence."
    if audit.get("playback_word_range"):
        why += " The next sentence was included because the question asks why."
    return why


def _result(rank, window, audit, z, rel, video_id, frames) -> Result:
    modality = audit["modality"]
    if modality not in _ROUTE_OF:
        raise ValueError(f"unknown modality {modality!r}")
    corroborated = bool(audit.get("corroboration"))
    matched_on = "both" if corroborated else ("speech" if modality == "transcript" else "frames")
    level, label = band(modality, z)
    if corroborated:
        label = band_label(level, "speech and frames")
    anchor = _finite(audit.get("anchor_timestamp_s"))
    if anchor is None and corroborated:
        anchor = _finite(audit["corroboration"].get("anchor_timestamp_s"))
    if anchor is None:
        anchor = window.start_s
    frame = _frame(video_id, modality, audit, window, frames)
    transcript = window.evidence.transcript[0] if window.evidence.transcript else None
    passages = audit.get("passage_ids")
    diagnostics = Diagnostics(
        confidence_raw=_finite(audit.get("confidence")),
        standardized_score=z,
        raw_score=_finite(audit.get("raw_score")),
        source=[int(s) for s in audit.get("source", [])],
        evidence_bounds_s=_bounds(audit["evidence_bounds_s"]),
        playback_bounds_s=_bounds(audit["playback_bounds_s"]),
        selection_reason=audit.get("selection_reason"),
        bm25_contribution=_finite(audit.get("bm25_contribution")),
        cosine=_finite(audit.get("cosine")),
        passage_ids=[int(p) for p in passages] if passages is not None else None,
        original_bounds_s=_bounds(audit.get("original_bounds_s")),
        anchor_timestamp_s=_finite(audit.get("anchor_timestamp_s")),
        corroborated=corroborated,
    )
    return Result(
        rank=rank, start_s=window.start_s, end_s=window.end_s,
        duration_s=window.end_s - window.start_s, modality=modality, matched_on=matched_on,
        band=level, band_label=label, relative_strength=rel, transcript=transcript,
        captions=_captions(audit, window, anchor), frame=frame,
        why=_why(modality, audit, frame, anchor), diagnostics=diagnostics)


def to_response(engine_result, frames: FrameStore, catalog_entry: dict, query: str = "") -> SearchResponse:
    result, audit = engine_result.result, engine_result.audit
    windows, ranked = result.results, audit.get("ranked", [])
    if len(windows) != len(ranked):
        raise ValueError("result windows and audit entries differ in length")
    video_id = catalog_entry["id"]
    zs = [_z(a, w, a["modality"]) for w, a in zip(windows, ranked)]
    rels = relative_strengths(zs)
    results = [_result(i, w, a, z, rel, video_id, frames)
               for i, (w, a, z, rel) in enumerate(zip(windows, ranked, zs, rels), 1)]
    requested = audit.get("requested_route", result.route)
    used = result.route if results else "empty"
    if requested not in _ROUTES or used not in _ROUTES:
        raise ValueError("unknown route value")
    note = notice = None
    if requested != used and not catalog_entry.get("has_speech", True):
        note = notice = NO_SPEECH_NOTE
    elif used == "mixed":
        note = UNCERTAIN_NOTE if audit.get("route_uncertain") else MIXED_NOTE
    timings = {str(k): float(v) for k, v in (engine_result.timings_ms or {}).items() if _finite(v) is not None}
    variant = get_variant(engine_result.variant_key)
    return SearchResponse(
        video_id=video_id, query=query, variant=VariantRef(key=variant.key, label=variant.label),
        route=RouteInfo(requested=requested, used=used, note=note),
        took_ms=max(0.0, timings.get("total", 0.0)), notice=notice,
        empty_reason=None if results else EMPTY_REASON, timings_ms=timings, results=results)
