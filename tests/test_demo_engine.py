import builtins
from pathlib import Path
import threading
import time

import pytest

from app.engine import Engine, EngineResult, UnknownVideo, WARM_STEPS
from app.variants import UnknownVariant, VARIANTS, get_variant, list_variants
from vi.schema import SearchResult

ROOT = Path(__file__).resolve().parent.parent
ENGINE_SOURCE = (ROOT / "app" / "engine.py").read_text(encoding="utf-8")


class Stub:
    """ReleaseSearch-like object; records calls and optionally sleeps inside search."""

    def __init__(self, name, log=None, delay=0.0):
        self.name, self.log, self.delay, self.calls = name, log, delay, []

    def search(self, query, variant):
        if self.log is not None:
            self.log.append(("enter", self.name, query))
        self.calls.append((query, variant))
        time.sleep(self.delay)
        if self.log is not None:
            self.log.append(("exit", self.name, query))
        return SearchResult(abstained=True, confidence=0.0, route="spoken", results=[]), {"ranked": []}


class FakeEncoders:
    def __init__(self, fail_on=None, order=None):
        self.fail_on, self.order = fail_on, order if order is not None else []

    def load_speech(self):
        self.order.append("speech")
        if self.fail_on == "speech":
            raise RuntimeError("boom text")

    def load_frame(self):
        self.order.append("frame")
        if self.fail_on == "frame":
            raise RuntimeError("boom frame")


def entry(vid, speech):
    return {"id": vid, "title": vid, "has_speech": speech, "example_questions": [f"question for {vid}"]}


def make_engine(**options):
    catalog = {"videos": [entry("v1", True), entry("v2", False), entry("v3", True)]}
    searchers = {vid: Stub(vid) for vid in ("v1", "v2", "v3")}
    return Engine(catalog=catalog, fits={}, searchers=searchers, encoders=FakeEncoders(), **options)


# (a) variants

def test_variants_registry_default_and_listing():
    assert set(VARIANTS) == {"candidate", "baseline", "candidate-compact", "candidate-complete",
                             "candidate-both"}
    assert get_variant(None).key == "candidate"
    assert get_variant("baseline").default is False
    listing = list_variants()
    assert [v["key"] for v in listing] == ["candidate", "baseline", "candidate-compact",
                                           "candidate-complete", "candidate-both"]
    assert [v["key"] for v in listing if v["default"]] == ["candidate"]
    assert listing[0]["label"] == "Candidate (development)"
    assert get_variant("candidate").release_variant == "candidate"


def test_unknown_variant_raises():
    with pytest.raises(UnknownVariant):
        get_variant("nope")
    with pytest.raises(KeyError):
        get_variant("nope")


# (b) engine behaviour with stubs

def test_search_returns_engine_result_with_timings_and_variant_mapping():
    engine = make_engine()
    result = engine.search("v1", "where is it", "baseline")
    assert isinstance(result, EngineResult)
    assert result.variant_key == "baseline" and result.entry["id"] == "v1"
    assert set(result.timings_ms) == {"load", "encode_and_search", "total"}
    assert engine.get("v1").calls == [("where is it", "baseline")]
    assert engine.search("v1", "again").variant_key == "candidate"


@pytest.mark.parametrize("query", ["", "   ", "\n\t "])
def test_blank_query_rejected(query):
    with pytest.raises(ValueError, match="empty_query"):
        make_engine().search("v1", query)


def test_query_length_limit():
    engine = make_engine()
    engine.search("v1", "a" * 500)
    with pytest.raises(ValueError, match="query_too_long"):
        engine.search("v1", "a" * 501)


def test_unknown_video_and_variant():
    engine = make_engine()
    with pytest.raises(UnknownVideo):
        engine.search("zzz", "hello")
    with pytest.raises(KeyError):
        engine.get("zzz")
    with pytest.raises(UnknownVariant):
        engine.search("v1", "hello", "nope")


def test_lock_serialises_concurrent_searches():
    log = []
    catalog = {"videos": [entry("v1", True), entry("v2", True)]}
    searchers = {"v1": Stub("v1", log, 0.05), "v2": Stub("v2", log, 0.05)}
    engine = Engine(catalog=catalog, fits={}, searchers=searchers, encoders=FakeEncoders())
    threads = [threading.Thread(target=engine.search, args=(vid, f"q-{vid}")) for vid in ("v1", "v2")]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len(log) == 4
    for pos in range(0, 4, 2):
        assert log[pos][0] == "enter" and log[pos + 1][0] == "exit" and log[pos][1:] == log[pos + 1][1:]


