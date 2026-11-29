"""Create H.264/AAC playback proxies in app/media/ and record their hashes.

Run from the repo root:  python -m app.make_proxies [--force]
Sources come from app/catalog.json (never a directory glob).
"""
import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
CATALOG = ROOT / "app/catalog.json"
MEDIA = ROOT / "app/media"
ALLOW = ["ac-03-lacemaking", "ac-09-origami", "mx-02-motion-capture",
         "mx-09-fantasy-art", "sp-01-jane-goodall", "sp-07-noam-chomsky",
         "ac-01-bmx", "mx-08-outreach-dashboard", "sp-03-alyssa-wright", "sp-06-david-suzuki"]
PIXEL_BOUND = 12.0


def fail(message):
    print(f"make_proxies: FAIL {message}", file=sys.stderr)
    raise SystemExit(1)


def run(cmd):
    done = subprocess.run(cmd, capture_output=True, text=True)
    if done.returncode:
        fail(f"{cmd[0]} failed: {done.stderr.strip()[:500]}")
    return done.stdout


def probe(path):
    out = run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)])
    return json.loads(out)


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def video_start(info):
    stream = next(s for s in info["streams"] if s["codec_type"] == "video")
    return float(stream.get("start_time", 0) or 0)


def encode(src, dst):
    tmp = dst.with_name(dst.stem + ".part.mp4")
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(src), "-map", "0:v:0", "-map", "0:a:0?",
           "-vf", "scale='min(1280,iw)':-2", "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
           "-pix_fmt", "yuv420p", "-force_key_frames", "expr:gte(t,n_forced*1)", "-c:a", "aac",
           "-b:a", "128k", "-movflags", "+faststart", "-threads", "2", str(tmp)]
    try:
        run(cmd)
        tmp.replace(dst)
    finally:
        tmp.unlink(missing_ok=True)


def frame(path, t, out):
    run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", str(path),
         "-frames:v", "1", str(out)])
    if not out.exists():
        fail(f"no frame extracted from {path} at {t:.2f}s")
    return Image.open(out).convert("RGB")


def check(entry, src, dst):
    vid, duration = entry["id"], entry["duration_s"]
    sinfo, pinfo = probe(src), probe(dst)
    pdur = float(pinfo["format"]["duration"])
    if abs(pdur - duration) > 0.1:
        fail(f"{vid}: proxy duration {pdur:.3f} vs catalog {duration:.3f}")
    s_start, p_start = video_start(sinfo), video_start(pinfo)
    if abs(p_start) > 0.05:
        fail(f"{vid}: proxy video start_time {p_start:.3f}")
    codecs = {s["codec_type"]: s["codec_name"] for s in pinfo["streams"]}
    if codecs.get("video") != "h264":
        fail(f"{vid}: video codec {codecs.get('video')}")
    if entry["speech_status"] == "no_audio":
        if "audio" in codecs:
            fail(f"{vid}: unexpected audio stream in proxy")
    elif codecs.get("audio") != "aac":
        fail(f"{vid}: audio codec {codecs.get('audio')}")
    diffs = []
    with tempfile.TemporaryDirectory() as tmp:
        for frac in (0.1, 0.5, 0.9):
            t = duration * frac
            a = frame(src, t, Path(tmp) / f"o{frac}.png")
            b = frame(dst, t, Path(tmp) / f"p{frac}.png")
            if b.size != a.size:
                b = b.resize(a.size)
            diff = float(np.abs(np.asarray(a, dtype=np.float32) - np.asarray(b, dtype=np.float32)).mean())
            if diff >= PIXEL_BOUND:
                fail(f"{vid}: pixel diff {diff:.2f} at {t:.1f}s")
            diffs.append(round(diff, 2))
    print(f"{vid}: OK duration={pdur:.3f} (catalog {duration}) start orig={s_start:.3f} proxy={p_start:.3f} "
          f"pixel_diffs={diffs} size={dst.stat().st_size / 1e6:.1f}MB codecs={codecs}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true")
    force = parser.parse_args().force
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    ids = [v["id"] for v in catalog["videos"]]
    if ids != ALLOW:
        fail(f"catalog ids {ids} differ from allow-list")
    MEDIA.mkdir(parents=True, exist_ok=True)
    for entry in catalog["videos"]:
        src = ROOT / entry["media_path"]
        dst = ROOT / entry["playback_path"]
        if dst.parent != MEDIA:
            fail(f"unexpected playback path {dst}")
        if not src.exists():
            fail(f"source missing {src}")
        if force or not dst.exists():
            print(f"encoding {entry['id']} ...", flush=True)
            encode(src, dst)
        check(entry, src, dst)
        entry["playback_sha256"] = sha(dst)
    CATALOG.write_text(json.dumps(catalog, indent=2) + "\n", encoding="utf-8")
    print("catalog playback hashes recorded")


if __name__ == "__main__":
    main()
