"""Unit tests for timestamps, confidence bands, frame lookup and the response adapter.

Only stub data is used; no model is loaded and no label or query file is read.
"""
from __future__ import annotations

import json
import math
import sqlite3
from pathlib import Path
from types import SimpleNamespace

import pytest

from app import confidence
from app.confidence import PLACEHOLDER_BANDS, band, relative_strengths
from app.dto import EMPTY_REASON, NO_SPEECH_NOTE, to_response
from app.dto_models import SearchResponse
from app.media import FrameStore, format_timestamp, parse_range
from vi.schema import CandidateWindow, Evidence, SearchResult

# ------------------------------------------------------------------ helpers


def make_store(tmp_path, video_id="demo-vid", count=20):
    """A synthetic B2 directory with frames at 1 s steps and tiny fake JPEG files."""
    b2 = tmp_path / video_id / "B2"
    (b2 / "frames").mkdir(parents=True)
    con = sqlite3.connect(b2 / "index.sqlite")
    con.execute("CREATE TABLE frames (frame_id INTEGER PRIMARY KEY, t_s REAL, jpg_path TEXT)")
    for i in range(count):
        rel = f"frames/{i:05d}.jpg"
        (b2 / rel).write_bytes(b"\xff\xd8\xff\xe0" + bytes([i]) + b"\xff\xd9")
        con.execute("INSERT INTO frames VALUES (?,?,?)", (i, float(i), rel))
    con.execute("INSERT INTO frames VALUES (900, 900.0, '../escape.jpg')")
    con.execute("INSERT INTO frames VALUES (901, 901.0, 'frames/00001.txt')")
    con.commit()
    con.close()
    (tmp_path / video_id / "escape.jpg").write_bytes(b"\xff\xd8\xff")
    return b2


def entry_for(tmp_path, video_id="demo-vid", has_speech=True, b2=True):
    e = {"id": video_id, "title": "Invented", "duration_s": 120.0, "has_speech": has_speech,
         "has_frames": True, "has_captions": True, "speech_status": "ok",
         "playback_path": "x.mp4", "indexes": {}, "example_questions": []}
    if b2:
        e["indexes"]["B2"] = {"path": str(tmp_path / video_id / "B2"), "index_video_id": video_id}
    return e


def window(start, end, score=1.0, transcript=(), captions=(), path_scores=None):
    return CandidateWindow(start_s=start, end_s=end, score=score, path_scores=path_scores or {},
                           evidence=Evidence(transcript=list(transcript), captions=list(captions)))


def transcript_audit(rank=1, z=2.5, **extra):
    a = {"modality": "transcript", "source": [4, 5], "rank": rank, "raw_score": 1.7, "confidence": 0.62,
         "evidence_bounds_s": [10.0, 16.0], "playback_bounds_s": [10.0, 16.0],
         "passage_ids": [2, 3, 7], "bm25_contribution": 1.2, "cosine": 0.3, "standardized_score": z}
    a.update(extra)
    return a


def frame_audit(rank=1, z=1.2, fid=7, **extra):
    a = {"modality": "frame", "source": [fid], "rank": rank, "raw_score": 0.93, "confidence": 0.93,
         "evidence_bounds_s": [float(fid), float(fid)], "playback_bounds_s": [fid - 3.0, fid + 5.0],
         "original_bounds_s": [fid - 9.0, fid + 9.0], "anchor_timestamp_s": float(fid),
         "standardized_score": z,
         "local_captions": [{"caption_id": 1, "timestamp_s": float(fid), "text": "An invented caption."}]}
    a.update(extra)
    return a


def engine_result(entry, windows, audits, route, requested, variant="candidate", total=123.4):
    sr = SearchResult(abstained=not windows, confidence=0.5, route=route, results=windows)
    audit = {"requested_route": requested, "winning_modality": audits[0]["modality"] if audits else None,
             "ranked": audits, "route_candidates": {"transcript": [], "frame": []}}
    return SimpleNamespace(result=sr, audit=audit, entry=entry, variant_key=variant,
                           timings_ms={"load": 1.0, "encode_and_search": total - 1, "total": total})


FORBIDDEN = ("index/", "app/", "\\", "C:")


def strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield str(k)
            yield from strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from strings(v)


def assert_clean(payload):
    for s in strings(payload):
        assert not any(bad in s for bad in FORBIDDEN), s


def finite_numbers(obj):
    if isinstance(obj, float):
        assert math.isfinite(obj)
    elif isinstance(obj, dict):
        [finite_numbers(v) for v in obj.values()]
    elif isinstance(obj, list):
        [finite_numbers(v) for v in obj]


# ------------------------------------------------------------------ timestamps


