"""Live upload: provenance, guards, job handling and a model-free pass through the real app."""
from __future__ import annotations

import io
import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest
from scipy.special import expit

from app import uploads
from app.dto_models import Health, SearchResponse, UploadJob, VideoInfo
from app.engine import Engine
from app.media import FrameStore
from app.server import create_app
from scripts.charades_indexes import decode_frames, index_frames
from scripts.demo_upload_shared import check_job, save_raw
from tests.asgi_client import ASGIClient
from vi.schema import IndexMeta, VideoMetadata
from vi.search.dense import QwenQueryEncoder
from vi.search.index import MODEL_DIMENSION
from vi.search.visual_provenance import VisualConfig, check_real_video
from vi.transcript_pilot import file_sha256, timed_passages, write_index

ROOT = Path(__file__).resolve().parent.parent
FITS = json.loads((ROOT / "app" / "fits.json").read_bytes())
SHA = "a" * 64
LOCAL = {"host": "127.0.0.1:8000"}


def video(dataset="demo", split="upload", video_id="upload-0123456789ab", duration=10.0, path=None):
    return VideoMetadata(video_id=video_id, path=path or f"app/uploads/{video_id}/clip.mp4",
                         duration_s=duration, sha256=SHA, dataset=dataset, split=split)


# ------------------------------------------------------------------ provenance

def test_upload_source_is_accepted_without_the_reserved_path():
    check_real_video({"media_sha256": SHA}, video(), video())


@pytest.mark.parametrize("dataset,split", [("demo", "test"), ("demo", "cal"), ("demo", "dev"),
                                           ("demo", "pilot"), ("team", "upload")])
@pytest.mark.parametrize("allow_reserved", [False, True])
def test_no_other_demo_source_exists_even_on_the_reserved_path(dataset, split, allow_reserved):
    other = video(dataset, split)
    with pytest.raises(ValueError, match="provenance"):
        check_real_video({"media_sha256": SHA}, other, other, allow_reserved=allow_reserved)


def test_held_out_still_needs_the_reserved_path():
    held = video("team", "test")
    with pytest.raises(ValueError, match="provenance"):
        check_real_video({"media_sha256": SHA}, held, held)
    check_real_video({"media_sha256": SHA}, held, held, allow_reserved=True)  # unchanged


def test_upload_index_cannot_stand_in_for_a_held_out_video():
    with pytest.raises(ValueError, match="provenance"):
        check_real_video({"media_sha256": SHA}, video(), video("team", "test"), allow_reserved=True)


# ------------------------------------------------------------------ worker guard

def test_worker_accepts_only_normalized_uploads_with_pinned_frame_settings():
    good = uploads.frame_config(FITS, "cuda")
    check_job(video(), good)
    for bad in (video("team", "dev"), video(duration=121.0), video(path="app/uploads/other/clip.mp4"),
                video(video_id="sp-01-jane-goodall")):
        with pytest.raises(ValueError, match="normalized uploaded demo clip"):
            check_job(bad)
    for bad in (uploads.frame_config(FITS, "cpu"),
                good.model_copy(update={"revisions": {"siglip": "0" * 40}})):
        with pytest.raises(ValueError, match="pinned frame index settings"):
            check_job(video(), bad)


# ------------------------------------------------------------------ names, size, mode

@pytest.mark.parametrize("name", [
    "ac-02-skate-paris.webm", "AC-08 Farm Drive.mp4", "mx_10_whiskers.mkv", "copy of mx-03-desert-painter.ogv",
    "sp-04-jimmy-wales (1).mp4", r"C:\videos\sp-02-pale-red-dot.webm",
])
def test_held_out_file_names_are_refused(name):
    with pytest.raises(uploads.UploadError) as caught:
        uploads.check_name(name)
    assert caught.value.code == "reserved_file"


@pytest.mark.parametrize("name", ["notes.txt", "list.m3u8", "clip", "", None])
def test_unsupported_names_are_refused(name):
    with pytest.raises(uploads.UploadError) as caught:
        uploads.check_name(name)
    assert caught.value.code == "unsupported_file"


def test_title_is_cleaned_and_bounded():
    assert uploads.check_name("../..\\My <script> clip.MP4") == (".mp4", "My script clip")
    assert len(uploads.check_name("x" * 200 + ".webm")[1]) == 60
    assert uploads.check_name("@@@.mov")[1] == "Uploaded clip"


