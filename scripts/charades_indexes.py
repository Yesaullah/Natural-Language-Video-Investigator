"""Build or resume Charades dev visual indexes using only pinned media and settings."""

import argparse
from contextlib import closing
from datetime import datetime, timezone
from importlib.metadata import version
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
from tempfile import TemporaryDirectory
from time import perf_counter

import numpy as np
from PIL import Image
from scipy.special import expit

from scripts.charades_inputs import ROOT
from vi.eval.run_eval import _write_report
from vi.schema import IndexMeta, VideoMetadata
from vi.search.caption_index import load_caption_index
from vi.search.dense import cosine_scores
from vi.search.frame_index import load_frame_index
from vi.search.index import _file_hash
from vi.search.visual_models import CAPTION_PROMPT, PROBE_TEXT, CaptionEncoder, PixelCaptioner, SiglipEncoder
from vi.search.visual_provenance import VisualConfig

LOADERS = {"B2": load_frame_index, "B3": load_caption_index}


def default_configs(caption_device="cuda", small_caption=False, frame_device="cpu"):
    caption_model = "Qwen/Qwen3-VL-2B-Instruct" if small_caption else "Qwen/Qwen3-VL-4B-Instruct"
    caption_rev = ("89644892e4d85e24eaac8bacfd4f463576704203" if small_caption
                   else "ebb281ec70b05090aa6165b016eac8ec08e71b17")
    decode = {"sampler": "first_decoded_frame_per_half_second_bin", "jpeg_qscale": 2, "version": 1}
    return {
        "B2": VisualConfig(system="B2", models={"siglip": "google/siglip2-so400m-patch16-384"},
                           revisions={"siglip": "dd658faac399427308559e2c3ac1e99cbe43845d"},
                           dimension=1152, device=frame_device, precision="float32",
                           indexing={"decode": decode, "frame_step_s": 1, "batch": 8,
                                     "text_lowercase": True, "text_tokens": 64, "query_device": "cpu"}),
        "B3": VisualConfig(system="B3", models={"caption": caption_model, "text_embed": "Qwen/Qwen3-Embedding-0.6B"},
                           revisions={"caption": caption_rev, "text_embed": "97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3"},
                           dimension=1024, device=caption_device,
                           precision="float32" if caption_device == "cpu" else "float16",
                           indexing={"decode": decode, "window_s": 3, "stride_s": 1.5, "long_side": 448,
                                     "prompt": CAPTION_PROMPT, "max_new_tokens": 48, "batch": 8,
                                     "tail": "at most one clipped window; use only available frames",
                                     "do_sample": False, "embedding_device": "cpu", "embedding_precision": "float32"}),
    }


def _sample_command(media, decode):
    if (decode["sampler"], decode["version"]) != ("first_decoded_frame_per_half_second_bin", 1):
        raise ValueError("Unsupported visual decoding policy")
    return [
        "ffmpeg", "-hide_banner", "-nostats", "-xerror", "-threads", "2", "-i", str(media),
        "-map", "0:v:0", "-an", "-vf",
        "select='isnan(prev_selected_t)+gte(floor(t*2),floor(prev_selected_t*2)+1)',showinfo",
        "-fps_mode", "passthrough",
    ]


def _sample_times(media, decode, output):
    completed = subprocess.run([*_sample_command(media, decode), *output], capture_output=True,
                               text=True, encoding="utf-8", errors="replace", check=True)
    return [float(s) for s in re.findall(r"\bn:\s*\d+\s+pts:\s*-?\d+\s+pts_time:([\d.e+\-]+)",
                                         completed.stderr)]


def decode_frame_times(media, duration, decode):
    """Verify source sample timestamps without writing or exposing decoded pixels."""
    timestamps = _sample_times(media, decode, ["-f", "null", "-"])
    if not timestamps or timestamps != sorted(set(timestamps)):
        raise ValueError(f"Invalid decoded timestamps for {media}")
    return [t for t in timestamps if 0 <= t < duration]


