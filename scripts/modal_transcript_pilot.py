"""Index one uploaded video with Whisper and Qwen on a Modal worker."""

from datetime import datetime, timezone
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import re
from tempfile import NamedTemporaryFile, TemporaryDirectory
from time import perf_counter
from zipfile import ZIP_DEFLATED, ZipFile

import modal

WHISPER_MODEL = "dropbox-dash/faster-whisper-large-v3-turbo"
WHISPER_REVISION = "0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf"
QWEN_REVISION = "97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3"
TRANSCRIPTION = {"language": "en", "batch_size": 8, "word_timestamps": True}
MOUNT = Path("/project-data")

app = modal.App("video-investigator-b1-pilot")
volume = modal.Volume.from_name("video-investigator")
image = (
    modal.Image.from_registry("nvidia/cuda:12.3.2-cudnn9-runtime-ubuntu22.04", add_python="3.12")
    .apt_install("ffmpeg")
    .pip_install("torch==2.8.0", index_url="https://download.pytorch.org/whl/cpu")
    .pip_install(
        "faster-whisper==1.2.1", "ctranslate2==4.6.0",
        "sentence-transformers==5.1.2", "transformers==4.57.1",
        "numpy>=1.26", "scipy>=1.12", "pydantic>=2.7", "bm25s==0.3.16",
    )
    .add_local_python_source("vi")
)


def validate_run_id(run_id: str) -> None:
    if not re.fullmatch(r"[0-9a-f]{32}", run_id):
        raise ValueError("Expected a 32-character lowercase hexadecimal run ID")


def transcribe(audio):
    from faster_whisper import BatchedInferencePipeline, WhisperModel
    from huggingface_hub import snapshot_download

    model_path = snapshot_download(WHISPER_MODEL, revision=WHISPER_REVISION)
    model = WhisperModel(model_path, device="cuda", compute_type="float16")
    pipeline = BatchedInferencePipeline(model)
    segments, _ = pipeline.transcribe(audio, **TRANSCRIPTION)
    return segments


@app.function(image=image, gpu="L4", cpu=4, memory=8192, volumes={str(MOUNT): volume}, timeout=1200)
def index_video(run_id: str) -> dict:
    import numpy as np

    from vi.schema import IndexMeta, VideoMetadata
    from vi.search.index import MODEL_DIMENSION, MODEL_ID
    from vi.transcript_pilot import INDEX_FILES, TIMED_PASSAGE_POLICY, VIDEO_ID, file_sha256, index_audio, probe_media, write_index

    validate_run_id(run_id)
    run_dir = MOUNT / "pilot" / run_id
    source = run_dir / "input.webm"
    archive = run_dir / "index.zip"
    if not source.is_file():
        raise FileNotFoundError(f"Upload /pilot/{run_id}/input.webm before running indexing")
    if archive.exists():
        raise FileExistsError(f"Pilot /pilot/{run_id}/index.zip already exists. Use a new run ID.")

    duration, has_audio = probe_media(source)
    video = VideoMetadata(
        video_id=VIDEO_ID, path=source.name, duration_s=duration,
        sha256=file_sha256(source), dataset="pilot", split="pilot",
    )
    print(f"Transcribing {video.duration_s:.2f} seconds with Whisper turbo on the L4", flush=True)
    started = perf_counter()
    passages, timeline = index_audio(source, duration, has_audio, transcribe)
    transcribe_s = perf_counter() - started

    print(f"Embedding {len(passages)} transcript passages with Qwen on the worker CPU", flush=True)
    started = perf_counter()
    if passages:
        from sentence_transformers import SentenceTransformer

        embedder = SentenceTransformer(
            MODEL_ID, revision=QWEN_REVISION, truncate_dim=MODEL_DIMENSION, device="cpu",
            model_kwargs={"dtype": "float32"},
        )
        embedder.default_prompt_name = None
        embeddings = embedder.encode(
            [passage.text for passage in passages], normalize_embeddings=True, convert_to_numpy=True,
        )
    else:
        embeddings = np.empty((0, MODEL_DIMENSION), dtype=np.float32)
    embed_s = perf_counter() - started

    packages = ("faster-whisper", "ctranslate2", "sentence-transformers", "transformers", "torch", "numpy")
    config = {
        "transcription": {
            **TRANSCRIPTION, "device": "cuda", "compute_type": "float16",
            "audio_decode": "ffmpeg_playback_clock_aresample_16khz_v1",
            "model": WHISPER_MODEL, "revision": WHISPER_REVISION,
            "unaligned_word_policy": "retain_within_timed_block",
        },
        "passage_policy": TIMED_PASSAGE_POLICY.model_dump(mode="json"),
        "embedding": {"dimension": MODEL_DIMENSION, "device": "cpu", "normalized": True},
    }
    meta = IndexMeta(
        video_id=VIDEO_ID, synthetic=False,
        models={"whisper": WHISPER_MODEL, "text_embed": MODEL_ID},
        revisions={"whisper": WHISPER_REVISION, "text_embed": QWEN_REVISION},
        library_versions={package: version(package) for package in packages},
        config_hash=hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest(),
        timings_s={"transcribe_and_load": transcribe_s, "embed_and_load": embed_s},
        created_at=datetime.now(timezone.utc).isoformat(),
    )

    with TemporaryDirectory() as staging:
        index_dir = Path(staging) / "index"
        write_index(index_dir, video, passages, embeddings, meta, timeline)
        with NamedTemporaryFile(dir=run_dir, prefix=".index-", suffix=".tmp", delete=False) as staged:
            temporary_archive = Path(staged.name)
        try:
            with ZipFile(temporary_archive, mode="w", compression=ZIP_DEFLATED) as bundle:
                for name in INDEX_FILES:
                    bundle.write(index_dir / name, arcname=name)
            temporary_archive.replace(archive)
        finally:
            temporary_archive.unlink(missing_ok=True)
    volume.commit()
    return {
        "archive": f"/pilot/{run_id}/index.zip",
        "duration_s": video.duration_s,
        "passages": len(passages),
        "transcript_status": timeline.status,
        "word_count": len(timeline.words),
        "input_sha256": video.sha256,
        "qwen_revision": QWEN_REVISION,
    }


@app.local_entrypoint()
def main(run_id: str) -> None:
    validate_run_id(run_id)
    print(json.dumps(index_video.remote(run_id), indent=2))