def test_size_limit_and_empty_file(tmp_path):
    with pytest.raises(uploads.UploadError, match="larger"):
        uploads.save_stream(io.BytesIO(b"x" * 11), tmp_path / "a", limit=10)
    with pytest.raises(uploads.UploadError, match="empty"):
        uploads.save_stream(io.BytesIO(b""), tmp_path / "b", limit=10)


def test_mode_is_off_unless_explicitly_enabled():
    assert uploads.upload_mode(env={}) == "off"
    assert uploads.upload_mode(env={"DEMO_ALLOW_MODAL": "0"}) == "off"
    assert uploads.upload_mode(env={"DEMO_ALLOW_MODAL": "true"}) == "off"
    assert uploads.upload_mode(env={"DEMO_ALLOW_MODAL": "1"}) == "modal"
    assert uploads.upload_mode(env={"DEMO_UPLOAD_MODE": "modal"}) == "off"
    assert uploads.upload_mode(env={"DEMO_UPLOAD_MODE": "local"}) == "local"
    assert uploads.upload_mode(False, env={"DEMO_ALLOW_MODAL": "1"}) == "off"


# ------------------------------------------------------------------ job handling

def manager(tmp_path, indexer=None, normalizer=None, register=lambda entry: None, **kw):
    def copy(source, clip, demuxer):
        shutil.copyfile(source, clip)

    def unused(*_):
        raise AssertionError("indexer must not run")

    return uploads.UploadManager(register, indexer or unused, root=tmp_path / "uploads",
                                 normalizer=normalizer or copy, background=False, **kw)


def test_unreadable_file_fails_with_a_message_and_keeps_no_source(tmp_path):
    jobs = manager(tmp_path, normalizer=uploads.normalize)
    queued = jobs.create("broken.mp4", io.BytesIO(b"not a video"))
    done = jobs.status(queued["job_id"])
    assert (done["state"], done["message"]) == ("failed", "This file could not be read as a video.")
    assert list((tmp_path / "uploads" / queued["job_id"]).iterdir()) == []


def test_unexpected_errors_are_not_shown_to_the_page(tmp_path):
    def explode(source, clip, demuxer):
        raise RuntimeError(r"C:\secret\path")

    jobs = manager(tmp_path, normalizer=explode)
    done = jobs.status(jobs.create("a.mp4", io.BytesIO(b"x"))["job_id"])
    assert (done["state"], done["message"]) == ("failed", uploads.FAILED)
    assert list((tmp_path / "uploads" / done["job_id"]).iterdir()) == []  # the original is not kept


def test_only_one_upload_runs_at_a_time(tmp_path):
    seen = []

    def normalizer(source, clip, demuxer):
        with pytest.raises(uploads.UploadError) as caught:
            jobs.create("b.mp4", io.BytesIO(b"y"))
        seen.append(caught.value.code)
        raise uploads.UploadError("unsupported_file", "stop")

    jobs = manager(tmp_path, normalizer=normalizer)
    jobs.create("a.mp4", io.BytesIO(b"x"))
    assert seen == ["upload_busy"]


def test_rejected_upload_leaves_nothing_behind(tmp_path):
    jobs = manager(tmp_path)
    with pytest.raises(uploads.UploadError):
        jobs.create("a.mp4", io.BytesIO(b""))
    assert list((tmp_path / "uploads").iterdir()) == []
    assert jobs.create("a.mp4", io.BytesIO(b"x"))  # not left busy


def test_load_saved_skips_broken_entries(tmp_path):
    root = tmp_path / "uploads"
    good, wrong, broken, other = ("upload-" + c * 12 for c in "abcd")
    for name, content in ((good, {"id": good, "dataset": "demo", "split": "upload"}),
                          (wrong, {"id": good, "dataset": "demo", "split": "upload"}),
                          (broken, "{"),
                          (other, {"id": other, "dataset": "team", "split": "dev"})):
        (root / name).mkdir(parents=True)
        (root / name / "entry.json").write_text(content if isinstance(content, str) else json.dumps(content))
    seen = []
    assert manager(tmp_path, register=seen.append).load_saved() == [good]
    assert [entry["id"] for entry in seen] == [good]


# ------------------------------------------------------------------ through the app, without models

def unit(seed):
    vector = np.random.default_rng(seed).normal(size=MODEL_DIMENSION).astype(np.float32)
    return vector / np.linalg.norm(vector)