@pytest.mark.parametrize("seconds,expected", [
    (0, "0:00"), (59.999, "0:59"), (60, "1:00"), (76.4, "1:16"), (3599.5, "59:59"),
    (3600, "1:00:00"), (3661, "1:01:01"),
])
def test_format_timestamp(seconds, expected):
    assert format_timestamp(seconds) == expected


@pytest.mark.parametrize("bad", [-1, -0.001, float("nan"), float("inf"), float("-inf"), None, "3"])
def test_format_timestamp_rejects(bad):
    with pytest.raises(ValueError):
        format_timestamp(bad)


# ------------------------------------------------------------------ confidence


FITS_BANDS = json.loads((Path(__file__).resolve().parents[1] / "app" / "fits.json").read_text(encoding="utf-8"))["bands"]
T_CUT, F_CUT = FITS_BANDS["transcript"], FITS_BANDS["frame"]


def test_shipped_cutoffs_come_from_fits_json():
    assert confidence.load_cutoffs() == {"transcript": T_CUT, "frame": F_CUT}
    for cut in (T_CUT, F_CUT):
        assert cut["strong"] > cut["possible"]
    assert isinstance(FITS_BANDS["provenance"], str) and "not calibrated" in FITS_BANDS["provenance"]


def test_placeholder_cutoffs_when_fits_has_none(tmp_path):
    f = tmp_path / "fits.json"
    f.write_text(json.dumps({"bands": None}))
    assert confidence.load_cutoffs(f) == PLACEHOLDER_BANDS
    assert confidence.load_cutoffs(tmp_path / "missing.json") == PLACEHOLDER_BANDS


def test_band_boundaries_and_labels():
    ts, tp, fs, fp = T_CUT["strong"], T_CUT["possible"], F_CUT["strong"], F_CUT["possible"]
    assert band("transcript", ts) == ("strong", "Strong match on speech")
    assert band("transcript", ts - 1e-6)[0] == "possible"
    assert band("transcript", tp) == ("possible", "Possible match on speech")
    assert band("transcript", tp - 1e-6) == ("weak", "Weak match on speech")
    assert band("frame", fs) == ("strong", "Strong match on frames")
    assert band("frame", fp) == ("possible", "Possible match on frames")
    assert band("frame", fp - 1e-6) == ("weak", "Weak match on frames")
    # a z between the two routes' cut-offs: only the stored cut-offs differ
    z = (ts + fs) / 2
    assert band("transcript", z)[0] == "strong" and band("frame", z)[0] != "strong"


def test_band_none_nan_and_unknown_route():
    assert band("transcript", None)[0] == "weak"
    assert band("frame", float("nan"))[0] == "weak"
    with pytest.raises(ValueError):
        band("spoken", 1.0)


def test_band_is_monotone():
    order = {"weak": 0, "possible": 1, "strong": 2}
    for route in ("transcript", "frame"):
        levels = [order[band(route, z / 10)[0]] for z in range(-50, 110)]
        assert levels == sorted(levels)


def test_band_uses_fits_cutoffs_when_given(tmp_path):
    f = tmp_path / "fits.json"
    f.write_text(json.dumps({"bands": {"transcript": {"strong": 5.0, "possible": 4.0}}}))
    cut = confidence.load_cutoffs(f)
    assert cut["transcript"] == {"strong": 5.0, "possible": 4.0}
    assert cut["frame"] == PLACEHOLDER_BANDS["frame"]
    assert band("transcript", 4.5, cut)[0] == "possible"


def test_never_the_probability_threshold():
    for route_cuts in confidence.load_cutoffs().values():
        assert all(abs(v - 0.9908) > 1e-9 for v in route_cuts.values())


def test_relative_strengths_properties():
    assert relative_strengths([]) == []
    assert relative_strengths([2.0]) == [1.0]
    assert relative_strengths([1.5, 1.5, 1.5]) == [1.0, 1.0, 1.0]
    assert relative_strengths([None, None]) == [0.0, 0.0]
    out = relative_strengths([3.0, 2.0, None, 1.0])
    assert out == [1.0, 0.5, 0.0, 0.0]
    assert all(0.0 <= v <= 1.0 for v in out)
    assert relative_strengths([None, 4.0]) == [0.0, 1.0]
    out = relative_strengths([-1.0, -3.0, 5.0])
    assert max(out) == 1.0 and min(out) == 0.0


# ------------------------------------------------------------------ range parsing


def test_parse_range():
    assert parse_range(None, 100) is None
    assert parse_range("bytes=0-9", 100) == (0, 9)
    assert parse_range("bytes=90-", 100) == (90, 99)
    assert parse_range("bytes=-10", 100) == (90, 99)
    assert parse_range("bytes=-500", 100) == (0, 99)
    assert parse_range("bytes=0-999", 100) == (0, 99)
    assert parse_range("bytes=100-", 100) == "unsatisfiable"
    assert parse_range("bytes=-0", 100) == "unsatisfiable"
    assert parse_range("bytes=0-1,5-6", 100) is None
    assert parse_range("items=0-1", 100) is None


