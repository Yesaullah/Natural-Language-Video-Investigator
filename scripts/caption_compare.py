"""O6 caption comparison: arms, allowed videos, scoring and the judging page. No model is loaded here.

The rule and constants were written in EXPERIMENTS.md (O6 entry) before any run. Frames,
captions, the page and the arm key stay under index/overnight/o6/ (ignored by Git);
results/o6-caption-compare/ holds counts only.

  python -B -m scripts.caption_compare sheet     frames, shuffled sheet, key and page
  python -B -m scripts.caption_compare report    counts, OCR recall and the rule
"""
import argparse
import html
import json
import random
import re
import sqlite3
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "index/overnight/o6"
RESULTS = ROOT / "results/o6-caption-compare"
CONFIG = ROOT / "index/charades-sta-dev/config-0e837fb426ee865b.json"

# The only media this comparison may send. Sealed indexes are read, never written.
VIDEOS = {
    "mx-02-motion-capture": {
        "sha256": "e529d2099a17ebfa71a627855c9b478eb350d2023d39bc56f13ed1b83a424c05",
        "duration_s": 199.815, "media": "index/team-media/mx-02-motion-capture.webm",
        "sealed": "index/team-dev-visual/indexes/mx-02-motion-capture/B3/9d8e8e1b093953125b341bab"},
    "mx-09-fantasy-art": {
        "sha256": "75146c37f50f0e1998e80ca0b7c8d5793979350dd6c1e8450d5ee721a71b1d5d",
        "duration_s": 351.929, "media": "index/team-media/mx-09-fantasy-art.webm",
        "sealed": "index/team-dev-visual/indexes/mx-09-fantasy-art/B3/71beccfb7ce8536498801268"},
    "mx-08-outreach-dashboard": {
        "sha256": "875668ba78a771352e9dc46bf5312771a738672d703084683c9baacf4b41d61d",
        "duration_s": 258.0, "media": "index/team-media/mx-08-outreach-dashboard.webm",
        "sealed": "index/demo-extra/indexes/mx-08-outreach-dashboard/B3/a2b6120f77bb9ecaf3d85fa2"},
}

TEXT_PROMPT = (
    "These frames are consecutive moments from a video, in order. In one sentence, describe what "
    "happens: who or what is present, what they do, and what changes. Then write \"Text:\" and copy "
    "the readable on-screen words exactly as shown, such as titles, menu items and button labels. "
    "If no words are readable, write \"Text: none\". Do not guess words you cannot read."
)
ARMS = {
    "A": {},
    "B": {"max_new_tokens": 128},
    "C": {"max_new_tokens": 128, "long_side": 672},
    "D": {"max_new_tokens": 128, "prompt": TEXT_PROMPT},
    "E": {"max_new_tokens": 128, "long_side": 672, "prompt": TEXT_PROMPT},
}
PER_VIDEO = 8
HALVED = ("C", "E")  # probe estimate over 90 GPU-minutes: every other window, plus the sample
PROBE_WINDOWS = 12
MAX_TRUNCATION = 0.02
MAX_SECONDS = 2.0
MAX_PEAK_GIB = 15.0
MIN_EXTRA_CORRECT = 4
OCR_CONFIDENCE = 60
FRAME_TOLERANCE_S = 0.02


def arm_settings(indexing, arm):
    return {**indexing, **ARMS[arm]}


def check_job(video_id, arm, media_sha256):
    if video_id not in VIDEOS or VIDEOS[video_id]["sha256"] != media_sha256:
        raise ValueError("Only the three listed dev videos may be sent")
    if arm not in ARMS:
        raise ValueError(f"Unknown arm {arm}")


def probe_duration(indexing):
    """Duration that yields exactly the first PROBE_WINDOWS windows of any longer video."""
    return indexing["window_s"] + (PROBE_WINDOWS - 1) * indexing["stride_s"]


def sample_indices(count, per_video=PER_VIDEO):
    return [int((i + 0.5) * count / per_video) for i in range(per_video)]


def run_windows(count):
    return sorted(set(range(0, count, 2)) | set(sample_indices(count)))


