from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from scripts.team_final_dev import fit_threshold, immutable, infer, paired_score
from vi.schema import CandidateWindow, Evidence, FrameRecord, QueryLabel, SearchResult, SplitManifest, TranscriptUnit
from vi.search.frame_search import FrameSearch
from vi.search.index import TimedWord, WordTimeline
from vi.search.pipeline import TranscriptSearch
from vi.search.release import (
    Ranked, ReleaseSearch, SentenceSearch, bounds, frame_candidates, local_captions,
    mix_candidates, route_query, sentence_ranges,
)
from vi.search.settings import FIXTURE_SETTINGS, FIXTURE_STANDARDIZATION


@pytest.mark.parametrize(("text", "speech", "frames", "expected"), [
    ("Which feature does the narrator recommend?", True, True, ("spoken", "spoken")),
    ("What suddenly LOOKED LIKE a clamp?", True, True, ("visual", "visual")),
    ("Why was the paper folded?", True, True, ("mixed", "mixed")),
    ("Where was the file sent?", True, True, ("visual", "visual")),
    ("Who oversees this selection?", True, True, ("spoken", "spoken")),
    ("Who oversees this selection?", False, True, ("visual", "visual")),
    ("Why does the model move?", False, True, ("mixed", "visual")),
    ("How was it shown?", True, False, ("visual", "spoken")),
    ("Why did she?", False, False, ("spoken", "empty")),
])
def test_route_uses_whole_words_and_known_modalities(text, speech, frames, expected):
    assert route_query(text, speech=speech, frames=frames) == expected


def test_sentence_split_without_punctuation_and_pause():
    words = [TimedWord(i / 2, i / 2 + 0.1, " term") for i in range(32)]
    words.append(TimedWord(18, 18.3, " last"))
    assert list(sentence_ranges(words)) == [(0, 30), (30, 32), (32, 33)]


def test_sentence_crosses_passage_and_expands_causal_continuation():
    words = (TimedWord(0, 0.5, " The"), TimedWord(0.5, 1, " slate"),
             TimedWord(1, 1.5, " clears."), TimedWord(2, 3, " Because"),
             TimedWord(3, 4, " cleanup"), TimedWord(4, 5, " matters."),
             TimedWord(5, 6, " Unrelated."))
    ranges = ((0, 2), (2, 3), (3, 6), (6, 7))
    passages = tuple(TranscriptUnit(unit_id=i, start_s=words[a].start_s, end_s=words[b-1].end_s,
                                   text="".join(word.text for word in words[a:b]).strip())
                     for i, (a, b) in enumerate(ranges))
    vectors = np.array([[1.0, 0.0], [1, 0], [-1, 0], [0, 1]])
    idx = SimpleNamespace(timeline=WordTimeline(words, ranges, "speech"), passages=passages,
                          embeddings=vectors, video=SimpleNamespace(duration_s=6), provenance=None)
    sentences = SentenceSearch(TranscriptSearch(idx, FIXTURE_SETTINGS),
                               lambda texts: np.array([[1, 0] if text == "The slate clears." else [-1, 0]
                                                       for text in texts]))
    assert sentences.sentences[0] == (0, 3)
    assert (0, 6) in sentences.ranges
    ranked = sentences.rank("Why slate?", lambda _: np.array([1, 0]), FIXTURE_STANDARDIZATION)
    assert ranked[0].source == (0, 3)
    assert ranked[0].details["passage_ids"] == [0, 1, 3]
    assert ranked[0].details["playback_word_range"] == (0, 6)
    assert ranked[0].window.evidence.transcript == ["The slate clears. Because cleanup matters."]
    assert bounds(ranked[0].window) == (0, 5)
    assert len({bounds(item.window) for item in ranked}) == len(ranked)


def fixture_frames():
    frames = tuple(FrameRecord(frame_id=i, t_s=time, jpg_path=f"{i}.jpg")
                   for i, time in enumerate([0.1, 3.05, 11.1, 23.9]))
    idx = SimpleNamespace(frames=frames, video=SimpleNamespace(duration_s=24), directory=Path("."),
                          meta=SimpleNamespace(synthetic=True),
                          embeddings=np.array([[1, 0], [0.9, 0.4], [0.7, 0.7], [0.5, 0.9]]))
    return FrameSearch(idx, lambda _: np.array([1, 0]))


def test_frames_expand_all_anchors_deduplicate_and_shift_at_edges():
    frames = fixture_frames()
    ranked = frame_candidates(frames, "a prop is pushed", ())
    assert [item.source for item in ranked] == [(0,), (2,), (3,)]
    assert [bounds(item.window) for item in ranked] == [(0, 8), (7.1, 15.1), (16, 24)]
    assert ranked[-1].details["anchor_timestamp_s"] == 23.9
    legacy = frames.search("a prop is pushed", playback="fixed-8s").results
    assert [bounds(item) for item in legacy] == [(0, 8), (3, 4), (11, 12), (23, 24)]


