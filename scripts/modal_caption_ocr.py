"""O6 reference text: Tesseract on the same sampled frames at source resolution, CPU only.

  python -B -m modal run -m scripts.modal_caption_ocr::read_text

Kept apart from the caption app so that a failed image build cannot stop the caption run.
"""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import modal

from scripts.caption_compare import CONFIG, OCR_CONFIDENCE, OUT, ROOT, VIDEOS, check_job
from scripts.modal_charades_captions import base_image

app = modal.App("video-investigator-caption-ocr")
ocr_image = base_image.apt_install("tesseract-ocr=5.5.*").add_local_python_source("vi", "scripts")


@app.function(image=ocr_image, cpu=4, memory=4096, timeout=900, scaledown_window=2, max_containers=3)
def frame_text(video_id: str, decode: dict, media: bytes):
    import csv
    import io
    import subprocess
    from concurrent.futures import ThreadPoolExecutor
    from hashlib import sha256

    from scripts.charades_indexes import decode_frames

    check_job(video_id, "A", sha256(media).hexdigest())

    def read(item):
        t, path = item
        out = subprocess.run(["tesseract", str(path), "stdout", "-l", "eng", "tsv"], check=True,
                             capture_output=True, text=True, encoding="utf-8",
                             env={"OMP_THREAD_LIMIT": "1", "PATH": "/usr/bin:/bin"}).stdout
        rows = csv.DictReader(io.StringIO(out), delimiter="\t", quoting=csv.QUOTE_NONE)
        return f"{t:.3f}", [r["text"] for r in rows
                            if r.get("text", "").strip() and float(r["conf"]) >= OCR_CONFIDENCE]

    started = perf_counter()
    with TemporaryDirectory() as temporary:
        root = Path(temporary)
        source = root / "video.webm"
        source.write_bytes(media)
        frames = decode_frames(source, root / "frames", VIDEOS[video_id]["duration_s"], decode)
        with ThreadPoolExecutor(4) as pool:
            words = dict(pool.map(read, frames))
    version = subprocess.run(["tesseract", "--version"], capture_output=True, text=True).stdout.splitlines()[0]
    return {"words": words, "frames": len(frames), "seconds": perf_counter() - started, "tesseract": version}


@app.local_entrypoint()
def read_text():
    decode = json.loads(CONFIG.read_bytes())["indexing"]["decode"]
    jobs = {v: frame_text.spawn(v, decode, (ROOT / VIDEOS[v]["media"]).read_bytes()) for v in VIDEOS}
    words, details = {}, {}
    for video_id, job in jobs.items():
        result = job.get()
        words[video_id] = result.pop("words")
        details[video_id] = result
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "ocr.json").write_text(json.dumps(words), encoding="utf-8")
    (OUT / "ocr-run.json").write_text(json.dumps(details, indent=1), encoding="utf-8")
    print(json.dumps(details))
