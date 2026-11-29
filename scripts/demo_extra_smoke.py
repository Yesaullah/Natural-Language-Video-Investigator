"""Search each extra demo video with its invented example questions and check playability.

Run from the repository root:  python -m scripts.demo_extra_smoke <output.json>
Loads real models offline (one process). Checks that every search returns windows inside the
video and that the playback file matches the catalog hash. It does not check correctness:
no labels exist for these videos. Writes sentence-vector caches under app/cache/.
"""
import json
import sys
from pathlib import Path

from app.build_catalog import EXTRA
from app.engine import ROOT, Engine
from app.variants import VARIANTS
from vi.transcript_pilot import file_sha256


def main(argv):
    if len(argv) != 1:
        raise SystemExit(__doc__)
    output = Path(argv[0])
    engine = Engine()
    rows, problems = [], []
    for video_id in EXTRA:
        entry = engine.entries[video_id]
        playback = ROOT / entry["playback_path"]
        if not playback.is_file() or file_sha256(playback) != entry["playback_sha256"]:
            problems.append(f"{video_id}: playback file missing or changed")
        for question in entry["example_questions"]:
            for key in VARIANTS:
                found = engine.search(video_id, question, key).result
                windows = [(round(c.start_s, 2), round(c.end_s, 2)) for c in found.results]
                if not windows:
                    problems.append(f"{video_id} {key}: no result for {question!r}")
                if any(not 0 <= start < end <= entry["duration_s"] + 1e-6 for start, end in windows):
                    problems.append(f"{video_id} {key}: window outside the video for {question!r}")
                top = found.results[0] if found.results else None
                rows.append({"video_id": video_id, "variant": key, "question": question,
                             "route": found.route, "abstained": found.abstained,
                             "result_count": len(windows), "windows": windows,
                             "top_score": None if top is None else top.score})
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps({"searches": len(rows), "problems": problems, "rows": rows}, indent=1) + "\n")
    print(f"searches: {len(rows)}  problems: {len(problems)}")
    for line in problems:
        print(" ", line)
    for row in rows:
        if row["variant"] == "candidate":
            print(f"{row['video_id']} | {row['route']} | {row['result_count']} | "
                  f"{row['windows'][:1]} | {row['question']}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