def test_warm_runs_steps_in_order_and_reaches_ready():
    engine = make_engine()
    assert engine.state == "warming"
    seen = []
    states = []

    def progress(name, done):
        seen.append((name, done))
        states.append(engine.state)

    engine.warm(progress=progress)
    assert [name for name, _ in seen] == list(WARM_STEPS)
    assert all(done is True for _, done in seen)
    assert set(states) == {"warming"}
    assert engine.state == "ready" and engine.error is None
    assert [s["name"] for s in engine.steps] == list(WARM_STEPS)
    assert all(s["done"] for s in engine.steps)
    # speech videos prepared through the candidate path, then one warm-up query on the first video
    assert engine.get("v1").calls[0] == ("warm up", "candidate")
    assert engine.get("v3").calls == [("warm up", "candidate")]
    assert engine.get("v2").calls == []
    assert engine.get("v1").calls[-1] == ("question for v1", "candidate")


def test_warm_captures_exception_into_error_state():
    engine = Engine(catalog={"videos": [entry("v1", True)]}, fits={},
                    searchers={"v1": Stub("v1")}, encoders=FakeEncoders(fail_on="frame"))
    seen = []
    engine.warm(progress=lambda name, done: seen.append(name))  # must not raise
    assert engine.state == "error"
    assert "boom frame" in engine.error
    assert seen == [WARM_STEPS[0]]
    done = [s["done"] for s in engine.steps]
    assert done == [True, False, False, False, False]


def test_warm_without_progress_callback():
    engine = make_engine()
    engine.warm()
    assert engine.state == "ready"


# (c) no label access at runtime

def test_engine_construction_and_search_touch_no_label_paths(monkeypatch):
    seen = []
    real_open, real_path_open = builtins.open, Path.open
    real_read_text, real_read_bytes = Path.read_text, Path.read_bytes

    def record(path):
        seen.append(str(path).replace("\\", "/"))

    def fake_open(file, *args, **kwargs):
        record(file)
        return real_open(file, *args, **kwargs)

    def fake_path_open(self, *args, **kwargs):
        record(self)
        return real_path_open(self, *args, **kwargs)

    def fake_read_text(self, *args, **kwargs):
        record(self)
        return real_read_text(self, *args, **kwargs)

    def fake_read_bytes(self, *args, **kwargs):
        record(self)
        return real_read_bytes(self)

    monkeypatch.setattr(builtins, "open", fake_open)
    monkeypatch.setattr(Path, "open", fake_path_open)
    monkeypatch.setattr(Path, "read_text", fake_read_text)
    monkeypatch.setattr(Path, "read_bytes", fake_read_bytes)
    engine = Engine(searchers={vid: Stub(vid) for vid in
                               [v["id"] for v in Engine().videos()]}, encoders=FakeEncoders())
    first = engine.videos()[0]["id"]
    engine.search(first, "when does it start")
    monkeypatch.undo()
    assert any(path.endswith("app/catalog.json") for path in seen)
    forbidden = ("queries", "label", "data/tl", "inputs.json", "protocol.json")
    assert [p for p in seen if any(word in p for word in forbidden)] == []


# (d) static guard

@pytest.mark.parametrize("text", ["scripts.team_final", "inputs.json", "protocol.json", "queries"])
def test_engine_source_has_no_frozen_script_or_label_references(text):
    assert text not in ENGINE_SOURCE


# (e) candidate-compact variant

from types import SimpleNamespace  # noqa: E402

from app.dto_models import SearchResponse  # noqa: E402
from app.variants import compact_duplicates, overlaps_too_much  # noqa: E402
from vi.schema import CandidateWindow  # noqa: E402


def cw(start, end, score=1.0):
    return CandidateWindow(start_s=start, end_s=end, score=score)


def pair(*spans, modalities=None):
    windows = [cw(a, b, score=10 - i) for i, (a, b) in enumerate(spans)]
    ranked = [{"modality": (modalities or ["transcript"] * len(spans))[i], "marker": i, "rank": i + 1}
              for i in range(len(spans))]
    result = SearchResult(abstained=False, confidence=0.7, route="spoken", results=windows)
    audit = {"requested_route": "spoken", "winning_modality": ranked[0]["modality"], "ranked": ranked,
             "route_candidates": {"transcript": [{"x": 1}], "frame": []}}
    return result, audit


