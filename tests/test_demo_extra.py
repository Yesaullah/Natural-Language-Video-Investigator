"""The extra demo video builder names its inputs one by one and cannot reach held-out media."""
import json
from pathlib import Path

import pytest

from scripts import demo_extra_index as extra

HELD_OUT = ("ac-02-skate-paris", "ac-08-farm-drive", "mx-10-whiskers", "mx-03-desert-painter",
            "sp-04-jimmy-wales", "sp-02-pale-red-dot")


def test_named_dev_inputs_only():
    assert sorted(extra.MEDIA) == ["ac-01-bmx", "mx-08-outreach-dashboard", "sp-03-alyssa-wright",
                                   "sp-06-david-suzuki"]
    for path in [*extra.MEDIA.values(), *(item["source"] for item in extra.DERIVED.values())]:
        assert not any(name in path for name in HELD_OUT)
        assert "*" not in path


@pytest.mark.parametrize("video_id", [*HELD_OUT, "ac-09-origami", ".."])
def test_other_videos_refused_before_any_file_access(video_id, monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("file access before the allow-list check")

    monkeypatch.setattr(Path, "read_bytes", forbidden)
    monkeypatch.setattr(extra, "probe_media", forbidden)
    with pytest.raises(ValueError, match="Not an extra demo video"):
        extra.video(video_id)


def test_configs_are_the_frozen_team_configs():
    configs = extra.configs()
    assert configs["B2"].device == configs["B3"].device == "cuda"
    assert configs["B2"].config_hash.startswith("47e36134")
    assert configs["B3"].config_hash.startswith("0e837fb4")
    assert configs["B3"].indexing["max_new_tokens"] == 48


def test_query_embedding_caches_are_bounded():
    from app import engine

    assert engine.SpeechEncoder.__call__.cache_info().maxsize == engine.QUERY_CACHE_SIZE
    fits = json.loads((engine.ROOT / "app/fits.json").read_bytes())
    assert engine.Encoders(fits).frame_query.cache_info().maxsize == engine.QUERY_CACHE_SIZE