class FrameModel:
    """Deterministic stand-in for SigLIP that satisfies the stored-probability check."""

    scale, bias = FITS["logit_scale"], FITS["logit_bias"]

    def __init__(self, dimension):
        self.dimension = dimension

    def _unit(self, seed):
        vector = np.random.default_rng(seed).normal(size=self.dimension).astype(np.float32)
        return vector / np.linalg.norm(vector)

    def images(self, images):
        return np.stack([self._unit(int(np.asarray(image).sum()) % 2**32) for image in images])

    def texts(self, texts):
        return np.stack([self._unit(len(text)) for text in texts])

    def direct(self, images, text):
        cosine = self.images(images).astype(np.float64) @ self.texts([text])[0].astype(np.float64)
        return expit(self.scale * cosine + self.bias)


class SpeechStub(QwenQueryEncoder):
    def __call__(self, text):
        return unit(len(text))

    def corpus(self, texts):
        return np.stack([unit(len(text)) for text in texts])


class StubEncoders:
    def __init__(self, cache):
        self.speech = SpeechStub(FITS["encoders"]["text_embed"])
        self.frame = FrameModel(FITS["frame_population_config"]["dimension"])
        self.app_vectors = cache

    def frame_query(self, text):
        return self.frame.texts([text])[0]

    def sentence_vectors(self, index, texts):
        return self.speech.corpus(texts)


class Word:
    def __init__(self, start, end, word):
        self.start, self.end, self.word = start, end, word


class Segment:
    def __init__(self, words):
        self.words, self.start, self.end = words, words[0].start, words[-1].end
        self.text = "".join(w.word for w in words)


def make_video(path, audio):
    command = ["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=320x240:rate=10:duration=6"]
    if audio:
        command += ["-f", "lavfi", "-i", "sine=frequency=440:duration=6", "-c:a", "aac", "-shortest"]
    subprocess.run(command + ["-c:v", "libx264", "-pix_fmt", "yuv420p", str(path)], check=True)
    return path.read_bytes()


def fake_modal(directory):
    """Does what the two workers do, on the files the app prepared for them."""
    request = json.loads((directory / "job.json").read_bytes())
    assert set(request) == {"video", "frame_config", "has_audio"}  # nothing else is sent
    meta = VideoMetadata.model_validate(request["video"])
    config = VisualConfig.model_validate(request["frame_config"])
    clip = directory / "clip.mp4"
    assert file_sha256(clip) == meta.sha256
    frames = decode_frames(clip, directory / "decode", meta.duration_s, config.indexing["decode"])
    stage = directory / "stage"
    stage.mkdir()
    rows, timings, details = index_frames(frames, stage, config, FrameModel(config.dimension))
    save_raw(directory / "remote" / "B2", {
        **details, "rows": rows, "vectors": np.load(stage / "frames.npy"),
        "jpegs": [(stage / row[2]).read_bytes() for row in rows], "timings_s": timings})
    if request["has_audio"]:
        words = [Word(0.5, 1.0, " The"), Word(1.0, 1.6, " kettle"), Word(1.6, 2.2, " boils."),
                 Word(3.0, 3.5, " Then"), Word(3.5, 4.0, " pour"), Word(4.0, 4.8, " water.")]
        passages, timeline = timed_passages([Segment(words[:3]), Segment(words[3:])], meta.duration_s)
        index_meta = IndexMeta(video_id=meta.video_id, synthetic=False,
                               models={"whisper": "w", "text_embed": "Qwen/Qwen3-Embedding-0.6B"},
                               revisions={"whisper": "0" * 40, "text_embed": FITS["encoders"]["text_embed"]},
                               library_versions={}, config_hash="0" * 64, created_at="2026-11-28T00:00:00+00:00")
        write_index(directory / "remote" / "B1", meta, passages,
                    np.stack([unit(i) for i in range(len(passages))]), index_meta, timeline)


@pytest.fixture
def app_with_uploads(tmp_path):
    engine = Engine(catalog={"videos": []}, fits=FITS, encoders=StubEncoders(tmp_path / "cache"))
    engine._state = "ready"
    holder = {}

    class Deferred:
        def create(self, *args):
            return holder["manager"].create(*args)

        def status(self, job_id):
            return holder["manager"].status(job_id)

    app = create_app(engine=engine, catalog={"videos": []}, frames=FrameStore([]), allow_modal=True,
                     static_dir=ROOT / "does-not-exist", uploads=Deferred())
    holder["manager"] = uploads.UploadManager(
        app.state.register_video, uploads.modal_indexer(FITS, run=fake_modal),
        root=tmp_path / "uploads", background=False)
    return ASGIClient(app), engine, holder["manager"]