def decode_frames(media, output, duration, decode):
    output.mkdir()
    timestamps = _sample_times(media, decode, ["-q:v", str(decode["jpeg_qscale"]), str(output / "%05d.jpg")])
    images = sorted(output.glob("*.jpg"))
    if len(timestamps) != len(images) or not images or timestamps != sorted(set(timestamps)):
        raise ValueError(f"Frame timestamps and JPEG rows disagree for {media}")
    return [(t, path) for t, path in zip(timestamps, images, strict=True) if 0 <= t < duration]


def read_image(path, long_side=None):
    with Image.open(path) as image:
        image = image.convert("RGB")
    if long_side is not None:
        image.thumbnail((long_side, long_side), Image.Resampling.LANCZOS)
    return image


def caption_windows(frames, duration, settings):
    stride = settings["stride_s"]
    length = settings["window_s"]
    limit = settings.get("frames_per_window", 6)
    if not 0 < stride <= length or not 1 <= limit <= 6:
        raise ValueError("Caption settings require positive overlapping or adjacent windows and 1–6 frames")
    index = 0
    while True:
        start = index * stride
        end = min(duration, start + length)
        if start >= end:
            break
        selected = [(t, path) for t, path in frames if start <= t < end]
        if not selected:
            raise ValueError(f"No decoded frames in caption interval [{start}, {end})")
        if len(selected) > limit:
            indices = np.linspace(0, len(selected) - 1, limit, dtype=int)
            selected = [selected[i] for i in indices]
        yield start, end, selected
        if end == duration:
            break
        index += 1