# ------------------------------------------------------------------ frame store


def test_frame_store(tmp_path):
    make_store(tmp_path)
    store = FrameStore([entry_for(tmp_path)])
    assert store.nearest_frame("demo-vid", 3.4) == (3, 3.0)
    assert store.nearest_frame("demo-vid", 3.6) == (4, 4.0)
    assert store.nearest_frame("demo-vid", -5) == (0, 0.0)
    assert store.nearest_frame("demo-vid", 9999)[0] == 901
    assert store.middle_frame("demo-vid")[0] in range(0, 902)
    assert store.frame_file("demo-vid", 2).read_bytes().startswith(b"\xff\xd8")
    for bad in (999, 900, 901):  # unknown id, escapes the B2 directory, not a jpeg
        with pytest.raises(KeyError):
            store.frame_file("demo-vid", bad)
    with pytest.raises(KeyError):
        store.frame_file("other", 0)


# ------------------------------------------------------------------ to_response


def check_valid(resp: SearchResponse):
    payload = resp.model_dump(mode="json")
    SearchResponse.model_validate(payload)
    assert_clean(payload)
    finite_numbers(payload)
    assert [r["rank"] for r in payload["results"]] == list(range(1, len(payload["results"]) + 1))
    return payload


def test_transcript_result(tmp_path):
    make_store(tmp_path)
    store, entry = FrameStore([entry_for(tmp_path)]), entry_for(tmp_path)
    er = engine_result(entry, [window(10, 16, 1.7, ["An invented sentence."]), window(40, 50, 1.0, ["Another."])],
                       [transcript_audit(1, T_CUT["strong"] + 1.0), transcript_audit(2, T_CUT["possible"] - 0.1, playback_word_range=(3, 9))],
                       "spoken", "spoken")
    p = check_valid(to_response(er, store, entry, "What is said?"))
    first, second = p["results"]
    assert p["query"] == "What is said?" and p["variant"] == {"key": "candidate", "label": "Candidate (development)"}
    assert p["route"] == {"requested": "spoken", "used": "spoken", "note": None}
    assert p["took_ms"] == 123.4 and p["empty_reason"] is None and p["notice"] is None
    assert first["modality"] == "transcript" and first["matched_on"] == "speech"
    assert first["band"] == "strong" and first["band_label"] == "Strong match on speech"
    assert first["relative_strength"] == 1.0 and second["band"] == "weak"
    assert first["transcript"] == "An invented sentence." and first["captions"] == []
    assert first["frame"] == {"url": "/api/frames/demo-vid/13", "t_s": 13.0, "kind": "nearest"}
    assert first["why"] == "Speech passage matched your question."
    assert second["why"].endswith("because the question asks why.")
    d = first["diagnostics"]
    assert d["source"] == [4, 5] and d["passage_ids"] == [2, 3, 7] and d["corroborated"] is False
    assert d["confidence_raw"] == 0.62 and d["standardized_score"] == T_CUT["strong"] + 1.0 and d["bm25_contribution"] == 1.2
    assert first["duration_s"] == pytest.approx(6.0)


def test_frame_result_with_local_captions(tmp_path):
    make_store(tmp_path)
    store, entry = FrameStore([entry_for(tmp_path)]), entry_for(tmp_path)
    er = engine_result(entry, [window(4, 12, 1.2, captions=["An invented caption."])], [frame_audit(z=F_CUT["strong"] + 0.1)],
                       "visual", "visual")
    p = check_valid(to_response(er, store, entry, "q"))
    r = p["results"][0]
    assert r["modality"] == "frame" and r["matched_on"] == "frames" and r["band"] == "strong"
    assert r["frame"] == {"url": "/api/frames/demo-vid/7", "t_s": 7.0, "kind": "matched"}
    assert r["captions"] == [{"timestamp_s": 7.0, "text": "An invented caption."}]
    assert r["why"] == "Frame at 0:07 matched your question." and r["transcript"] is None
    assert r["diagnostics"]["original_bounds_s"] == [-2.0, 16.0]
    assert r["diagnostics"]["anchor_timestamp_s"] == 7.0