def by_index(result):
    """{window index: caption} for a full or a halved run."""
    indices = result.get("indices")
    if indices is None:
        return dict(enumerate(result["captions"]))
    return dict(zip(indices, result["captions"], strict=True))


def rate_captions(result):
    """Captions that count for rates: all of them, or only every other window for a halved run."""
    if result.get("indices") is None:
        return result["captions"]
    return [c for i, c in by_index(result).items() if i % 2 == 0]


def words(text):
    return set(re.findall(r"[a-z]{4,}", text.lower()))


def ocr_vocabulary(ocr, sample_times):
    """Words Tesseract read in any of the window's frames, keyed by frame time."""
    found = set()
    for t in sample_times:
        found |= words(" ".join(ocr.get(f"{t:.3f}", [])))
    return found


def nearest_frame(frames, wanted):
    """Local frame for a remote sample time.

    Another ffmpeg build can report the same sampled frame with a small constant offset
    (7 ms here). Frames are 0.5 s apart, so anything beyond 20 ms is a different frame.
    """
    t, path = min(frames, key=lambda frame: abs(frame[0] - wanted))
    if abs(t - wanted) > FRAME_TOLERANCE_S:
        raise ValueError(f"No local frame near {wanted:.3f} s")
    return path


def sealed_captions(video_id):
    path = (ROOT / VIDEOS[video_id]["sealed"] / "index.sqlite").resolve().as_posix()
    connection = sqlite3.connect(f"file:///{path}?mode=ro&immutable=1", uri=True)
    try:
        return [row[0] for row in connection.execute("select text from caption_units order by start_s")]
    finally:
        connection.close()


def load_runs(directory):
    """{video: {arm: result}} for every saved full run."""
    runs = {}
    for video_id in VIDEOS:
        for arm in ARMS:
            path = Path(directory) / f"{video_id}-{arm}.json"
            if path.exists():
                runs.setdefault(video_id, {})[arm] = json.loads(path.read_text(encoding="utf-8"))
    return runs


def summarise(runs, ocr):
    summary = {}
    for arm in ARMS:
        parts = {v: runs[v][arm] for v in runs if arm in runs[v]}
        if set(parts) != set(VIDEOS):
            continue
        captions = [(v, c) for v, part in parts.items() for c in rate_captions(part)]
        recalls, found, total = [], 0, 0
        for v, c in captions:
            vocabulary = ocr_vocabulary(ocr.get(v, {}), c["sample_times_s"])
            if vocabulary:
                hits = len(vocabulary & words(c["text"]))
                recalls.append(hits / len(vocabulary))
                found, total = found + hits, total + len(vocabulary)
        windows = len(captions)
        summary[arm] = {
            "windows": windows,
            "truncated": sum(c["truncated"] for _, c in captions),
            "truncated_by_video": {v: [sum(c["truncated"] for c in rate_captions(p)), len(rate_captions(p))]
                                   for v, p in parts.items()},
            "empty": sum(not c["text"] for p in parts.values() for c in p["captions"]),
            "generation_s": round(sum(p["generation_s"] for p in parts.values()), 1),
            "seconds_per_window": round(sum(p["generation_s"] for p in parts.values())
                                        / sum(len(p["captions"]) for p in parts.values()), 3),
            "peak_allocated_gib": round(max(p["peak_memory_mib"]["cuda_peak_allocated"]
                                            for p in parts.values()) / 1024, 2),
            "batch": sorted({p["batch"] for p in parts.values()}),
            "median_words": median(len(c["text"].split()) for _, c in captions),
            "ocr_windows": len(recalls),
            "ocr_recall_mean": round(sum(recalls) / len(recalls), 3) if recalls else None,
            "ocr_words_found": [found, total],
        }
    return summary


