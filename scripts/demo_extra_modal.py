"""Build B2 or B3 for the four extra demo videos on Modal T4, using the pinned worker.

  python -B -m modal run -m scripts.demo_extra_modal::build_demo_extra --system B2
  python -B -m modal run -m scripts.demo_extra_modal::build_demo_extra --system B3

Only video bytes, video metadata and index settings go to Modal. Captions are embedded on the
laptop CPU. Raw worker results are kept under index/demo-extra/raw/ so a local failure does
not cost a second GPU run.
"""
import json
from time import perf_counter

from scripts.demo_upload_shared import load_raw, save_raw
from scripts.modal_charades_captions import VisualWorker, app


@app.local_entrypoint()
def build_demo_extra(system: str, workers: int = 3):
    from pathlib import Path

    from scripts import demo_extra_index as extra
    from scripts.charades_indexes import build_indexes

    if system not in ("B2", "B3") or not 1 <= workers <= 3:
        raise ValueError("Use --system B2 or B3 and one to three workers")
    configs = extra.configs()
    config = configs[system]
    videos = [extra.video(video_id)[0] for video_id in extra.MEDIA]
    raw = extra.OUT / "raw"
    raw.mkdir(parents=True, exist_ok=True)

    def cache(video_id):
        return raw / f"{system}-{video_id}"

    pending = [v for v in videos
               if not (cache(v.video_id) / "report.json").exists()
               and not config.directory(extra.OUT / "indexes" / v.video_id, v).exists()]
    started = perf_counter()
    for offset in range(0, len(pending), workers):
        batch = pending[offset:offset + workers]
        calls = [(v, perf_counter(), VisualWorker().generate.spawn(
            v.model_dump(), config.model_dump(), Path(v.path).read_bytes())) for v in batch]
        for v, spawned, call in calls:
            result = call.get()
            save_raw(cache(v.video_id), result)
            print(f"{system} {v.video_id}: wall {perf_counter() - spawned:.1f}s "
                  f"worker {({k: round(s, 1) for k, s in result['timings_s'].items()})}", flush=True)
    print(f"{system}: GPU phase wall {perf_counter() - started:.1f}s for {len(pending)} videos", flush=True)
    build_indexes(extra.OUT, configs, [system], videos,
                  remote=lambda data, _: load_raw(cache(data["video_id"])))
    print(f"{system}: all indexes published", flush=True)
