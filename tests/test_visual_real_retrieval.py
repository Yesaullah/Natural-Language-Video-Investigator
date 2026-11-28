"""Regression tests for visual publication and frozen fit provenance."""

from hashlib import sha256
import json

import numpy as np
import pytest

from scripts.charades_indexes import build_video, default_configs
from vi.eval.visual_eval import frozen_fit
from vi.schema import VideoMetadata
from vi.search.caption_index import load_caption_index
from vi.search.visual_provenance import VisualConfig


def test_caption_stage_retry_and_cache_invalidation(tmp_path, monkeypatch):
    monkeypatch.setattr("scripts.charades_indexes.version", lambda _: "fixture")
    media = tmp_path / "source.mp4"
    media.write_bytes(b"media identity")
    video = VideoMetadata(video_id="AB123", path=str(media), duration_s=3,
                          sha256=sha256(media.read_bytes()).hexdigest(), dataset="charades-sta", split="dev")
    config = default_configs()["B3"]
    destination = config.directory(tmp_path, video)
    calls = []

    def pixels(video_payload, config_payload):
        calls.append(video_payload["video_id"])
        assert "query" not in video_payload and "gold_windows" not in video_payload
        assert config_payload == config.model_dump()
        return {"captions": [{"start_s": 0.0, "end_s": 3.0, "sample_times_s": [0.0],
                              "text": "A person opens a door."}], "timings_s": {"caption_generation": 1}}

    class Embedder:
        failures = 1

        def corpus(self, texts):
            assert texts == ["A person opens a door."]
            if self.failures:
                self.failures -= 1
                raise RuntimeError("interrupted embedding")
            vectors = np.zeros((1, 1024), dtype=np.float32)
            vectors[0, 0] = 1
            return vectors

    embedder = Embedder()
    with pytest.raises(RuntimeError, match="interrupted embedding"):
        build_video(video, config, tmp_path, embedder=embedder, remote=pixels)
    assert not destination.exists()
    assert not list(destination.parent.glob(".building-*"))
    build_video(video, config, tmp_path, embedder=embedder, remote=pixels)
    build_video(video, config, tmp_path)
    assert calls == ["AB123", "AB123"]
    assert load_caption_index(destination, video.video_id, config=config).captions[0].start_s == 0

    for update in (
        {"indexing": {**config.indexing, "stride_s": 2}},
        {"revisions": {**config.revisions, "caption": "a" * 40}},
    ):
        changed = VisualConfig.model_validate({**config.model_dump(), **update})
        assert not changed.directory(tmp_path, video).exists()
        with pytest.raises(ValueError, match="configuration provenance"):
            load_caption_index(destination, video.video_id, config=changed)
    media.write_bytes(b"updated media identity")
    changed_video = video.model_copy(update={"sha256": sha256(media.read_bytes()).hexdigest()})
    assert not config.directory(tmp_path, changed_video).exists()
    with pytest.raises(ValueError, match="media changed"):
        build_video(video, config, tmp_path)


def test_visual_fit_rejects_a_different_index_population(tmp_path):
    path = tmp_path / "fit.json"
    path.write_text(json.dumps({
        "population": {"index_artifacts_sha256": "original"},
        "standardization": {"mean": 0.2, "sd": 0.05, "covered_bins": 2},
    }), encoding="utf-8")
    with pytest.raises(ValueError, match="provenance mismatch"):
        frozen_fit(path, {}, {"index_artifacts_sha256": "updated"})