def test_frame_captions_fall_back_to_evidence_at_anchor(tmp_path):
    make_store(tmp_path)
    store, entry = FrameStore([entry_for(tmp_path)]), entry_for(tmp_path)
    audit = frame_audit()
    del audit["local_captions"]
    audit["selection_reason"] = "B2 playback"
    del audit["standardized_score"]
    er = engine_result(entry, [window(4, 12, F_CUT["possible"] + 0.5, captions=["Evidence caption."])], [audit],
                       "visual", "visual", variant="baseline")
    p = check_valid(to_response(er, store, entry, "q"))
    r = p["results"][0]
    assert r["captions"] == [{"timestamp_s": 7.0, "text": "Evidence caption."}]
    assert r["diagnostics"]["standardized_score"] == F_CUT["possible"] + 0.5  # baseline frame audit omits it; window.score is that z
    assert r["band"] == "possible" and p["variant"]["key"] == "baseline"


def test_corroborated_mixed_result(tmp_path):
    make_store(tmp_path)
    store, entry = FrameStore([entry_for(tmp_path)]), entry_for(tmp_path)
    partner = frame_audit(2, 1.0, fid=9)
    merged = window(5, 13, 0.03, ["Speech and frame text."], captions=["Merged caption."])
    a1 = transcript_audit(1, T_CUT["possible"] + 0.01, selection_reason="mixed overlap corroboration", corroboration=partner)
    plain = frame_audit(2, 0.2, fid=15, selection_reason="mixed own-route vote")
    er = engine_result(entry, [merged, window(14, 22, 0.01)], [a1, plain], "mixed", "mixed")
    p = check_valid(to_response(er, store, entry, "q"))
    r = p["results"][0]
    assert r["matched_on"] == "both" and r["diagnostics"]["corroborated"] is True
    assert r["band_label"] == "Possible match on speech and frames"
    assert r["why"] == "Speech and frames agree on this moment."
    assert r["frame"] == {"url": "/api/frames/demo-vid/9", "t_s": 9.0, "kind": "matched"}
    assert r["captions"][0]["text"] == "An invented caption."
    assert p["route"]["used"] == "mixed" and p["notice"] is None
    assert p["results"][1]["matched_on"] == "frames"


def test_no_speech_notice(tmp_path):
    make_store(tmp_path)
    entry = entry_for(tmp_path, has_speech=False)
    er = engine_result(entry, [window(4, 12, 1.2)], [frame_audit()], "visual", "spoken")
    p = check_valid(to_response(er, FrameStore([entry]), entry, "What does she say?"))
    assert p["notice"] == NO_SPEECH_NOTE and p["route"]["note"] == NO_SPEECH_NOTE
    assert p["route"]["requested"] == "spoken" and p["route"]["used"] == "visual"


def test_empty_result(tmp_path):
    make_store(tmp_path)
    entry = entry_for(tmp_path)
    er = engine_result(entry, [], [], "empty", "spoken")
    p = check_valid(to_response(er, FrameStore([entry]), entry, "q"))
    assert p["results"] == [] and p["empty_reason"] == EMPTY_REASON
    assert p["route"]["used"] == "empty" and p["took_ms"] == 123.4


def test_video_without_frames_has_no_frame_for_speech_result(tmp_path):
    entry = entry_for(tmp_path, b2=False)
    er = engine_result(entry, [window(1, 5, 1.0, ["Text."])], [transcript_audit()], "spoken", "spoken")
    p = check_valid(to_response(er, FrameStore([entry]), entry, "q"))
    assert p["results"][0]["frame"] is None


def test_length_mismatch_rejected(tmp_path):
    make_store(tmp_path)
    entry = entry_for(tmp_path)
    er = engine_result(entry, [window(1, 5)], [], "spoken", "spoken")
    with pytest.raises(ValueError):
        to_response(er, FrameStore([entry]), entry, "q")


def test_import_does_not_load_torch():
    import subprocess
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    code = "import sys, app.server; assert 'torch' not in sys.modules, 'torch imported'; print('ok')"
    out = subprocess.run([sys.executable, "-B", "-c", code], cwd=root, capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    assert "ok" in out.stdout


def test_compact_variant_response_has_contiguous_ranks(tmp_path):
    from app.variants import compact_duplicates
    make_store(tmp_path)
    store, entry = FrameStore([entry_for(tmp_path)]), entry_for(tmp_path)
    windows = [window(10, 16, 3.0), window(11, 16, 2.5), window(40, 46, 2.0)]
    audits = [transcript_audit(rank=i + 1, z=3.0 - i * 0.5) for i in range(3)]
    er = engine_result(entry, windows, audits, "spoken", "spoken", variant="candidate-compact")
    er.result, er.audit = compact_duplicates(er.result, er.audit)
    p = check_valid(to_response(er, store, entry, "q"))
    assert [r["rank"] for r in p["results"]] == [1, 2]
    assert [(r["start_s"], r["end_s"]) for r in p["results"]] == [(10.0, 16.0), (40.0, 46.0)]
    assert p["variant"]["key"] == "candidate-compact"
