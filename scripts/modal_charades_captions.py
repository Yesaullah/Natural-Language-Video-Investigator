"""Run visual indexing on a private GPU worker with transient original media."""

import json
from importlib.metadata import version
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from time import perf_counter

import modal

app = modal.App("video-investigator-charades-dev")
weights = modal.Volume.from_name("video-investigator-visual-model-cache", create_if_missing=True)
base_image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("ffmpeg")
    .pip_install("torch==2.8.0", index_url="https://download.pytorch.org/whl/cu128")
    .pip_install("transformers==4.57.1", "torchvision==0.23.0", "numpy==2.2.6",
                 "scipy==1.15.3", "pydantic==2.11.7", "pillow==11.3.0", "sentencepiece==0.2.1")
    .env({"HF_HOME": "/weights"})
)
image = base_image.add_local_python_source("vi", "scripts")
embedding_image = base_image.pip_install("sentence-transformers==5.1.2").add_local_python_source("vi", "scripts")
public_speech_image = (
    base_image.pip_install("sentence-transformers==5.1.2", "faster-whisper==1.2.1",
                           "ctranslate2==4.6.0", "bm25s==0.3.16")
    .add_local_python_source("vi", "scripts")
)


@app.cls(image=image, gpu="T4", cpu=4, memory=8192, timeout=1200,
         volumes={"/weights": weights}, scaledown_window=40, max_containers=4)
class VisualWorker:
    @modal.enter()
    def initialize(self):
        self.model = None
        self.config = None

    @modal.method()
    def generate(self, video_data: dict, config_data: dict, team_media: bytes | None = None):
        import torch

        import numpy as np

        from scripts.charades_indexes import decode_frames, generate_captions, index_frames, peak_memory
        from scripts.charades_inputs import extract_media
        from vi.schema import VideoMetadata
        from vi.search.index import _file_hash
        from vi.search.visual_models import PixelCaptioner, SiglipEncoder
        from vi.search.visual_provenance import VisualConfig

        video = VideoMetadata.model_validate(video_data)
        config = VisualConfig.model_validate(config_data)
        dev = video.split == "dev" and video.dataset == ("team" if team_media is not None else "charades-sta")
        public_calibration = (video.dataset, video.split, config.system) == ("ytcommentqa", "cal", "B2")
        if config.device != "cuda" or not (dev or (public_calibration and team_media is not None)):
            raise ValueError("This worker accepts frozen visual dev or public frame calibration GPU jobs only")
        timings = {}
        if self.config != config:
            tick = perf_counter()
            self.model = PixelCaptioner(config) if config.system == "B3" else SiglipEncoder(config)
            self.config = config
            timings["worker_model_load"] = perf_counter() - tick
            weights.commit()
        torch.cuda.reset_peak_memory_stats()
        with TemporaryDirectory() as working:
            root = Path(working)
            tick = perf_counter()
            if team_media is not None:
                source = root / Path(video.path).name
                source.write_bytes(team_media)
            else:
                extract_media(root, [video.video_id], None)
                source = root / "media" / f"{video.video_id}.mp4"
            if _file_hash(source) != video.sha256:
                raise ValueError("Worker source does not match the frozen media.")
            timings["worker_source"] = perf_counter() - tick
            tick = perf_counter()
            frames = decode_frames(source, root / "frames", video.duration_s, config.indexing["decode"])
            timings["decode"] = perf_counter() - tick
            if config.system == "B3":
                tick = perf_counter()
                result = {"captions": generate_captions(frames, video.duration_s, config.indexing, self.model)}
                timings["caption_generation"] = perf_counter() - tick
            else:
                stage = root / "index"
                stage.mkdir()
                rows, elapsed, details = index_frames(frames, stage, config, self.model)
                timings.update(elapsed)
                result = {**details, "rows": rows,
                          "vectors": np.load(stage / "frames.npy", allow_pickle=False),
                          "jpegs": [(stage / row[2]).read_bytes() for row in rows]}
        return {**result, "timings_s": timings, "peak_memory_mib": peak_memory("cuda"),
            "accelerator": torch.cuda.get_device_name(), "precision": config.precision,
            "ffmpeg": subprocess.check_output(["ffmpeg", "-version"], text=True).splitlines()[0],
            "versions": {key: version(key) for key in ("torch", "transformers", "torchvision", "pillow", "numpy")},
        }


