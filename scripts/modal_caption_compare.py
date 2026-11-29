"""O6: caption three dev videos under five settings on a T4.

  python -B -m modal run -m scripts.modal_caption_compare::probe
  python -B -m modal run -m scripts.modal_caption_compare::full

Only the bytes of the three listed videos and the frozen caption settings are sent. No labels,
queries or transcripts. Results go to index/overnight/o6/; no sealed index is written.
"""
import json
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import modal

from scripts.caption_compare import (ARMS, CONFIG, HALVED, OUT, ROOT, VIDEOS, arm_settings, check_job,
                                     probe_duration, run_windows)
from scripts.modal_charades_captions import image, weights

app = modal.App("video-investigator-caption-compare")


@app.cls(image=image, gpu="T4", cpu=4, memory=8192, timeout=1500,
         volumes={"/weights": weights}, scaledown_window=20, max_containers=3)
class CaptionArm:
    @modal.enter()
    def initialize(self):
        self.model = None

    @modal.method()
    def run(self, video_id: str, config_data: dict, arm: str, media: bytes, probe: bool,
            halve: bool = False):
        import torch

        from scripts.charades_indexes import (caption_windows, decode_frames, generate_captions,
                                              peak_memory, read_image)
        from vi.search.visual_models import PixelCaptioner
        from vi.search.visual_provenance import VisualConfig

        config = VisualConfig.model_validate(config_data)
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "video.webm"
            source.write_bytes(media)
            from hashlib import sha256

            check_job(video_id, arm, sha256(media).hexdigest())
            started = perf_counter()
            if self.model is None:
                self.model = PixelCaptioner(config)
            load_s = perf_counter() - started
            duration = VIDEOS[video_id]["duration_s"]
            started = perf_counter()
            frames = decode_frames(source, root / "frames", duration, config.indexing["decode"])
            decode_s = perf_counter() - started
            settings = arm_settings(config.indexing, arm)
            if halve:
                settings["batch"] = 6  # the probe ran out of memory at 12 for these arms
            short = probe_duration(config.indexing)
            indices = None
            if halve:
                windows = list(caption_windows(frames, duration, settings))
                indices = run_windows(len(windows))
            head = [(t, path) for t, path in frames if t < short]
            while True:
                try:
                    generate_captions(head, short, settings, self.model)  # untimed warm-up
                    torch.cuda.reset_peak_memory_stats()
                    started = perf_counter()
                    if indices is None:
                        captions = generate_captions(head if probe else frames,
                                                     short if probe else duration, settings, self.model)
                    else:  # the same steps as generate_captions, over the chosen windows
                        captions = []
                        size = settings["batch"]
                        for i in range(0, len(indices), size):
                            subset = [windows[j] for j in indices[i:i + size]]
                            groups = [[read_image(path, settings["long_side"]) for _, path in samples]
                                      for _, _, samples in subset]
                            made = self.model.generate(groups, settings["prompt"], settings["max_new_tokens"])
                            captions += [{"start_s": start, "end_s": end,
                                          "sample_times_s": [t for t, _ in samples], "text": text,
                                          "visual_tokens": tokens, "truncated": truncated}
                                         for (start, end, samples), (text, tokens, truncated)
                                         in zip(subset, made, strict=True)]
                    generation_s = perf_counter() - started
                    break
                except torch.cuda.OutOfMemoryError:
                    if settings["batch"] <= 6:
                        raise
                    settings["batch"] = 6
                    torch.cuda.empty_cache()
            return {"video_id": video_id, "arm": arm, "probe": probe, "captions": captions,
                    "indices": indices, "batch": settings["batch"], "long_side": settings["long_side"],
                    "max_new_tokens": settings["max_new_tokens"], "prompt": settings["prompt"],
                    "generation_s": generation_s, "model_load_s": load_s, "decode_s": decode_s,
                    "peak_memory_mib": peak_memory("cuda"), "accelerator": torch.cuda.get_device_name(),
                    "precision": config.precision,
                    "versions": {key: version(key) for key in
                                 ("torch", "transformers", "torchvision", "pillow", "numpy")}}


def _media(video_id):
    from hashlib import sha256

    content = (ROOT / VIDEOS[video_id]["media"]).read_bytes()
    check_job(video_id, "A", sha256(content).hexdigest())
    return content


def _config():
    config = json.loads(CONFIG.read_bytes())
    for video in VIDEOS.values():
        sealed = json.loads((ROOT / video["sealed"] / "meta.json").read_bytes())["visual_config"]
        if sealed["indexing"] != config["indexing"] or sealed["revisions"] != config["revisions"]:
            raise ValueError("The frozen caption settings differ from a sealed index")
    return config


def _save(directory, jobs):
    directory.mkdir(parents=True, exist_ok=True)
    failures = []
    for name, job in jobs.items():
        try:
            result = job.get()
        except Exception as error:
            failures.append(name)
            print(f"{name} failed: {error}", flush=True)
            continue
        (directory / f"{name}.json").write_text(json.dumps(result), encoding="utf-8")
        truncated = sum(c["truncated"] for c in result["captions"])
        print(f"{name}: {len(result['captions'])} windows, {truncated} at cap, "
              f"{result['generation_s']:.1f} s, batch {result['batch']}", flush=True)
    if failures:
        raise SystemExit(f"Failed: {failures}")


@app.local_entrypoint()
def probe():
    video_id = "mx-08-outreach-dashboard"
    config, media = _config(), _media(video_id)
    worker = CaptionArm()
    started = perf_counter()
    jobs = {f"{video_id}-{arm}": worker.run.spawn(video_id, config, arm, media, True) for arm in ARMS}
    _save(OUT / "probe", jobs)
    print(f"probe wall {perf_counter() - started:.0f} s")


@app.local_entrypoint()
def full():
    config = _config()
    media = {video_id: _media(video_id) for video_id in VIDEOS}
    worker = CaptionArm()
    started = perf_counter()
    jobs = {f"{video_id}-{arm}": worker.run.spawn(video_id, config, arm, media[video_id], False, arm in HALVED)
            for video_id in VIDEOS for arm in ARMS
            if not (OUT / "raw" / f"{video_id}-{arm}.json").exists()}
    _save(OUT / "raw", jobs)
    print(f"full wall {perf_counter() - started:.0f} s")
