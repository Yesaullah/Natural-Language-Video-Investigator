import json
import shutil
import subprocess
import sys
from types import SimpleNamespace
import wave

import numpy as np
import pytest

from vi import transcript_pilot
from vi.schema import IndexMeta, VideoMetadata
from vi.search.dense import EncoderIdentity
from vi.search.index import MODEL_DIMENSION, MODEL_ID, TimedWord, load_transcript_index


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="FFmpeg is unavailable")
def test_decode_whisper_audio_resamples_stereo_to_mono(tmp_path):
    source = tmp_path / "stereo clip.wav"
    with wave.open(str(source), "wb") as audio:
        audio.setnchannels(2)
        audio.setsampwidth(2)
        audio.setframerate(48000)
        stereo = np.tile([8192, 8192], (4800, 1)).astype("<i2")
        audio.writeframes(stereo.tobytes())

    samples = transcript_pilot.decode_whisper_audio(source)
    assert samples.shape == (1600,)
    assert samples.dtype == np.float32
    assert np.isfinite(samples).all()
    assert 0.2 < samples[800] < 0.4


def test_passages_include_gaps_and_keep_a_clipped_tail():
    passages = transcript_pilot.build_passages(
        [(1.0, 3.0, " First "), (12.0, 14.0, "Second"), (15.0, 18.1, "Third")], 18.0,
    )
    assert [(p.unit_id, p.start_s, p.end_s, p.text) for p in passages] == [
        (0, 1.0, 14.0, "First Second"),
        (1, 12.0, 18.0, "Second Third"),
        (2, 15.0, 18.0, "Third"),
    ]


@pytest.mark.parametrize(("window", "status", "rank"), [((1, 3), 0, 1), ((15, 16), 1, None)])
def test_pilot_writes_and_verifies_portable_index(tmp_path, monkeypatch, capsys, window, status, rank):
    video_id = transcript_pilot.VIDEO_ID
    revision = "a" * 40
    video = VideoMetadata(
        video_id=video_id, path="input.webm", duration_s=20, sha256="b" * 64,
        dataset="pilot", split="pilot",
    )
    meta = IndexMeta(
        video_id=video_id, synthetic=False, config_hash="pilot-test",
        models={"text_embed": MODEL_ID}, revisions={"text_embed": revision},
    )
    passages = transcript_pilot.build_passages([(1, 5, "orbital station")], video.duration_s)
    embeddings = np.eye(1, MODEL_DIMENSION, dtype=np.float32)
    index_dir = tmp_path / "pilot"
    transcript_pilot.write_index(index_dir, video, passages, embeddings, meta)
    assert {path.name for path in index_dir.iterdir()} == set(transcript_pilot.INDEX_FILES)
    index = load_transcript_index(index_dir, video_id, synthetic=False)
    assert index.passages == passages
    np.testing.assert_array_equal(index.embeddings, embeddings)

    class FixedEncoder:
        def __init__(self, revision):
            self.identity = EncoderIdentity(MODEL_ID, revision, MODEL_DIMENSION, "query", False)

        def __call__(self, query):
            return embeddings[0]

    monkeypatch.setattr(transcript_pilot, "QwenQueryEncoder", FixedEncoder)
    monkeypatch.setattr(sys, "argv", [
        "vi.transcript_pilot", "--index-dir", str(index_dir),
        "--query", "orbital station", "--query", "outpost in space",
        "--expected-window", str(window[0]), str(window[1]),
    ])
    assert transcript_pilot.main() == status
    report = json.loads(capsys.readouterr().out)
    assert report["passed"] is (status == 0)
    assert [check["first_overlapping_rank"] for check in report["checks"]] == [rank, rank]
    assert report["checks"][0]["search"]["results"][0]["evidence"]["transcript"] == ["orbital station"]


requires_ffmpeg = pytest.mark.skipif(
    not all(shutil.which(tool) for tool in ("ffmpeg", "ffprobe")), reason="requires FFmpeg tools",
)


def round_trip(directory, duration, passages, timeline):
    video = VideoMetadata(video_id="pilot", path="input", duration_s=duration, sha256="a" * 64,
                          dataset="pilot", split="pilot")
    meta = IndexMeta(video_id="pilot", synthetic=False, config_hash="timed-test",
                     models={"text_embed": MODEL_ID}, revisions={"text_embed": "b" * 40})
    vectors = np.eye(len(passages), MODEL_DIMENSION, dtype=np.float32)
    transcript_pilot.write_index(directory, video, passages, vectors, meta, timeline)
    return load_transcript_index(directory, "pilot", synthetic=False)


def segment(*words):
    return SimpleNamespace(text="".join(w[2] for w in words), words=[
        SimpleNamespace(start=s, end=e, word=text) for s, e, text in words
    ])