@app.cls(image=public_speech_image, cpu=4, memory=10240, timeout=1800,
         volumes={"/weights": weights}, scaledown_window=120, max_containers=3)
class PublicCalibrationSpeech:
    @modal.enter()
    def initialize(self):
        import torch
        from huggingface_hub import snapshot_download
        from scripts import nmsqa_dev_comparison as nmsqa
        from scripts.team_final_dev import SpeechEncoder

        torch.set_num_threads(4)
        snapshot_download(nmsqa.WHISPER, revision=nmsqa.WHISPER_REV)
        snapshot_download(nmsqa.MODEL_ID, revision=nmsqa.QWEN_REV)
        weights.commit()
        self.transcribe = nmsqa.transcriber()
        self.embedder = SpeechEncoder(nmsqa.QWEN_REV).load()

    @modal.method()
    def build(self, video_data, media):
        from scripts import nmsqa_dev_comparison as nmsqa
        from vi.schema import VideoMetadata
        from vi.transcript_pilot import INDEX_FILES, file_sha256, probe_media

        video = VideoMetadata.model_validate(video_data)
        if (video.dataset, video.split) != ("ytcommentqa", "cal"):
            raise ValueError("This speech worker accepts public calibration media only")
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / Path(video.path).name
            source.write_bytes(media)
            if file_sha256(source) != video.sha256 or probe_media(source) != (video.duration_s, True):
                raise ValueError("Public speech media hash or clock mismatch")
            index = root / "transcript"
            nmsqa.build_index(source, index, video, self.transcribe, self.embedder,
                              nmsqa.config_digest(nmsqa.indexing_config()))
            return {name: (index / name).read_bytes() for name in INDEX_FILES}


@app.local_entrypoint()
def public_calibration():
    from scripts import team_final_dev as release, team_final_inputs as inputs
    from scripts.charades_indexes import build_video
    from scripts.team_public_calibration import ANNOTATIONS_SHA, media_inputs, reviewed_labels
    from vi.transcript_pilot import INDEX_FILES, file_sha256

    out = Path("index/public-calibration/ytcommentqa")
    source = out / "dataset.json"
    release.require(file_sha256(source) == ANNOTATIONS_SHA, "Public annotation provenance changed")
    labels = reviewed_labels(out / "verified-review.csv", inputs.read(source))
    videos, audio = media_inputs(labels, out)
    reserved = inputs.read(out / "reserved-inventory.json")
    release.require(reserved["verified_by"] and not (videos.keys() & set(reserved["video_ids"]))
                    and not ({video.sha256 for video in videos.values()} & set(reserved["media_sha256"])),
                    "Public calibration reservation changed")
    config = inputs.B2_CONFIG.model_copy(update={"device": "cuda"})
    frames, speech = VisualWorker(), PublicCalibrationSpeech()
    frame_jobs, speech_jobs = {}, {}
    transcript_root = out / "transcripts"
    transcript_root.mkdir(exist_ok=True)
    for vid, video in videos.items():
        parent = out / "indexes" / vid
        transcript = transcript_root / vid
        if not (inputs.B2_CONFIG.directory(parent, video).exists() or config.directory(parent, video).exists()):
            frame_jobs[vid] = frames.generate.spawn(video.model_dump(), config.model_dump(),
                                                    Path(video.path).read_bytes())
        if not transcript.exists() and audio[vid]:
            speech_jobs[vid] = speech.build.spawn(video.model_dump(), Path(video.path).read_bytes())
    failures = []
    for vid, job in frame_jobs.items():
        try:
            build_video(videos[vid], config, out / "indexes" / vid,
                        remote=lambda *_: job.get(), allow_reserved=True)
        except Exception as error:
            failures.append(vid)
            print(f"{vid} frame indexing failed: {error}", flush=True)
    for vid, job in speech_jobs.items():
        try:
            result = job.get()
            release.require(set(result) == set(INDEX_FILES), "Remote transcript files differ")
            with TemporaryDirectory(dir=transcript_root) as temporary:
                stage = Path(temporary) / "transcript"
                stage.mkdir()
                for name, payload in result.items():
                    (stage / name).write_bytes(payload)
                inputs.artifact(vid, videos[vid], "B1", stage, allow_reserved=True)
                stage.rename(transcript_root / vid)
            print(f"Published B1 {vid}", flush=True)
        except Exception as error:
            failures.append(vid)
            print(f"{vid} speech indexing failed: {error}", flush=True)
    release.require(not failures, f"Public indexing failures: {failures}")


