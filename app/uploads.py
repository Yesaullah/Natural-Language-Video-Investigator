"""Live upload: turn one uploaded video into a searchable demo entry.

Importing this module loads no model, no torch and no numpy. Uploading is off unless the
server is started with DEMO_ALLOW_MODAL=1 (index on Modal) or DEMO_UPLOAD_MODE=local
(index on this laptop). Each upload gets its own directory under app/uploads/; nothing is
added to app/catalog.json.
"""
from __future__ import annotations

import json
import logging
import os
import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path
from time import perf_counter
from uuid import uuid4

from scripts.demo_upload_shared import JOB_ID, MAX_CLIP_S

ROOT = Path(__file__).resolve().parent.parent
UPLOADS = ROOT / "app" / "uploads"
MODAL_DEPS = ROOT / "index" / "charades-sta-dev" / "modal-deps"
MAX_BYTES = 300 * 1024 * 1024
MODAL_TIMEOUT_S = 900
# One demuxer per accepted suffix. Forcing it stops a playlist renamed to .mp4 from making
# ffmpeg open other files or addresses.
FORMATS = {".mp4": "mov", ".m4v": "mov", ".mov": "mov", ".webm": "matroska", ".mkv": "matroska",
           ".ogv": "ogg"}
# Evaluation-only videos, matched by file name. Their content hashes are not known to the app.
RESERVED = ("ac-02-skate-paris", "ac-08-farm-drive", "mx-10-whiskers", "mx-03-desert-painter",
            "sp-04-jimmy-wales", "sp-02-pale-red-dot")
NOTE = "Uploaded on this laptop. No captions are generated, and answers have not been evaluated."
FAILED = "Indexing failed. Check the server console for details."
log = logging.getLogger("demo.uploads")