def apply_rule(summary, check):
    """check = {arm: {"correct": n, "invented": n, "unverifiable": n}}. Returns reasons and choice."""
    verdicts = {}
    for arm in ARMS:
        if arm == "A" or arm not in summary:
            continue
        s = summary[arm]
        failed = []
        if s["truncated"] >= MAX_TRUNCATION * s["windows"]:
            failed.append("truncation")
        if s["empty"]:
            failed.append("empty caption")
        if s["seconds_per_window"] > MAX_SECONDS:
            failed.append("time")
        if s["peak_allocated_gib"] > MAX_PEAK_GIB:
            failed.append("memory")
        if check is None or arm not in check:
            failed.append("not judged")
        else:
            if check[arm]["correct"] - check["A"]["correct"] < MIN_EXTRA_CORRECT:
                failed.append("on-screen detail")
            if check[arm]["invented"] > check["A"]["invented"]:
                failed.append("invented text")
        verdicts[arm] = failed
    passing = [arm for arm, failed in verdicts.items() if not failed]
    choice = min(passing, key=lambda arm: summary[arm]["seconds_per_window"]) if passing else "A"
    return {"failed": verdicts, "passing": passing, "recommended": choice}


def shuffled_arms(window_id):
    order = list(ARMS)
    random.Random(f"o6:{window_id}").shuffle(order)
    return order


def score_check(judged, key):
    """judged = {window_id: [flags for label 1..5]}; flags is a string using c, i and u."""
    counts = {arm: {"correct": 0, "invented": 0, "unverifiable": 0} for arm in ARMS}
    if set(judged) != set(key):
        raise ValueError("Every sampled window must be judged, and no other")
    for window_id, flags in judged.items():
        if len(flags) != len(ARMS) or any(set(f) - set("ciu") for f in flags):
            raise ValueError(f"Bad flags for {window_id}")
        for arm, flag in zip(key[window_id], flags, strict=True):
            for letter, name in (("c", "correct"), ("i", "invented"), ("u", "unverifiable")):
                counts[arm][name] += letter in flag
    return counts


def strict_check(judged, key):
    """Same counts, but a caption with invented text earns no correct detail.

    A sensitivity figure declared before the key was opened; the rule uses score_check.
    """
    counts = score_check(judged, key)
    for arm in counts:
        counts[arm]["correct"] = 0
    for window_id, flags in judged.items():
        for arm, flag in zip(key[window_id], flags, strict=True):
            counts[arm]["correct"] += "c" in flag and "i" not in flag
    return counts