@app.function(image=image, cpu=4, memory=8192, timeout=600, volumes={"/weights": weights})
def encode_frame_queries(config_data: dict, texts: list[str]):
    from vi.search.visual_models import query_vectors
    from vi.search.visual_provenance import VisualConfig

    config = VisualConfig.model_validate(config_data)
    vectors, encoder, model, seconds = query_vectors(config, texts)
    return {
        "vectors": [vectors[text].tolist() for text in texts], "encoder": encoder, "encode_seconds": seconds,
        "logit_scale": model.scale, "logit_bias": model.bias,
    }


@app.function(image=embedding_image, cpu=4, memory=8192, timeout=1200, volumes={"/weights": weights})
def encode_captions(config_data: dict, texts: list[str], query: bool = False):
    from scripts.charades_indexes import peak_memory
    from vi.search.visual_models import CaptionEncoder, query_vectors
    from vi.search.visual_provenance import VisualConfig

    config = VisualConfig.model_validate(config_data)
    if config.system != "B3" or config.indexing["embedding_device"] != "cpu":
        raise ValueError("Expected the pinned B3 CPU text encoder")
    if query:
        vectors, encoder, _, seconds = query_vectors(config, texts)
        weights.commit()
        return {"vectors": [vectors[t].tolist() for t in texts], "encoder": encoder, "encode_seconds": seconds}
    start = perf_counter()
    encoder = CaptionEncoder(config)
    load = perf_counter() - start
    weights.commit()
    start = perf_counter()
    vectors = encoder.corpus(texts)
    return {"vectors": vectors, "model_load_s": load, "encoding_s": perf_counter() - start,
            "peak_memory_mib": peak_memory("cpu"),
            "versions": {key: version(key) for key in ("torch", "transformers", "sentence-transformers")}}


@app.local_entrypoint()
def team(origami_only: bool = False, workers: int = 3):
    from types import SimpleNamespace

    from scripts.charades_indexes import build_indexes
    from scripts.team_dev_visual import IDS, ROOT, selection, verify
    from vi.schema import VideoMetadata
    from vi.search.visual_provenance import VisualConfig

    frozen = selection()
    configs = {system: VisualConfig.model_validate_json(Path(info["path"]).read_bytes())
               for system, info in frozen["configs"].items()}
    ids = IDS[:1] if origami_only else IDS
    if not 1 <= workers <= 3:
        raise ValueError("Use one to three team workers")

    def embed(captions):
        return encode_captions.remote(configs["B3"].model_dump(), captions)

    groups = [ids[:1]] if origami_only else [ids[:1], ids[1:]]
    for group in groups:
        videos = [VideoMetadata.model_validate(frozen["videos"][vid]["video"]) for vid in group]
        for system, config in configs.items():
            pending = [video for video in videos if not config.directory(ROOT / "indexes" / video.video_id, video).exists()]
            for offset in range(0, len(pending) or 1, workers):
                batch = pending[offset:offset + workers]
                calls = {
                    video.video_id: VisualWorker().generate.spawn(
                        video.model_dump(), config.model_dump(), Path(video.path).read_bytes(),
                    )
                    for video in batch
                }
                # Reopen already-published indexes once, and publish the batch in input order.
                to_reopen = [video for video in videos if video not in pending] if offset == 0 else []
                build_indexes(ROOT, configs, (system,), to_reopen + batch,
                              remote=lambda video, _: calls[video["video_id"]].get(),
                              caption_embedder=SimpleNamespace(corpus=embed))
        report = verify(frozen, group)
        if report["verified"] != report["expected"]:
            raise ValueError("Team index group did not pass validation")
        print(f"Verified {report['verified']}/{report['expected']} indexes", flush=True)