def test_overlap_rule_boundaries():
    a = SimpleNamespace(start_s=0.0, end_s=10.0)
    # shorter window is 10 s; overlap exactly 8 s (80%) is kept, above is dropped
    assert not overlaps_too_much(a, SimpleNamespace(start_s=2.0, end_s=20.0))
    assert not overlaps_too_much(a, SimpleNamespace(start_s=2.5, end_s=20.0))
    assert overlaps_too_much(a, SimpleNamespace(start_s=1.9, end_s=20.0))
    # nested short window: measured against the SHORTER duration
    assert overlaps_too_much(a, SimpleNamespace(start_s=3.0, end_s=4.0))
    # disjoint and merely touching windows never overlap
    assert not overlaps_too_much(a, SimpleNamespace(start_s=10.0, end_s=12.0))
    assert not overlaps_too_much(a, SimpleNamespace(start_s=20.0, end_s=30.0))


def test_compact_drops_duplicates_keeps_alignment_and_order():
    result, audit = pair((325.0, 331.6), (328.5, 331.6), (100.0, 108.0), (329.0, 332.0), (200.0, 206.0))
    before = (result.model_copy(deep=True), {k: list(v) if isinstance(v, list) else v for k, v in audit.items()})
    new_result, new_audit = compact_duplicates(result, audit)
    assert [(w.start_s, w.end_s) for w in new_result.results] == [(325.0, 331.6), (100.0, 108.0), (200.0, 206.0)]
    assert [a["marker"] for a in new_audit["ranked"]] == [0, 2, 4]
    assert len(new_result.results) == len(new_audit["ranked"])
    assert new_audit["route_candidates"] is audit["route_candidates"]
    assert new_audit["winning_modality"] == "transcript" and new_audit["requested_route"] == "spoken"
    assert new_result.confidence == 0.7 and new_result.abstained is False and new_result.route == "spoken"
    # inputs are not mutated
    assert result.results == before[0].results and audit["ranked"] == before[1]["ranked"]


def test_compact_keeps_first_and_compares_against_kept_only():
    # B is dropped (nested in A); C overlaps only B so it survives
    result, audit = pair((0.0, 10.0), (1.0, 9.0), (9.0, 20.0))
    new_result, _ = compact_duplicates(result, audit)
    assert [(w.start_s, w.end_s) for w in new_result.results] == [(0.0, 10.0), (9.0, 20.0)]


def test_compact_rule_is_purely_temporal_across_modalities():
    result, audit = pair((10.0, 18.0), (10.5, 17.5), modalities=["frame", "transcript"])
    new_result, new_audit = compact_duplicates(result, audit)
    assert len(new_result.results) == 1 and new_audit["ranked"][0]["modality"] == "frame"


def test_compact_noop_returns_same_objects_and_empty_ok():
    result, audit = pair((0.0, 5.0), (10.0, 15.0))
    assert compact_duplicates(result, audit) == (result, audit)
    empty = SearchResult(abstained=True, confidence=0.0, route="spoken", results=[])
    assert compact_duplicates(empty, {"ranked": []})[0] is empty


def test_compact_misaligned_input_rejected():
    result, audit = pair((0.0, 5.0), (10.0, 15.0))
    audit["ranked"].pop()
    with pytest.raises(ValueError):
        compact_duplicates(result, audit)


class Dup:
    def __init__(self):
        self.calls = []

    def search(self, query, variant):
        self.calls.append(variant)
        return pair((325.0, 331.6), (328.5, 331.6), (50.0, 58.0))


def dup_engine():
    catalog = {"videos": [entry("v1", True)]}
    return Engine(catalog=catalog, fits={}, searchers={"v1": Dup()}, encoders=FakeEncoders())


def test_engine_compact_runs_candidate_then_postprocesses():
    engine = dup_engine()
    compact = engine.search("v1", "q", "candidate-compact")
    assert compact.variant_key == "candidate-compact"
    assert engine.get("v1").calls == ["candidate"]
    assert len(compact.result.results) == 2 and len(compact.audit["ranked"]) == 2


def test_candidate_and_baseline_outputs_are_untouched_by_compaction():
    engine = dup_engine()
    searcher = engine.get("v1")
    raw_result, raw_audit = searcher.search("q", "candidate")
    for key in (None, "candidate", "baseline"):
        got = engine.search("v1", "q", key)
        assert got.result.model_dump() == raw_result.model_dump()
        assert got.audit == raw_audit
        assert len(got.result.results) == 3


def test_default_unknown_and_compact_registration():
    assert get_variant(None).key == "candidate"
    compact = get_variant("candidate-compact")
    assert compact.default is False and compact.release_variant == "candidate"
    assert compact.label == "Candidate, merged duplicates (development)"
    assert sum(v["default"] for v in list_variants()) == 1
    with pytest.raises(UnknownVariant):
        get_variant("candidate-compact ")
    with pytest.raises(UnknownVariant):
        Dup_engine = dup_engine()
        Dup_engine.search("v1", "q", "compact")


