"""Build a blinded A/B completeness packet for the dev rows where a new variant changes rank one.

Run from the repository root:
  python -m scripts.overnight_ab_packet <report directory> <new packet directory> <new key file>

The report directory comes from scripts.dev_arm_report. The packet holds each question, both
returned windows with their transcript words and sampled frames, the whole-video transcript for
context, and a blank judgments sheet. It holds no arm names, scores or labels. The arm key is
written outside the packet. Only question text is taken from the dev labels.
"""
import argparse
import csv
import json
import random
import secrets
import subprocess
from pathlib import Path

from scripts.team_final_dev import labels_for
from vi.eval.transcript_eval import key_for
from vi.search.index import load_transcript_index
from vi.search.release import sentence_ranges
from vi.transcript_pilot import file_sha256

ROOT = Path(__file__).resolve().parent.parent
RUN = Path("index/team-final-dev")
FRAMES_PER_CLIP = 4

INSTRUCTIONS = """# Blinded completeness review

For each row, read the question, then judge clip A and clip B separately, each on its own bounds.
Write `complete`, `incomplete` or `uncertain` in `judgments.csv` for every clip. For `incomplete`
or `uncertain`, say what is missing in `missing_evidence`. Put your name in `reviewer`.

Rules:
- A clip is `complete` when the words and pictures inside its bounds answer the whole question.
- A sequence question must include both actions in order.
- A why question must include the reason.
- A question asking for terms, a list or an explanation must include them, not only introduce them.
- If the question cannot be answered anywhere in the video, no clip can be complete.
- The transcript is machine speech recognition and may contain errors.

The files under `context/` hold each whole video's transcript. Use them to find out what a full
answer contains, then judge each clip only by what lies inside its bounds.
"""


def require(condition, message):
    if not condition:
        raise ValueError(message)


def words_between(words, start, end):
    return "".join(w.text for w in words if start <= (w.start_s + w.end_s) / 2 < end).strip()


def context_text(words):
    lines = []
    for first, stop in sentence_ranges(words):
        text = "".join(w.text for w in words[first:stop]).strip()
        lines.append(f"[{words[first].start_s:7.2f} - {words[stop - 1].end_s:7.2f}] {text}")
    return "\n".join(lines) + "\n"


def sample_frames(media, start, end, folder, stem):
    names = []
    for i in range(FRAMES_PER_CLIP):
        t = start + (end - start) * (i + 0.5) / FRAMES_PER_CLIP
        name = f"{stem}-{i + 1}.jpg"
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-ss", f"{t:.3f}", "-i", str(media),
                        "-frames:v", "1", "-vf", "scale=480:-2", "-q:v", "4", str(folder / name)], check=True)
        require((folder / name).is_file(), f"No frame at {t:.2f}s in {media}")
        names.append((name, t))
    return names


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("report")
    parser.add_argument("packet")
    parser.add_argument("key")
    args = parser.parse_args(argv)
    source, packet, key_path = Path(args.report), Path(args.packet), Path(args.key)
    require(packet.resolve() not in key_path.resolve().parents, "The arm key must sit outside the packet")
    require(not key_path.exists(), "The arm key already exists")

    report = json.loads((source / "report.json").read_bytes())
    variant = report["variant"]
    labels = {key_for(q): q for q in labels_for(json.loads((RUN / "inputs.json").read_bytes()))}
    rows = [row for row in report["rows"] if row["changed_from_candidate"]]
    require(rows, "No row changed rank one; there is nothing to review")
    new = {tuple(r["key"]): r["result"] for r in json.loads((source / "predictions.json").read_bytes())}
    old = {tuple(r["key"]): r["result"] for r in
           json.loads((RUN / "candidate-predictions.json").read_bytes())["predictions"]}
    catalog = {v["id"]: v for v in json.loads((ROOT / "app/catalog.json").read_bytes())["videos"]}

    packet.mkdir(parents=True, exist_ok=False)
    for folder in ("frames", "context"):
        (packet / folder).mkdir()
    seed = secrets.randbits(32)
    rng = random.Random(seed)
    rng.shuffle(rows)
    key, sections, sheet, transcripts = {}, [], [], {}
    for position, row in enumerate(rows, 1):
        review_id = f"R{position:02d}"
        query_key = (row["video_id"], row["qid"])
        entry = catalog[row["video_id"]]
        media = ROOT / entry["playback_path"]
        require(file_sha256(media) == entry["playback_sha256"], f"Playback file changed: {row['video_id']}")
        vid = row["video_id"]
        if vid not in transcripts:
            index = load_transcript_index(ROOT / entry["indexes"]["B1"]["path"],
                                          entry["indexes"]["B1"]["index_video_id"], synthetic=False)
            transcripts[vid] = index.timeline.words if index.timeline else []
            (packet / "context" / f"{vid}.txt").write_text(
                context_text(transcripts[vid]) or "(no speech detected)\n", encoding="utf-8")
        ordering = ["candidate", variant]
        rng.shuffle(ordering)
        key[review_id] = {"query_key": list(query_key), "arms": dict(zip("AB", ordering))}
        lines = [f"## {review_id}", "", f"Video: `{vid}` (context: `context/{vid}.txt`)", "",
                 f"Question: {labels[query_key].query}", ""]
        for arm, name in zip("AB", ordering):
            results = (new if name == variant else old)[query_key]["results"]
            sheet.append((review_id, arm, "", "", ""))
            lines.append(f"### {review_id} clip {arm}")
            if not results:
                lines += ["", "No returned clip.", ""]
                continue
            start, end = results[0]["start_s"], results[0]["end_s"]
            shots = sample_frames(media, start, end, packet / "frames", f"{review_id}-{arm}")
            lines += ["", f"Bounds: {start:.2f} s to {end:.2f} s", "",
                      f"Words inside the bounds: {words_between(transcripts[vid], start, end) or '(none)'}", "",
                      "Frames: " + ", ".join(f"`frames/{n}` ({t:.1f} s)" for n, t in shots), ""]
        sections.append("\n".join(lines))
    (packet / "packet.md").write_text(INSTRUCTIONS + "\n" + "\n".join(sections), encoding="utf-8")
    with (packet / "judgments.csv").open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("review_id", "arm", "judgment", "missing_evidence", "reviewer"))
        writer.writerows(sheet)
    key_path.parent.mkdir(parents=True, exist_ok=True)
    with key_path.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps({"seed": seed, "variant": variant, "report": source.as_posix(),
                                 "rows": key}, indent=1) + "\n")
    print(f"{len(rows)} rows, {len(sheet)} clips -> {packet.as_posix()}")


if __name__ == "__main__":
    main()