class UploadError(ValueError):
    """A problem the person uploading can be told about."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


def upload_mode(allow_modal=None, env=None):
    """"local", "modal" or "off"."""
    env = os.environ if env is None else env
    if env.get("DEMO_UPLOAD_MODE") == "local":
        return "local"
    if allow_modal is None:
        allow_modal = env.get("DEMO_ALLOW_MODAL") == "1"
    return "modal" if allow_modal else "off"


def check_name(filename):
    """Return (suffix, display title) for an acceptable file name."""
    name = re.split(r"[\\/]", filename or "")[-1]
    suffix = Path(name).suffix.lower()
    if suffix not in FORMATS:
        raise UploadError("unsupported_file", "Use an MP4, MOV, WebM, MKV or OGV video file.")
    flat = re.sub(r"[^a-z0-9]+", "-", name.lower())
    if any(reserved in flat for reserved in RESERVED):
        raise UploadError("reserved_file", "This file name is reserved for evaluation and cannot be uploaded.")
    title = " ".join(re.sub(r"[^\w .()-]", " ", Path(name).stem).split())[:60]
    return suffix, title or "Uploaded clip"


def save_stream(stream, target, limit=MAX_BYTES):
    size = 0
    with target.open("xb") as out:
        while chunk := stream.read(1 << 20):
            size += len(chunk)
            if size > limit:
                raise UploadError("file_too_large", f"The file is larger than {limit // 1024 ** 2} MB.")
            out.write(chunk)
    if not size:
        raise UploadError("unsupported_file", "The file is empty.")


def normalize(source, clip, demuxer):
    """The first two minutes as H.264/AAC, at most 1280x720. This clip is both played and indexed."""
    part = clip.with_name("clip.part.mp4")
    scale = ("scale='min(1280,iw)':'min(720,ih)':force_original_aspect_ratio=decrease:"
             "force_divisible_by=2")
    command = ["ffmpeg", "-nostdin", "-v", "error", "-y", "-protocol_whitelist", "file",
               "-f", demuxer, "-i", str(source), "-t", str(int(MAX_CLIP_S)), "-map", "0:V:0", "-map", "0:a:0?",
               "-vf", scale, "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
               "-force_key_frames", "expr:gte(t,n_forced*1)", "-c:a", "aac", "-b:a", "128k",
               "-movflags", "+faststart", "-threads", "2", str(part)]
    try:
        done = subprocess.run(command, capture_output=True, text=True, errors="replace", timeout=600)
        if done.returncode or not part.is_file():
            log.warning("ffmpeg rejected an upload: %s", done.stderr[-2000:])
            raise UploadError("unsupported_file", "This file could not be read as a video.")
        part.replace(clip)
    finally:
        part.unlink(missing_ok=True)


def stored_path(path):
    """Repository-relative where possible, as recorded in the index files."""
    path = Path(path)
    return path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else path.as_posix()


def write_silent_transcript(directory, video):
    """A transcript index for a clip without an audio stream: no passages, status no_audio."""
    from datetime import datetime, timezone
    from importlib.metadata import version

    import numpy as np

    from scripts import nmsqa_dev_comparison as nmsqa
    from vi.schema import IndexMeta
    from vi.transcript_pilot import index_audio, write_index

    passages, timeline = index_audio(Path(video.path), video.duration_s, False, None)
    meta = IndexMeta(
        video_id=video.video_id, synthetic=False,
        models={"whisper": nmsqa.WHISPER, "text_embed": nmsqa.MODEL_ID},
        revisions={"whisper": nmsqa.WHISPER_REV, "text_embed": nmsqa.QWEN_REV},
        library_versions={name: version(name) for name in ("faster-whisper", "sentence-transformers", "numpy")},
        config_hash=nmsqa.config_digest(nmsqa.indexing_config()),
        created_at=datetime.now(timezone.utc).isoformat())
    write_index(directory, video, passages, np.empty((0, nmsqa.MODEL_DIMENSION), dtype=np.float32),
                meta, timeline)


def modal_environment():
    env = dict(os.environ)
    paths = [str(ROOT), str(MODAL_DEPS)] + ([env["PYTHONPATH"]] if env.get("PYTHONPATH") else [])
    env.update(PYTHONPATH=os.pathsep.join(paths), PYTHONUTF8="1")
    return env


def run_modal(directory):
    """Run the Modal job as a child process; its output goes to <job directory>/modal.log."""
    command = [sys.executable, "-B", "-m", "modal", "run", "-m",
               "scripts.modal_demo_index::index_clip", "--job", stored_path(directory)]
    with (directory / "modal.log").open("wb") as output:
        try:
            done = subprocess.run(command, cwd=ROOT, env=modal_environment(), stdout=output,
                                  stderr=subprocess.STDOUT, timeout=MODAL_TIMEOUT_S)
        except subprocess.TimeoutExpired as error:
            raise UploadError("indexing_failed", "The Modal run took too long and was stopped.") from error
    if done.returncode:
        raise UploadError("indexing_failed", "The Modal run failed. Restart the demo with -LocalUpload "
                                             "to index on this laptop instead.")


def frame_config(fits, device):
    from vi.search.visual_provenance import VisualConfig

    return VisualConfig.model_validate({**fits["frame_population_config"], "device": device})


def modal_indexer(fits, run=run_modal):
    def index(directory, video, has_audio, report):
        from scripts.charades_indexes import build_video
        from scripts.demo_upload_shared import load_raw
        from vi.transcript_pilot import INDEX_FILES

        config = frame_config(fits, "cuda")
        (directory / "job.json").write_text(json.dumps(
            {"video": video.model_dump(), "frame_config": config.model_dump(), "has_audio": has_audio}),
            encoding="utf-8")
        report(0.2, "Indexing on Modal. Starting the workers can take a few minutes.")
        run(directory)
        report(0.75, "Checking the downloaded index")
        remote = directory / "remote"
        speech = directory / "B1"
        if has_audio:
            stage = directory / "B1.part"
            stage.mkdir()
            for name in INDEX_FILES:
                shutil.copyfile(remote / "B1" / name, stage / name)
            stage.rename(speech)
        else:
            write_silent_transcript(speech, video)
        frames = load_raw(remote / "B2")
        build_video(video, config, directory / "frames", remote=lambda *_: dict(frames))
        return {"B1": speech, "B2": config.directory(directory / "frames", video)}

    return index


def local_indexer(fits, encoders):
    """The same builders on the laptop CPU, reusing the models the server already holds."""

    def index(directory, video, has_audio, report):
        import gc

        from scripts import nmsqa_dev_comparison as nmsqa
        from scripts.charades_indexes import build_video

        speech = directory / "B1"
        if has_audio:
            report(0.2, "Transcribing on this laptop. This takes several minutes.")
            shared = encoders().speech

            class Passages:
                def encode(self, texts, **_):
                    return shared.corpus(texts)

            transcribe = nmsqa.transcriber()
            nmsqa.build_index(Path(video.path), speech, video, transcribe, Passages(),
                              nmsqa.config_digest(nmsqa.indexing_config()))
            del transcribe
            gc.collect()
        else:
            write_silent_transcript(speech, video)
        report(0.6, "Indexing frames on this laptop")
        config = frame_config(fits, "cpu")
        build_video(video, config, directory / "frames", frame_model=encoders().frame)
        return {"B1": speech, "B2": config.directory(directory / "frames", video)}

    return index


def catalog_entry(video, title, indexes):
    from vi.search.index import load_transcript_index

    transcript = load_transcript_index(indexes["B1"], video.video_id, synthetic=False)
    status = transcript.timeline.status
    return {
        "id": video.video_id, "title": title, "duration_s": video.duration_s,
        "media_path": video.path, "media_sha256": video.sha256,
        "playback_path": video.path, "playback_sha256": video.sha256,
        "has_speech": status == "speech", "has_frames": True, "has_captions": False,
        "speech_status": status,
        "indexes": {**{name: {"path": stored_path(indexes[name]), "index_video_id": video.video_id}
                       for name in ("B1", "B2")}, "B3": None},
        "note": NOTE, "example_questions": [], "dataset": video.dataset, "split": video.split,
    }


class UploadManager:
    """One upload at a time. Job states: queued, running, ready, failed."""

    def __init__(self, register, indexer, root=UPLOADS, normalizer=normalize, background=True):
        self.register = register  # makes a catalog entry searchable and visible, or raises
        self.indexer = indexer  # (directory, video, has_audio, report) -> {"B1": dir, "B2": dir}
        self.root = Path(root)
        self.normalizer = normalizer
        self.background = background
        self._jobs = {}
        self._lock = threading.Lock()

    def status(self, job_id):
        with self._lock:
            job = self._jobs.get(job_id)
            return dict(job) if job else None

    def _update(self, job_id, **values):
        with self._lock:
            self._jobs[job_id].update(values)

    def create(self, filename, stream):
        suffix, title = check_name(filename)
        job_id = f"upload-{uuid4().hex[:12]}"
        with self._lock:
            if any(job["state"] in ("queued", "running") for job in self._jobs.values()):
                raise UploadError("upload_busy", "Another upload is still being indexed.")
            self._jobs[job_id] = {"job_id": job_id, "state": "queued", "progress": 0.0,
                                  "message": "Waiting to start", "entry": None}
        directory = self.root / job_id
        try:
            directory.mkdir(parents=True)
            source = directory / f"source{suffix}"
            save_stream(stream, source)
        except BaseException:
            shutil.rmtree(directory, ignore_errors=True)
            with self._lock:
                del self._jobs[job_id]
            raise
        queued = self.status(job_id)
        if self.background:
            threading.Thread(target=self._run, args=(job_id, source, title), name=job_id,
                             daemon=True).start()
        else:
            self._run(job_id, source, title)
        return queued

    def _run(self, job_id, source, title):
        directory = source.parent
        timings = {}
        started = last = perf_counter()
        stage = "prepare"

        def report(progress, message):
            self._update(job_id, progress=progress, message=message)

        def lap(name):
            nonlocal last
            now = perf_counter()
            timings[f"{name}_s"], last = now - last, now

        try:
            from vi.schema import VideoMetadata
            from vi.transcript_pilot import file_sha256, probe_media

            self._update(job_id, state="running", progress=0.05, message="Preparing the clip")
            clip = directory / "clip.mp4"
            self.normalizer(source, clip, FORMATS[source.suffix])
            source.unlink(missing_ok=True)
            duration, has_audio = probe_media(clip)
            video = VideoMetadata(video_id=job_id, path=stored_path(clip), duration_s=duration,
                                  sha256=file_sha256(clip), dataset="demo", split="upload")
            lap("prepare")
            stage = "index"
            indexes = self.indexer(directory, video, has_audio, report)
            lap("index")
            stage = "open"
            report(0.9, "Preparing search")
            entry = catalog_entry(video, title, indexes)
            self.register(entry)
            lap("open")
            timings["total_s"] = perf_counter() - started
            (directory / "timings.json").write_text(json.dumps(timings, indent=1), encoding="utf-8")
            (directory / "entry.json").write_text(json.dumps(entry, indent=1), encoding="utf-8")
            self._update(job_id, state="ready", progress=1.0, message="Ready to search", entry=entry)
        except UploadError as error:
            source.unlink(missing_ok=True)
            self._update(job_id, state="failed", message=error.message)
        except Exception:
            log.exception("upload %s failed during %s", job_id, stage)
            source.unlink(missing_ok=True)  # e.g. an ffmpeg time-out: do not keep the original
            self._update(job_id, state="failed", message=FAILED)

    def load_saved(self):
        """Register finished uploads from earlier sessions. A broken one is skipped."""
        loaded = []
        for directory in sorted(self.root.glob("upload-*")):
            saved = directory / "entry.json"
            if not JOB_ID.fullmatch(directory.name) or not saved.is_file():
                continue
            try:
                entry = json.loads(saved.read_bytes())
                if (entry["id"], entry["dataset"], entry["split"]) != (directory.name, "demo", "upload"):
                    raise ValueError("Saved upload entry does not match its directory")
                self.register(entry)
                loaded.append(entry["id"])
            except Exception:
                log.exception("could not load the saved upload %s", directory.name)
        return loaded
