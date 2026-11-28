import csv
import json
import math
from types import SimpleNamespace

import pytest

from scripts import team_final_holdout as holdout, team_final_review as review
from scripts import team_public_calibration as public_calibration
from vi.schema import CandidateWindow, QueryLabel, SearchResult, SplitManifest, VideoMetadata
from vi.search.visual_provenance import check_real_video
from vi.transcript_pilot import file_sha256


def fixture_labels():
    return [
        QueryLabel(video_id="fixture", qid=f"q{i:02}", query=f"Question {i}?", answerable=i <= 4,
                   gold_windows=[(1, 3)] if i <= 4 else [], neg_type=None if i <= 4 else "near_miss",
                   author="Author", verifier="Independent")
        for i in range(1, 7)
    ]


def test_private_run_applies_frozen_threshold_and_refuses_repeat(tmp_path, monkeypatch):
    labels = fixture_labels()
    sheet, config, calibration, attestation = (
        tmp_path / name for name in ("labels.jsonl", "freeze.json", "cal.json", "heldout-inputs.json")
    )
    sheet.write_text("\n".join(q.model_dump_json() for q in labels), encoding="utf-8")
    video = VideoMetadata(video_id="fixture", path="fixture.mp4", duration_s=5, sha256="s",
                          dataset="team", split="test")
    attestation.write_text(json.dumps({
        "protocol_sha256": "p", "videos": {"fixture": {"video": video.model_dump()}},
        "manifest_sha256": file_sha256(holdout.inputs.MANIFEST),
    }))
    calibration.write_text(json.dumps({
        "status": "validated", "protocol_sha256": "p", "thresholds": {"baseline": 0.4, "candidate": 0.5},
    }))
    freeze = {"variant": "candidate", "threshold": 0.5, "protocol_sha256": "p",
              "inputs_sha256": file_sha256(attestation), "labels_sha256": file_sha256(sheet),
              "calibration_sha256": file_sha256(calibration)}
    config.write_text(json.dumps(freeze))
    args = SimpleNamespace(out=tmp_path, freeze=config, labels=sheet, calibration=calibration)
    protocol = {"metrics": {"iou_cutoff": 0.5}}
    monkeypatch.setattr(holdout.release, "LocalSearches", lambda *args, **kwargs: None)
    calls = []

    def infer(searches, queries, variant):
        assert queries == [(q.video_id, q.query) for q in labels]
        assert variant == "candidate"
        calls.append(variant)
        return [(SearchResult(
            results=[CandidateWindow(start_s=1, end_s=3, score=0.5)] if score else [],
            route="visual" if score else "empty", confidence=score, abstained=not score,
        ), {}) for score in (0.5, 0.49, 0.6, 0, 0.9, 0)]

    monkeypatch.setattr(holdout.release, "infer", infer)
    holdout.run(args, protocol, "p", {"fixture"})
    report = json.loads((tmp_path / "heldout-report.json").read_bytes())
    assert {k: report["counts"][k] for k in (
        "false_answers", "false_abstentions", "accepted_correct_hits", "raw_hits",
    )} == {"false_answers": 1, "false_abstentions": 2, "accepted_correct_hits": 2, "raw_hits": 3}
    with pytest.raises(ValueError, match="already exists"):
        holdout.run(args, protocol, "p", {"fixture"})
    sheet.write_text("", encoding="utf-8")
    with pytest.raises(ValueError, match="labels_sha256"):
        holdout.run(args, protocol, "p", {"fixture"})
    assert calls == ["candidate"]


def test_blinded_aggregation_flags_loss_and_defers_uncertain(tmp_path):
    sheet = tmp_path / "judgments.csv"
    labels = {(q.video_id, q.qid): q for q in fixture_labels()}
    key = {"R01": {"query_key": ["fixture", "q01"], "arms": {"A": "candidate", "B": "baseline"}}}

    def respond(a, b):
        with sheet.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream)
            writer.writerow(review.FIELDS)
            for arm, verdict in zip("AB", (a, b), strict=True):
                writer.writerow(("R01", arm, verdict, "Evidence missing", "Independent"))
        return review.aggregate(sheet, key, labels)

    assert respond("", "")["blank"] == 2
    assert respond("uncertain", "complete")["status"] == "pending"
    assert respond("complete", "incomplete")["status"] == "passed"
    failed = respond("incomplete", "complete")
    assert failed["status"] == "failed" and failed["preservation_losses"] == ["R01"]


@pytest.mark.parametrize(("dataset", "split"), [("team", "test"), ("ytcommentqa", "cal")])
def test_reserved_frame_provenance_requires_explicit_matching_identity(dataset, split):
    video = VideoMetadata(video_id="fixture", path="fixture.mp4", duration_s=5,
                          sha256="a" * 64, dataset=dataset, split=split)
    raw = {"media_sha256": video.sha256}
    with pytest.raises(ValueError, match="provenance"):
        check_real_video(raw, video, video)
    with pytest.raises(ValueError, match="provenance"):
        check_real_video(raw, video, allow_reserved=True)
    with pytest.raises(ValueError, match="provenance"):
        check_real_video(raw, video, video.model_copy(update={"split": "dev"}), allow_reserved=True)
    check_real_video(raw, video, video, allow_reserved=True)