@app.local_entrypoint()
def team_query_cache(probe_only: bool = False):
    from scripts.team_dev_visual import ROOT, SNAPSHOT, SNAPSHOT_AUDIT, checked_snapshot, selection
    from vi.eval.run_eval import _write_report
    from vi.eval.visual_eval import read_query_vectors
    from vi.search.index import _file_hash
    from vi.search.visual_models import PROBE_TEXT, query_cache_identity
    from vi.search.visual_provenance import VisualConfig

    frozen = selection()
    if probe_only:
        texts = [PROBE_TEXT]
        directory = ROOT / "parity-probe-vectors"
    else:
        from hashlib import sha256

        audit = json.loads(SNAPSHOT_AUDIT.read_bytes())
        data = SNAPSHOT.read_bytes()
        if (sha256(data).hexdigest() != audit["snapshot_sha256"]
                or _file_hash(ROOT / "selection.json") != audit["selection_sha256"]):
            raise ValueError("Frozen query snapshot or engineering selection SHA-256 changed")
        _, labels = checked_snapshot(data, frozen)
        texts = sorted({label.query for label in labels})
        directory = ROOT / "query-vectors"
    for system in ("B2", "B3"):
        config = VisualConfig.model_validate_json(Path(frozen["configs"][system]["path"]).read_bytes())
        identity, name = query_cache_identity(config, texts)
        path = directory / f"{name}.json"
        if not path.exists():
            report = (encode_frame_queries.remote(config.model_dump(), texts) if system == "B2"
                      else encode_captions.remote(config.model_dump(), texts, query=True))
            _write_report(path, {"population": identity, **report})
        read_query_vectors(config, texts, directory)
        print(f"Verified {len(texts)} {system} query vectors")


@app.local_entrypoint()
def main(smoke: bool = False, small_caption: bool = False, system: str = "B3", workers: int = 3,
         batch: int = 8, compact: bool = False, stride: float = 1.5, queries: bool = False,
         long_side: int = 448):
    from scripts.charades_indexes import default_configs, run
    from scripts.charades_inputs import ROOT
    from vi.eval.run_eval import _write_report
    from vi.eval.validate_labels import load_labels_from_jsonl
    from vi.schema import VideoMetadata
    from vi.search.visual_models import query_cache_identity
    from vi.search.visual_provenance import VisualConfig

    configs = default_configs("cuda", small_caption, frame_device="cuda")
    config = configs[system]
    if workers not in range(1, 5):
        raise ValueError("Use between one and four workers")
    settings = {**config.indexing, "batch": batch}
    if system == "B3":
        settings.update(stride_s=stride, long_side=long_side)
        if compact:
            settings.update(long_side=336, frames_per_window=4)
    config = VisualConfig.model_validate({**config.model_dump(), "indexing": settings})
    configs[system] = config
    _write_report(ROOT / ("config-" + config.config_hash[:16] + ".json"), config.model_dump())
    if queries:
        if system != "B2":
            raise ValueError("Only B2 uses the separate worker query vector cache")
        membership = json.loads((ROOT / "smoke-members.json").read_bytes())
        labels = load_labels_from_jsonl(ROOT / "queries_dev.jsonl")
        texts = sorted({label.query for label in labels if not smoke or label.video_id in membership["video_ids"]})
        identity, name = query_cache_identity(config, texts)
        path = ROOT / "query-vectors" / f"{name}.json"
        if not path.exists():
            report = encode_frame_queries.remote(config.model_dump(), texts)
            _write_report(path, {"population": identity, **report})
        print(f"Pinned SigLIP query vectors: {path}")
        return
    remote = VisualWorker().generate
    if smoke or workers == 1:
        run(ROOT, configs, [system], smoke, remote=remote.remote)
        return
    frozen = json.loads((ROOT / "inputs.json").read_bytes())
    videos = [VideoMetadata.model_validate(value) for _, value in sorted(frozen["videos"].items())]
    pending = iter(video for video in videos if not config.directory(ROOT / "indexes" / video.video_id, video).exists())
    calls = {}

    def submit_next():
        video = next(pending, None)
        if video is not None:
            calls[video.video_id] = remote.spawn(video.model_dump(), config.model_dump())

    def fetch(video_data, _):
        video_id = video_data["video_id"]
        result = calls.pop(video_id).get()
        submit_next()
        return result

    for _ in range(workers):
        submit_next()
    run(ROOT, configs, [system], smoke, remote=fetch)