# (f) candidate-complete variant

from app.variants import prefer_complete  # noqa: E402


def spans_of(result):
    return [(w.start_s, w.end_s) for w in result.results]


def test_complete_promotes_best_ranked_container_and_keeps_the_rest():
    result, audit = pair((111.95, 114.49), (60.0, 70.0), (111.95, 120.57), (105.0, 114.49))
    new_result, new_audit = prefer_complete(result, audit)
    assert spans_of(new_result) == [(111.95, 120.57), (111.95, 114.49), (60.0, 70.0), (105.0, 114.49)]
    assert [a["marker"] for a in new_audit["ranked"]] == [2, 0, 1, 3]
    assert new_audit["ranked"][0]["promoted_from_rank"] == 3 and new_audit["ranked"][0]["rank"] == 3
    assert (new_result.confidence, new_result.abstained, new_result.route) == (0.7, False, "spoken")
    assert new_audit["route_candidates"] is audit["route_candidates"]
    # inputs untouched
    assert spans_of(result)[0] == (111.95, 114.49) and "promoted_from_rank" not in audit["ranked"][2]


def test_complete_leaves_other_cases_unchanged():
    # a later end but no earlier or equal start, a disjoint window, and an overlap that ends earlier
    result, audit = pair((256.9, 267.02), (247.28, 264.28), (258.0, 270.0), (10.0, 20.0))
    assert prefer_complete(result, audit) == (result, audit)
    assert prefer_complete(result, audit)[0] is result


def test_complete_ignores_frame_windows():
    result, audit = pair((10.0, 14.0), (8.0, 16.0), modalities=["frame", "transcript"])
    assert prefer_complete(result, audit)[0] is result
    result, audit = pair((10.0, 14.0), (8.0, 16.0), modalities=["transcript", "frame"])
    assert prefer_complete(result, audit)[0] is result
    empty = SearchResult(abstained=True, confidence=0.0, route="spoken", results=[])
    assert prefer_complete(empty, {"ranked": []})[0] is empty


def test_complete_variant_runs_the_candidate_search():
    variant = get_variant("candidate-complete")
    assert variant.release_variant == "candidate" and variant.postprocess == "complete"
    assert not variant.default
    with pytest.raises(ValueError):
        prefer_complete(pair((0.0, 1.0))[0], {"ranked": []})


# (g) candidate-both variant

from app import uncertain as unsure  # noqa: E402
from app.variants import run_search  # noqa: E402


class Routed:
    """Just enough of a searcher: which indexes exist and what the candidate was asked."""

    def __init__(self, speech=True, frames=True):
        self.transcript = SimpleNamespace(index=SimpleNamespace(passages=[1] if speech else []))
        self.frames = SimpleNamespace(index=SimpleNamespace(frames=[1] if frames else []))
        self.captions = ()
        self.calls = []

    def search(self, query, variant):
        self.calls.append(variant)
        return pair((0.0, 5.0))

    def candidate_speech(self, query):
        return []


def test_uncertain_needs_no_cue_and_both_indexes():
    assert unsure.uncertain(Routed(), "When does the dog jump?")
    assert not unsure.uncertain(Routed(), "What does the narrator say?")
    assert not unsure.uncertain(Routed(), "When is the dog shown?")
    assert not unsure.uncertain(Routed(speech=False), "When does the dog jump?")
    assert not unsure.uncertain(Routed(frames=False), "When does the dog jump?")


def test_certain_query_is_the_candidate_search_unchanged():
    searcher = Routed()
    result, audit = run_search(searcher, get_variant("candidate-both"), "When is the dog shown?")
    assert searcher.calls == ["candidate"] and "route_uncertain" not in audit
    assert [(w.start_s, w.end_s) for w in result.results] == [(0.0, 5.0)]


def test_uncertain_query_takes_the_mixed_path(monkeypatch):
    window = cw(8.0, 16.0)
    item = SimpleNamespace(window=window, modality="frame", confidence=0.4,
                           audit=lambda: {"modality": "frame"})
    monkeypatch.setattr(unsure, "frame_candidates", lambda *args: [item])
    monkeypatch.setattr(unsure, "mix_candidates", lambda speech, frames: speech + frames)
    searcher = Routed()
    result, audit = run_search(searcher, get_variant("candidate-both"), "When does the dog jump?")
    assert searcher.calls == []
    assert result.route == "mixed" and result.confidence == 0.4 and not result.abstained
    assert audit["route_uncertain"] and audit["winning_modality"] == "frame"
    assert len(audit["ranked"]) == len(result.results) == 1