def test_public_review_requires_full_negative_verification_and_preserves_query(tmp_path):
    sheet = tmp_path / "review.csv"
    source = {"1": {"videoID": "fixture", "question": "Why did she push that button?",
                    "answerability": [0]}}
    row = ["1", "fixture", "absent verified", "Independent", "", "", "", "The step is absent."]

    def write():
        with sheet.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(public_calibration.FIELDS)
            writer.writerow(row)

    write()
    with pytest.raises(ValueError, match="full viewing"):
        public_calibration.reviewed_labels(sheet, source)
    row[4] = "yes"
    write()
    label, = public_calibration.reviewed_labels(sheet, source)
    assert label.query == source["1"]["question"]
    assert label.verifier == "Independent" and label.neg_type == "near_miss"
    assert public_calibration.route_counts([label], {"fixture": True}) == {("mixed", False): 1}
    row[1] = "different"
    write()
    with pytest.raises(ValueError, match="Video ID mismatch"):
        public_calibration.reviewed_labels(sheet, source)


@pytest.mark.parametrize("dataset", ["tvr", "ytcommentqa"])
def test_public_threshold_handles_empty_negatives_and_tied_confidence(dataset):
    manifest = SplitManifest(
        dataset=dataset, seed=42, sampling_convention="fixture",
        split_counts={"dev": 0, "cal": 1, "test": 0, "total": 1},
        records=[{"dataset": dataset, "video_id": "fixture", "split": "cal"}],
    )
    labels, predictions = [], {}
    rows = ((True, "spoken", 0.2), (True, "visual", 0.8), (True, "mixed", 0.9),
            (False, "spoken", 0.7), (False, "visual", 0.7), (False, "mixed", 0.9),
            (False, "visual", 0.2), (False, "empty", 0.0))
    for index, (answerable, route, confidence) in enumerate(rows):
        label = QueryLabel(video_id="fixture", qid=str(index), query=f"Question {index}?",
                           answerable=answerable, gold_windows=[(1, 3)] if answerable else [],
                           neg_type=None if answerable else "near_miss", verifier="Independent")
        labels.append(label)
        predictions[holdout.release.key_for(label)] = SearchResult(
            route=route, confidence=confidence, abstained=not confidence,
            results=[CandidateWindow(start_s=1, end_s=3, score=confidence)] if confidence else [],
        )
    fit = holdout.release.fit_threshold(labels, predictions, manifest, [], {"fixture": "a" * 64})
    assert fit["threshold"] == math.nextafter(0.7, math.inf)
    counts = holdout.operating_point(labels, predictions, fit["threshold"], cutoff=0.5)
    assert (counts["false_answers"], counts["false_abstentions"], counts["accepted_correct_hits"]) == (1, 1, 2)


def test_public_fit_publishes_frozen_thresholds_for_both_systems(tmp_path, monkeypatch):
    vid = "public-fixture"
    video = VideoMetadata(video_id=vid, path=str(tmp_path / f"{vid}.mp4"), duration_s=5,
                          sha256="a" * 64, dataset="ytcommentqa", split="cal")
    review_sheet = tmp_path / "review.csv"
    review_sheet.write_text("frozen labels", encoding="utf-8")
    reserved = tmp_path / "reserved.json"
    reserved.write_text(json.dumps({
        "verified_by": "Custodian", "video_ids": ["reserved"], "media_sha256": ["b" * 64],
    }), encoding="utf-8")
    (tmp_path / "shortlist-media.json").write_text("{}", encoding="utf-8")
    queries = ("What did she say?", "What did she fold?", "Why did she push the button?")
    labels = [
        QueryLabel(video_id=vid, qid=f"{index}-{answerable}", query=query, answerable=answerable,
                   gold_windows=[(1, 3)] if answerable else [],
                   neg_type=None if answerable else "near_miss", verifier="Independent")
        for index, query in enumerate(queries) for answerable in (True, False)
    ]
    attestation = {vid: {"video": video.model_dump(), "inputs": {"B1": {"status": "speech", "count": 3}}}}
    monkeypatch.setattr(public_calibration, "build_inputs", lambda *a, **kw: attestation)
    monkeypatch.setattr(holdout.release, "LocalSearches", lambda *a, **kw: object())

    def infer(searches, requests, variant):
        assert requests == [(vid, label.query) for label in labels]
        for index, (_, query) in enumerate(requests):
            _, route = public_calibration.route_query(query, speech=True, frames=True)
            yield SearchResult(
                route=route, confidence=0.8 if index % 2 == 0 else 0.2, abstained=False,
                results=[CandidateWindow(start_s=1, end_s=3, score=1.0)],
            ), {}

    monkeypatch.setattr(holdout.release, "infer", infer)
    args = SimpleNamespace(reserved=reserved, review=review_sheet, out=tmp_path / "out", source=tmp_path)
    public_calibration.fit(args, labels, {vid: video}, {"metrics": {"iou_cutoff": 0.5}},
                           "protocol-hash", file_sha256(review_sheet))
    result = json.loads((args.out / "calibration.json").read_bytes())
    assert result["status"] == "validated"
    assert result["protocol_sha256"] == "protocol-hash"
    for system in ("baseline", "candidate"):
        assert result["thresholds"][system] == math.nextafter(0.2, math.inf)
        assert result["operating_points"][system]["accepted_correct_hits"] == 3
        assert result["operating_points"][system]["false_answers"] == 0
