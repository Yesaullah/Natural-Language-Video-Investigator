"""Prepare playback clips and contact sheets for inspecting real retrieval evidence."""

import argparse
from io import BytesIO
import json
from pathlib import Path
import subprocess

from PIL import Image, ImageDraw

from vi.eval.run_eval import _write_report


def source_frame(path, time):
    output = subprocess.check_output([
        "ffmpeg", "-v", "error", "-ss", f"{max(0, time - 0.005):.6f}", "-i", path,
        "-frames:v", "1", "-f", "image2pipe", "-c:v", "mjpeg", "pipe:1",
    ])
    return Image.open(BytesIO(output)).convert("RGB")


def export(report, labels, output, query_keys):
    output.mkdir(parents=True, exist_ok=True)
    systems = report["system_reports"]
    predictions = {
        system: {(row["video_id"], row["qid"]): row for row in systems[system]["predictions"]}
        for system in ("B2", "B3")
    }
    records = []
    for vid, qid in query_keys:
        label = labels[vid, qid]
        b2_index = systems["B2"]["indexes"][vid]
        b3_index = systems["B3"]["indexes"][vid]
        media = b2_index["video"]["path"]
        b2 = predictions["B2"][vid, qid]["results"][0]
        b3 = predictions["B3"][vid, qid]["results"][0]
        jpeg = b2["evidence"]["frames"][0]
        timestamp = next(row["t_s"] for row in b2_index["frames"]
                         if Path(row["jpg_path"]).name == Path(jpeg).name)
        if not b2["start_s"] <= timestamp < b2["end_s"]:
            raise ValueError("Rank-one frame is outside the playback window")
        caption_rows = [
            row for row in b3_index["caption_windows"]
            if row["text"] in b3["evidence"]["captions"]
            and int(row["start_s"]) < b3["end_s"] and row["end_s"] > b3["start_s"]
        ]
        tiles = [(f"B2 stored JPEG {timestamp:.3f}s", Image.open(jpeg).convert("RGB")),
                 (f"B2 source {timestamp:.3f}s", source_frame(media, timestamp))]
        for i, row in enumerate(caption_rows, 1):
            tiles.extend((f"B3 caption {i}, source {t:.3f}s", source_frame(media, t))
                         for t in row["sample_times_s"])
        for lo, hi in label["gold_windows"]:
            tiles.extend((f"Gold source {t:.3f}s", source_frame(media, t))
                         for t in (lo, (lo + hi) / 2, max(lo, hi - 0.1)))
        sheet = Image.new("RGB", (900, 190 * ((len(tiles) + 3) // 4)), "white")
        draw = ImageDraw.Draw(sheet)
        for i, (title, image) in enumerate(tiles):
            x, y = (i % 4) * 225, (i // 4) * 190
            image.thumbnail((220, 165))
            sheet.paste(image, (x, y))
            draw.text((x, y + 166), title, fill="black")
        sheet_path = output / f"{vid}-{qid}.jpg"
        sheet.save(sheet_path, quality=90)
        for system, winner in (("B2", b2), ("B3", b3)):
            start, end = winner["start_s"], winner["end_s"]
            subprocess.run([
                "ffmpeg", "-v", "error", "-y", "-ss", str(start), "-i", media, "-t", str(end - start),
                "-map", "0:v:0", "-an", "-c:v", "libx264", str(output / f"{vid}-{qid}-{system}.mp4"),
            ], check=True)
        records.append({"video_id": vid, "qid": qid, "query": label["query"],
                        "gold_windows": label["gold_windows"], "B2": b2, "B2_frame_time": timestamp,
                        "B3": b3, "B3_caption_rows": caption_rows, "contact_sheet": sheet_path.as_posix()})
    _write_report(output / "records.json", {"records": records})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--labels", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--query-key", action="append", default=[], help="Optional VIDEO/QID to inspect")
    args = parser.parse_args()
    report = json.loads(args.report.read_bytes())
    labels = {}
    for line in args.labels.read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        labels[row["video_id"], row["qid"]] = row
    pairs = [tuple(key.split("/", 1)) for key in args.query_key]
    if not pairs:
        pairs = [next(key for key in report["query_keys"] if key[0] == vid) for vid in report["video_ids"]]
    export(report, labels, args.output, pairs)


if __name__ == "__main__":
    main()
