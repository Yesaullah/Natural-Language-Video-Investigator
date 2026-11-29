"""Index one uploaded demo clip on Modal: speech on a CPU worker, frames on a T4.

Started by app/uploads.py, which prepares <job directory>/job.json and clip.mp4:
  python -B -m modal run -m scripts.modal_demo_index::index_clip --job app/uploads/<job id>

Only the normalized clip bytes, its technical metadata and the frame index settings go to
Modal. No labels, queries, transcripts or file names chosen by the user are sent. The worker
results are written to <job directory>/remote/; the app builds the local indexes from them.
"""
import json
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import modal

from scripts.demo_upload_shared import check_job, save_raw
from scripts.modal_charades_captions import image, public_speech_image, weights

app = modal.App("video-investigator-demo-index")


def write_clip(root, video, media):
    from vi.search.index import _file_hash  # the frame image has no transcript search packages

    source = root / "clip.mp4"
    source.write_bytes(media)
    if _file_hash(source) != video.sha256:
        raise ValueError("Worker clip does not match its recorded hash")
    return source


@app.cls(image=public_speech_image, cpu=4, memory=10240, timeout=600,
         volumes={"/weights": weights}, scaledown_window=40, max_containers=1)
class UploadSpeech:
    """The pinned B1 builder (Whisper turbo int8 and Qwen on CPU), as used for the dev indexes."""

    @modal.method()
    def build(self, video_data: dict, media: bytes):
        from huggingface_hub import snapshot_download

        from scripts import nmsqa_dev_comparison as nmsqa
        from scripts.team_final_dev import SpeechEncoder
        from vi.schema import VideoMetadata
        from vi.transcript_pilot import INDEX_FILES, probe_media

        video = VideoMetadata.model_validate(video_data)
        check_job(video)
        started = perf_counter()
        snapshot_download(nmsqa.WHISPER, revision=nmsqa.WHISPER_REV)
        snapshot_download(nmsqa.MODEL_ID, revision=nmsqa.QWEN_REV)
        weights.commit()
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = write_clip(root, video, media)
            if not probe_media(source)[1]:
                raise ValueError("The speech worker needs an audio stream")
            transcribe, embedder = nmsqa.transcriber(), SpeechEncoder(nmsqa.QWEN_REV).load()
            loaded = perf_counter()
            index = root / "transcript"
            nmsqa.build_index(source, index, video, transcribe, embedder,
                              nmsqa.config_digest(nmsqa.indexing_config()))
            return {"files": {name: (index / name).read_bytes() for name in INDEX_FILES},
                    "timings_s": {"model_load": loaded - started, "index": perf_counter() - loaded}}


@app.cls(image=image, gpu="T4", cpu=4, memory=8192, timeout=600,
         volumes={"/weights": weights}, scaledown_window=40, max_containers=1)
class UploadFrames:
    @modal.method()
    def build(self, video_data: dict, config_data: dict, media: bytes):
        import numpy as np
        import torch

        from scripts.charades_indexes import decode_frames, index_frames, peak_memory
        from vi.schema import VideoMetadata
        from vi.search.visual_models import SiglipEncoder
        from vi.search.visual_provenance import VisualConfig

        video = VideoMetadata.model_validate(video_data)
        config = VisualConfig.model_validate(config_data)
        check_job(video, config)
        timings = {}
        started = perf_counter()
        model = SiglipEncoder(config)
        timings["worker_model_load"] = perf_counter() - started
        weights.commit()
        torch.cuda.reset_peak_memory_stats()
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = write_clip(root, video, media)
            started = perf_counter()
            frames = decode_frames(source, root / "frames", video.duration_s, config.indexing["decode"])
            timings["decode"] = perf_counter() - started
            stage = root / "index"
            stage.mkdir()
            rows, elapsed, details = index_frames(frames, stage, config, model)
            timings.update(elapsed)
            return {**details, "rows": rows,
                    "vectors": np.load(stage / "frames.npy", allow_pickle=False),
                    "jpegs": [(stage / row[2]).read_bytes() for row in rows],
                    "timings_s": timings, "peak_memory_mib": peak_memory("cuda"),
                    "accelerator": torch.cuda.get_device_name(), "precision": config.precision,
                    "versions": {key: version(key) for key in
                                 ("torch", "transformers", "torchvision", "pillow", "numpy")}}


@app.local_entrypoint()
def index_clip(job: str):
    from vi.schema import VideoMetadata
    from vi.search.visual_provenance import VisualConfig

    directory = Path(job)
    request = json.loads((directory / "job.json").read_bytes())
    video = VideoMetadata.model_validate(request["video"])
    config = VisualConfig.model_validate(request["frame_config"])
    check_job(video, config)
    media = (directory / "clip.mp4").read_bytes()
    remote = directory / "remote"
    remote.mkdir(exist_ok=True)
    timings = {}
    started = perf_counter()
    frames = UploadFrames().build.spawn(video.model_dump(), config.model_dump(), media)
    speech = UploadSpeech().build.spawn(video.model_dump(), media) if request["has_audio"] else None
    save_raw(remote / "B2", frames.get())
    timings["frames_wall_s"] = perf_counter() - started
    if speech is not None:
        result = speech.get()
        (remote / "B1").mkdir(exist_ok=True)
        for name, content in result["files"].items():
            (remote / "B1" / name).write_bytes(content)
        timings["speech_wall_s"] = perf_counter() - started
        timings["speech_worker_s"] = result["timings_s"]
    (remote / "timings.json").write_text(json.dumps(timings, indent=1), encoding="utf-8")
    print(f"Indexed {video.video_id}: {json.dumps(timings)}", flush=True)