def test_empty_speech_and_frame_paths_fall_back_consistently():
    transcript = SimpleNamespace(index=SimpleNamespace(passages=()))
    search = ReleaseSearch(transcript, None, FIXTURE_STANDARDIZATION, fixture_frames(), None)
    for variant in ("baseline", "candidate"):
        result, audit = search.search("Why did the narrator say this?", variant)
        assert (audit["requested_route"], result.route, result.abstained) == ("spoken", "visual", False)

    empty = SimpleNamespace(index=SimpleNamespace(frames=()))
    release = ReleaseSearch(transcript, None, FIXTURE_STANDARDIZATION, empty, None)
    for variant in ("baseline", "candidate"):
        result, _ = release.search("What is shown?", variant)
        assert result.abstained and result.confidence == 0 and result.results == []


def test_distant_caption_and_end_boundary_do_not_corroborate_frame():
    frame = CandidateWindow(start_s=4, end_s=12, score=1)
    evidence = local_captions(frame, 8, [(0, "Exact keyword at an unrelated point", [12, 80]),
                                        (1, "Nearby", [4, 7, 9]), (2, "Edge", [4])])
    assert evidence == [{"caption_id": 1, "timestamp_s": 7, "text": "Nearby"},
                        {"caption_id": 2, "timestamp_s": 4, "text": "Edge"}]


def ranked(start, end, modality, rank):
    evidence = Evidence(transcript=["spoken"] if modality == "transcript" else [],
                        frames=["frame.jpg"] if modality == "frame" else [])
    window = CandidateWindow(start_s=start, end_s=end, score=1 / rank, evidence=evidence)
    return Ranked(window, modality, (rank,), rank, 0.8, (start, end), 0.4, {})


def test_mixed_agreement_and_ties_preserve_winner_bounds_and_real_evidence():
    speech = [ranked(1, 5, "transcript", 1), ranked(6, 7, "transcript", 2)]
    frames = [ranked(6, 10, "frame", 1), ranked(0, 8, "frame", 2), ranked(1, 5, "frame", 3)]
    mixed = mix_candidates(speech, frames)
    assert bounds(mixed[0].window) == (6, 7)
    assert mixed[0].modality == "transcript"
    assert mixed[0].confidence == 0.8
    assert mixed[0].details["corroboration"]["evidence_bounds_s"] == (6, 10)
    assert bounds(mixed[1].window) == (1, 5)
    assert mixed[1].window.evidence.frames == ["frame.jpg"]
    assert len([item for item in mixed if bounds(item.window) == (1, 5)]) == 1
    first = ranked(1, 5, "frame", 1)
    same = mix_candidates(speech[:1], [first])
    assert len(same) == 1 and same[0].modality == "transcript"


def label(vid, qid="q01"):
    return QueryLabel(video_id=vid, qid=qid, query="Where is the prop?", answerable=True,
                      gold_windows=[(0, 2)], qtype="visual", author="example")


def test_calibration_rejects_split_and_hash_leakage():
    counts = {"dev": 30, "cal": 30, "test": 60}
    records = [
        {"video_id": f"{prefix}{i:04d}", "dataset": "charades-sta", "split": split,
         "source_split": "test" if split == "test" else "train"}
        for split, prefix in zip(counts, "ABC", strict=True) for i in range(counts[split])
    ]
    manifest = SplitManifest(dataset="charades-sta", seed=42, sampling_convention="fixture",
                             split_counts={**counts, "total": 120}, records=records)
    with pytest.raises(ValueError, match="calibration split"):
        fit_threshold([label("A0000")], {}, manifest, [], {"A0000": "0" * 64})
    with pytest.raises(ValueError, match="overlaps"):
        fit_threshold([label("B0000")], {}, manifest, ["0" * 64], {"B0000": "0" * 64})
    with pytest.raises(ValueError, match="every route"):
        fit_threshold([label("B0000")], {("B0000", "q01"): SearchResult(
            abstained=True, confidence=0, route="visual")}, manifest, [], {"B0000": "0" * 64})


def test_inference_invariant_to_gold_and_saved_score_is_deterministic():
    first = label("ac-03-lacemaking")
    altered = first.model_copy(update={"gold_windows": [], "qid": "q77", "qtype": None,
                                       "answerable": False, "neg_type": "near_miss"})
    searches = SimpleNamespace(open=lambda _: ReleaseSearch(SimpleNamespace(index=SimpleNamespace(passages=())),
                           None, FIXTURE_STANDARDIZATION, fixture_frames(), None))
    for variant in ("baseline", "candidate"):
        fixed = infer(searches, [(first.video_id, first.query)], variant)
        altered_gold = infer(searches, [(altered.video_id, altered.query)], variant)
        assert fixed == altered_gold

    predictions = {variant: {(first.video_id, first.qid): SearchResult.model_validate_json(
        infer(searches, [(first.video_id, first.query)], variant)[0][0].model_dump_json())}
        for variant in ("baseline", "candidate")}
    score = paired_score([first], predictions, cutoff=0.5, count=10, seed=42)
    assert score == paired_score([first], predictions, cutoff=0.5, count=10, seed=42)
    assert score["decision"]["status"] == "retain_baseline"


def test_immutable_report_can_be_reused_and_refuses_overwrite(tmp_path):
    path = tmp_path / "predictions.json"
    immutable(path, {"predictions": [1]})
    original = path.read_bytes()
    immutable(path, {"predictions": [1]})
    with pytest.raises(ValueError, match="Refusing to replace"):
        immutable(path, {"predictions": [2]})
    assert path.read_bytes() == original