@requires_ffmpeg
def test_video_clock_preserves_delayed_and_discontinuous_audio(tmp_path):
    source = tmp_path / "delayed.mkv"
    subprocess.run([
        "ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=s=16x16:d=6",
        "-itsoffset", "2", "-f", "lavfi", "-i", "sine=duration=3:sample_rate=16000",
        "-af", "aselect='not(between(n,16,30))'", "-c:a", "pcm_s16le", "-c:v", "ffv1", str(source),
    ], check=True)
    duration, has_audio = transcript_pilot.probe_media(source)

    def recognize(samples):
        active = np.flatnonzero(np.abs(samples) > 0.02)
        assert 2 <= active[0] / 16000 < 2.01
        assert np.max(np.abs(samples[52000:62000])) == 0
        assert active[-1] / 16000 == pytest.approx(5, abs=0.01)
        return [segment((2.02, 2.53, " First"), (4.25, 4.75, " second"))]

    passages, timeline = transcript_pilot.index_audio(source, duration, has_audio, recognize)
    index = round_trip(tmp_path / "index", duration, passages, timeline)
    assert index.timeline.words == (TimedWord(2.02, 2.53, " First"), TimedWord(4.25, 4.75, " second"))
    assert index.timeline.ranges == ((0, 1), (1, 2))


def test_long_pause_is_uncovered_in_search_and_evidence(tmp_path):
    from vi.search.pipeline import TranscriptSearch
    from vi.search.settings import FIXTURE_STANDARDIZATION, SearchSettings
    from vi.search.windows import project_passages

    passages, timeline = transcript_pilot.timed_passages([
        segment((0.2, 0.8, " bicycle"), (90.2, 90.6, " comet")),
        segment((90.7, 91.5, " landing")),
    ], 91)
    index = round_trip(tmp_path / "index", 91, passages, timeline)
    assert index.timeline == timeline
    assert [p.text for p in index.passages] == ["bicycle", "comet landing", "landing"]
    assert index.timeline.words[-1].end_s == 91
    bins = project_passages(index.passages, np.ones(3), 91, index.timeline)
    assert np.isneginf(bins[1:90]).all()
    search = TranscriptSearch(index, SearchSettings(dense_weight=0))
    result = search.search("comet", None, FIXTURE_STANDARDIZATION)
    top = result.results[0]
    assert (top.start_s, top.end_s) == (90, 91)
    assert top.evidence.transcript == ["comet landing"]


@requires_ffmpeg
@pytest.mark.parametrize("mode", ["no_audio", "digital_silence", "empty_asr"])
def test_empty_transcript_round_trip(mode, tmp_path):
    from vi.search.pipeline import TranscriptSearch
    from vi.search.settings import FIXTURE_STANDARDIZATION, SearchSettings

    source = tmp_path / "media.mkv"
    inputs = {"no_audio": "color=s=16x16:d=1", "digital_silence": "anullsrc=d=1",
              "empty_asr": "sine=duration=1"}
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", inputs[mode],
                    "-c:v", "ffv1", "-c:a", "pcm_s16le", str(source)], check=True)
    duration, has_audio = transcript_pilot.probe_media(source)
    assert has_audio == (mode != "no_audio")
    def recognize(samples):
        assert mode == "empty_asr"
        return iter(())
    passages, timeline = transcript_pilot.index_audio(source, duration, has_audio, recognize)
    index = round_trip(tmp_path / "index", duration, passages, timeline)
    assert index.timeline.status == ("no_audio" if mode == "no_audio" else "no_speech")
    assert index.embeddings.shape == (0, MODEL_DIMENSION)
    result = TranscriptSearch(index, SearchSettings(dense_weight=0)).search("hello", None, FIXTURE_STANDARDIZATION)
    assert result.abstained and not result.results


@requires_ffmpeg
def test_corrupt_input_cannot_publish_as_silent(tmp_path):
    source = tmp_path / "broken.mkv"
    source.write_bytes(b"broken media")
    with pytest.raises(subprocess.CalledProcessError):
        transcript_pilot.probe_media(source)

def test_untimed_whisper_fragments_do_not_abort_indexing(tmp_path):
    passages, timeline = transcript_pilot.timed_passages([
        segment((0.5, 0.5, " isolated")),
        segment((4.0, 4.3, " audible")),
        segment((4.4, 4.4, " punctuation")),
        segment((7.0, 7.4, " later")),
        segment((9.0, 9.0, " isolated tail")),
    ], 10)
    assert [p.text for p in passages] == ["audible punctuation", "later"]
    assert timeline.ranges == ((0, 2), (2, 3))
    assert round_trip(tmp_path / "index", 10, passages, timeline).timeline == timeline