def build_sheet():
    from PIL import Image, ImageDraw

    from scripts.charades_indexes import decode_frames

    runs = load_runs(OUT / "raw")
    ocr_path = OUT / "ocr.json"
    ocr = json.loads(ocr_path.read_text(encoding="utf-8")) if ocr_path.exists() else {}
    indexing = json.loads(CONFIG.read_text(encoding="utf-8"))["indexing"]
    sheets = OUT / "sheets"
    sheets.mkdir(parents=True, exist_ok=True)
    key, lines, blocks = {}, [], []
    for video_id, video in VIDEOS.items():
        folder = OUT / "frames" / video_id
        if folder.exists():
            frames = [(t, folder / name) for t, name in
                      json.loads((OUT / "frames" / f"{video_id}.json").read_text(encoding="utf-8"))]
        else:
            folder.parent.mkdir(parents=True, exist_ok=True)
            frames = decode_frames(ROOT / video["media"], folder, video["duration_s"], indexing["decode"])
            (OUT / "frames" / f"{video_id}.json").write_text(
                json.dumps([[t, p.name] for t, p in frames]), encoding="utf-8")
        base = runs[video_id]["A"]["captions"]
        for index in sample_indices(len(base)):
            window_id = f"{video_id}-w{index:03d}"
            window = base[index]
            paths = [nearest_frame(frames, t) for t in window["sample_times_s"]]
            images = [Image.open(p).convert("RGB") for p in paths]
            for im in images:
                im.thumbnail((960, 960))
            width, height = images[0].size
            canvas = Image.new("RGB", (width * 2, height * 2), "black")
            for n, im in enumerate(images):
                canvas.paste(im, ((n % 2) * width, (n // 2) * height))
            draw = ImageDraw.Draw(canvas)
            draw.line([(width, 0), (width, height * 2)], fill="red", width=3)
            draw.line([(0, height), (width * 2, height)], fill="red", width=3)
            canvas.save(sheets / f"{window_id}.jpg", quality=92)
            key[window_id] = shuffled_arms(window_id)
            texts = []
            for arm in key[window_id]:
                caption = by_index(runs[video_id][arm])[index]
                if caption["sample_times_s"] != window["sample_times_s"]:
                    raise ValueError(f"Arms disagree on frames for {window_id}")
                texts.append(caption["text"])
            span = f"{window['start_s']:.1f}-{window['end_s']:.1f} s"
            lines += [f"## {window_id} ({span})", ""]
            lines += [f"{n}. {' '.join(text.split())}" for n, text in enumerate(texts, 1)] + [""]
            read = sorted(ocr_vocabulary(ocr.get(video_id, {}), window["sample_times_s"]))
            cells = "".join(f"<td><b>{n}</b><p>{html.escape(t)}</p></td>" for n, t in enumerate(texts, 1))
            blocks.append(
                f"<section><h2>{window_id} ({span})</h2><a href=\"sheets/{window_id}.jpg\">"
                f"<img loading=\"lazy\" src=\"sheets/{window_id}.jpg\" alt=\"four frames\"></a>"
                f"<table><tr>{cells}</tr></table><details><summary>Words read by OCR</summary>"
                f"<p>{html.escape(', '.join(read) or 'none')}</p></details></section>")
    (OUT / "key.json").write_text(json.dumps(key, indent=1), encoding="utf-8")
    (OUT / "sheet.md").write_text("\n".join(lines), encoding="utf-8")
    (OUT / "page.html").write_text(
        "<!doctype html><meta charset=\"utf-8\"><title>Caption comparison</title><style>"
        "body{font:15px/1.5 system-ui;margin:24px;max-width:1500px}img{max-width:100%}"
        "table{border-collapse:collapse;table-layout:fixed;width:100%}"
        "td{border:1px solid #999;vertical-align:top;padding:8px;overflow-wrap:anywhere}</style>"
        "<h1>Caption comparison: judge each numbered caption against the four frames</h1>"
        "<p>The numbers are shuffled for every window. For each caption, note: correct on-screen "
        "detail (names a word or phrase you can see), invented text (states on-screen text that is "
        "in none of the four frames), or cannot verify. The key is in key.json; open it afterwards. "
        "Caption length still hints at the setting.</p>" + "".join(blocks), encoding="utf-8")
    print(f"{len(key)} windows: {OUT / 'page.html'}")


def report():
    runs = load_runs(OUT / "raw")
    ocr_path = OUT / "ocr.json"
    ocr = json.loads(ocr_path.read_text(encoding="utf-8")) if ocr_path.exists() else {}
    summary = summarise(runs, ocr)
    match = {}
    for video_id in runs:
        if "A" in runs[video_id]:
            stored = sealed_captions(video_id)
            made = [c["text"] for c in runs[video_id]["A"]["captions"]]
            match[video_id] = [sum(a == b for a, b in zip(stored, made)), len(stored), len(made)]
    check_path, check, strict = OUT / "ai-check.json", None, None
    if check_path.exists():
        key = json.loads((OUT / "key.json").read_text(encoding="utf-8"))
        judged_flags = json.loads(check_path.read_text(encoding="utf-8"))["windows"]
        check, strict = score_check(judged_flags, key), strict_check(judged_flags, key)
    result = {"arms": ARMS, "summary": summary, "a_matches_sealed_[same,stored,rerun]": match,
              "ai_check": check, "sample_windows": PER_VIDEO * len(VIDEOS),
              "rule": apply_rule(summary, check),
              "sensitivity_strict_correct": {"ai_check": strict, "rule": apply_rule(summary, strict),
                                             "decides": False},
              "label": "AI check from frames, blinding weak, not the plan's two-member rating"}
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "summary.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    for arm, s in summary.items():
        judged = check[arm] if check else None
        print(arm, f"trunc {s['truncated']}/{s['windows']} s/win {s['seconds_per_window']} "
                   f"peak {s['peak_allocated_gib']} GiB words {s['median_words']} "
                   f"ocr {s['ocr_recall_mean']} check {judged}")
    print("A matches sealed:", match)
    print("rule:", result["rule"])
    print("strict (does not decide):", strict, apply_rule(summary, strict))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("step", choices=("sheet", "report"))
    {"sheet": build_sheet, "report": report}[parser.parse_args().step]()