def multipart(name, content):
    boundary = "demo-boundary"
    body = (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{name}"\r\n'
            "Content-Type: video/mp4\r\n\r\n").encode() + content + f"\r\n--{boundary}--\r\n".encode()
    return body, {**LOCAL, "X-Demo-Upload": "1", "Content-Type": f"multipart/form-data; boundary={boundary}"}


@pytest.mark.parametrize("audio", [True, False])
def test_uploaded_clip_becomes_searchable(app_with_uploads, tmp_path, audio):
    client, engine, jobs = app_with_uploads
    health = Health.model_validate(client.get("/api/health").json())
    assert (health.upload_mode, health.modal_upload_enabled) == ("modal", True)
    body, headers = multipart("my kitchen.mp4", make_video(tmp_path / "in.mp4", audio))
    response = client.post("/api/uploads", content=body, headers=headers)
    assert response.status == 202, response.text
    job = UploadJob.model_validate(client.get(f"/api/uploads/{response.json()['job_id']}").json())
    assert job.state == "ready", job.message
    assert job.video.title == "my kitchen" and job.video.has_speech is audio
    listed = [VideoInfo.model_validate(v) for v in client.get("/api/videos").json()]
    assert [v.id for v in listed] == [job.job_id]
    assert listed[0].speech_status == ("speech" if audio else "no_audio")
    assert client.get(listed[0].poster_url).status == 200
    assert client.get(listed[0].playback_url, headers={"Range": "bytes=0-99"}).status == 206
    found = client.post("/api/search", json={"video_id": job.job_id, "query": "What does the speaker say?"})
    assert found.status == 200, found.text
    results = SearchResponse.model_validate(found.json())
    assert results.results and all(0 <= r.start_s < r.end_s <= 6.6 for r in results.results)
    for text in (found.text, json.dumps([v.model_dump() for v in listed])):
        assert str(tmp_path) not in text and tmp_path.as_posix() not in text
    saved = json.loads((tmp_path / "uploads" / job.job_id / "entry.json").read_bytes())
    assert (saved["dataset"], saved["split"]) == ("demo", "upload")
    # A later session registers the same upload again.
    again = Engine(catalog={"videos": []}, fits=FITS, encoders=StubEncoders(tmp_path / "cache"))
    assert uploads.UploadManager(again.add_video, None, root=tmp_path / "uploads").load_saved() == [job.job_id]
    assert again.search(job.job_id, "kettle").result.results


def test_upload_request_guards(app_with_uploads):
    client, _, jobs = app_with_uploads
    body, headers = multipart("a.mp4", b"x")
    without = {k: v for k, v in headers.items() if k != "X-Demo-Upload"}
    assert client.post("/api/uploads", content=body, headers=without).status == 422
    elsewhere = client.post("/api/uploads", content=body, headers={**headers, "host": "evil.example"})
    assert elsewhere.status == 403
    assert client.post("/api/uploads", content=b"x", headers={**LOCAL, "X-Demo-Upload": "1"}).status == 422
    body, headers = multipart("ac-02-skate-paris.mp4", b"x")
    refused = client.post("/api/uploads", content=body, headers=headers)
    assert (refused.status, refused.json()["error"]["code"]) == (422, "reserved_file")
    assert client.get("/api/uploads/upload-000000000000").status == 404
    assert not jobs.root.exists()


def test_oversized_upload_is_refused_before_it_is_read(app_with_uploads, monkeypatch):
    import app.server as server

    client, _, jobs = app_with_uploads
    monkeypatch.setattr(server, "MAX_BYTES", -(1 << 20))
    body, headers = multipart("a.mp4", b"x")
    refused = client.post("/api/uploads", content=body, headers=headers)
    assert (refused.status, refused.json()["error"]["code"]) == (422, "file_too_large")


def test_disabled_upload_never_builds_a_manager(tmp_path):
    client = ASGIClient(create_app(engine=None, catalog={"videos": []}, frames=FrameStore([]),
                                   allow_modal=False, static_dir=ROOT / "does-not-exist"))
    body, headers = multipart("a.mp4", b"x")
    assert client.post("/api/uploads", content=body, headers=headers).status == 403