def peak_memory(device):
    import torch

    result = {}
    if device == "cuda":
        result["cuda_peak_allocated"] = torch.cuda.max_memory_allocated() / 2**20
        result["cuda_peak_reserved"] = torch.cuda.max_memory_reserved() / 2**20
    try:
        import resource

        result["process_peak_rss"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    except ImportError:
        import ctypes
        from ctypes import wintypes

        class Memory(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("page_faults", wintypes.DWORD),
                        ("peak_working_set", ctypes.c_size_t), ("working_set", ctypes.c_size_t),
                        ("pool", ctypes.c_size_t * 4), ("pagefile", ctypes.c_size_t),
                        ("peak_pagefile", ctypes.c_size_t)]

        counters = Memory(ctypes.sizeof(Memory))
        kernel = ctypes.windll.kernel32
        kernel.GetCurrentProcess.restype = wintypes.HANDLE
        get_memory = ctypes.windll.psapi.GetProcessMemoryInfo
        get_memory.argtypes = [wintypes.HANDLE, ctypes.POINTER(Memory), wintypes.DWORD]
        if get_memory(kernel.GetCurrentProcess(), ctypes.byref(counters), counters.cb):
            result["process_peak_working_set"] = counters.peak_working_set / 2**20
    return result


def index_frames(frames, stage, config, model):
    seen = set()
    selected = []
    for t, path in frames:
        second = int(t // config.indexing["frame_step_s"])
        if second not in seen:
            seen.add(second)
            selected.append((t, path))
    evidence = stage / "frames"
    evidence.mkdir()
    rows = []
    for i, (t, path) in enumerate(selected):
        name = f"frames/{i:05d}.jpg"
        shutil.copyfile(path, stage / name)
        rows.append((i, t, name))
    tick = perf_counter()
    batch = config.indexing["batch"]
    matrix = np.concatenate([model.images([read_image(stage / row[2]) for row in rows[i:i + batch]])
                             for i in range(0, len(rows), batch)])
    embed_s = perf_counter() - tick
    np.save(stage / "frames.npy", matrix, allow_pickle=False)
    tick = perf_counter()
    probe = rows[:min(4, len(rows))]
    direct = model.direct([read_image(stage / row[2]) for row in probe], PROBE_TEXT)
    stored = np.load(stage / "frames.npy", allow_pickle=False)[:len(probe)].astype(np.float64)
    stored /= np.linalg.norm(stored, axis=1, keepdims=True)
    reconstructed = expit(model.scale * cosine_scores(stored, model.texts([PROBE_TEXT])[0]) + model.bias)
    tolerance = 2e-5 if config.precision == "float32" else 0.03
    error = float(np.max(np.abs(direct - reconstructed)))
    if error > tolerance:
        raise ValueError(f"Stored SigLIP probability differs from forward by {error}, tolerance {tolerance}")
    return rows, {"image_embedding": embed_s, "direct_parity": perf_counter() - tick}, {
        "logit_scale": model.scale, "logit_bias": model.bias, "parity": {
            "prompt": PROBE_TEXT, "frame_times_s": [row[1] for row in probe], "direct": direct.tolist(),
            "reconstructed": reconstructed.tolist(), "max_abs_error": error, "tolerance": tolerance,
        },
    }


def generate_captions(frames, duration, settings, model):
    windows = list(caption_windows(frames, duration, settings))
    captions = []
    batch = settings["batch"]
    for i in range(0, len(windows), batch):
        subset = windows[i:i + batch]
        groups = [[read_image(path, settings["long_side"]) for _, path in samples]
                  for _, _, samples in subset]
        generated = model.generate(groups, settings["prompt"], settings["max_new_tokens"])
        for (start, end, samples), (text, tokens, truncated) in zip(subset, generated, strict=True):
            if not text:
                raise ValueError(f"Empty pixel caption for [{start}, {end})")
            captions.append({"start_s": start, "end_s": end, "sample_times_s": [t for t, _ in samples],
                             "text": text, "visual_tokens": tokens, "truncated": truncated, "repeated_frames": 0})
    return captions


def sqlite_write(stage, video, system, rows):
    with closing(sqlite3.connect(stage / "index.sqlite")) as conn, conn:
        conn.execute("CREATE TABLE video (video_id TEXT PRIMARY KEY, path TEXT, duration_s REAL, "
                     "sha256 TEXT, dataset TEXT, split TEXT)")
        conn.execute("INSERT INTO video VALUES (?, ?, ?, ?, ?, ?)", tuple(video.model_dump().values()))
        if system == "B2":
            conn.execute("CREATE TABLE frames (frame_id INTEGER PRIMARY KEY, t_s REAL, jpg_path TEXT)")
            conn.executemany("INSERT INTO frames VALUES (?, ?, ?)", rows)
        else:
            conn.execute("CREATE TABLE caption_units (unit_id INTEGER PRIMARY KEY, start_s REAL, end_s REAL, text TEXT)")
            conn.executemany("INSERT INTO caption_units VALUES (?, ?, ?, ?)", rows)


def build_video(video, config, parent, frame_model=None, caption_model=None, embedder=None,
                remote=None, *, allow_reserved=False):
    media = Path(video.path)
    if _file_hash(media) != video.sha256:
        raise ValueError(f"{video.video_id} media changed since freezing")
    target = config.directory(parent, video)
    loader = LOADERS[config.system]
    options = {"allow_reserved": True} if allow_reserved and config.system == "B2" else {}
    if target.exists():
        loader(target, video.video_id, config=config, expected=video, **options)
        print(f"Validated cached {config.system} {video.video_id}", flush=True)
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent, prefix=".building-") as workspace:
        workspace = Path(workspace)
        stage = workspace / "index"
        stage.mkdir()
        seconds = {}
        details = {}
        packages = ("torch", "transformers", "numpy", "pillow")
        if remote is None:
            tick = perf_counter()
            frames = decode_frames(media, workspace / "decode", video.duration_s, config.indexing["decode"])
            seconds["decode"] = perf_counter() - tick
            details["ffmpeg"] = subprocess.check_output(["ffmpeg", "-version"], text=True).splitlines()[0]
        if config.system == "B2":
            if remote is None:
                rows, elapsed, frame_details = index_frames(frames, stage, config, frame_model)
                seconds.update(elapsed)
                details.update(frame_details)
            else:
                report = remote(video.model_dump(), config.model_dump())
                rows = report.pop("rows")
                for row, content in zip(rows, report.pop("jpegs"), strict=True):
                    evidence = stage / row[2]
                    evidence.parent.mkdir(exist_ok=True)
                    evidence.write_bytes(content)
                np.save(stage / "frames.npy", report.pop("vectors"), allow_pickle=False)
                seconds.update(report.pop("timings_s"))
                details = report
        else:
            packages += ("sentence-transformers",)
            if remote is None:
                tick = perf_counter()
                captions = generate_captions(frames, video.duration_s, config.indexing, caption_model)
                seconds["caption_generation"] = perf_counter() - tick
            else:
                report = remote(video.model_dump(), config.model_dump())
                captions = report.pop("captions")
                seconds.update(report["timings_s"])
                details["caption_worker"] = report
            rows = [(i, c["start_s"], c["end_s"], c["text"]) for i, c in enumerate(captions)]
            tick = perf_counter()
            embedded = embedder.corpus([row[-1] for row in rows])
            if isinstance(embedded, dict):
                details["embedding_worker"] = {
                    key: value for key, value in embedded.items() if key != "vectors"
                }
                embedded = embedded["vectors"]
            np.save(stage / "captions.npy", embedded, allow_pickle=False)
            seconds["caption_embedding"] = perf_counter() - tick
            details["caption_windows"] = captions
        sqlite_write(stage, video, config.system, rows)
        content = ["index.sqlite"]
        content += ["frames.npy", *(row[2] for row in rows)] if config.system == "B2" else ["captions.npy"]
        meta = IndexMeta(video_id=video.video_id, synthetic=False, models=config.models,
                         revisions=config.revisions, config_hash=config.config_hash, timings_s=seconds,
                         library_versions={name: version(name) for name in packages},
                         peak_memory_mib=peak_memory(config.device if remote is None else "cpu"),
                         created_at=datetime.now(timezone.utc).isoformat())
        _write_report(stage / "meta.json", {**meta.model_dump(), **details, "media_sha256": video.sha256,
                                           "content_sha256": {name: _file_hash(stage / name) for name in content},
                                           "visual_config": config.model_dump()})
        loader(stage, video.video_id, config=config, expected=video, **options)
        try:
            stage.rename(target)
        except OSError:
            if not target.exists():
                raise
            loader(target, video.video_id, config=config, expected=video, **options)
        print(f"Published {config.system} {video.video_id}: {len(rows)} rows, {seconds}", flush=True)


def run(root, configs, systems, smoke, remote=None):
    frozen = json.loads((root / "inputs.json").read_text(encoding="utf-8"))
    videos = {vid: VideoMetadata.model_validate(value) for vid, value in frozen["videos"].items()}
    ids = sorted(videos)
    if smoke:
        membership = json.loads((root / "smoke-members.json").read_bytes())
        if membership != {"manifest_sha256": frozen["manifest_sha256"], "video_ids": ids[:2]}:
            raise ValueError("Smoke membership differs from frozen inputs")
        ids = ids[:2]
    build_indexes(root, configs, systems, [videos[vid] for vid in ids], remote)


def build_indexes(root, configs, systems, videos, remote=None, caption_embedder=None, *, allow_reserved=False):
    for system in systems:
        config = configs[system]
        to_build = any(not config.directory(root / "indexes" / video.video_id, video).exists()
                       for video in videos)
        tick = perf_counter()
        frame_model = None
        if to_build and system == "B2" and remote is None:
            frame_model = SiglipEncoder(config, use_pread=allow_reserved and os.name == "nt")
        caption_model = PixelCaptioner(config) if to_build and system == "B3" and remote is None else None
        embedder = (caption_embedder or CaptionEncoder(config)) if to_build and system == "B3" else None
        print(f"{system} model load: {perf_counter() - tick:.2f}s", flush=True)
        for video in videos:
            build_video(video, config, root / "indexes" / video.video_id, frame_model, caption_model,
                        embedder, remote, allow_reserved=allow_reserved)
        del frame_model, caption_model, embedder


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--system", choices=("B2", "B3"), required=True)
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--caption-device", choices=("cpu", "cuda"), default="cuda")
    parser.add_argument("--small-caption", action="store_true")
    args = parser.parse_args()
    configs = default_configs(args.caption_device, args.small_caption)
    _write_report(args.root / ("config-" + configs[args.system].config_hash[:16] + ".json"),
                  configs[args.system].model_dump())
    run(args.root, configs, [args.system], args.smoke)


if __name__ == "__main__":
    main()
