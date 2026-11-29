"""Custodian runner for the one-time held-out evaluation. Run it yourself, in your own terminal.

    python -B experiments/heldout/run_heldout.py --check-only
    python -B experiments/heldout/run_heldout.py

It follows plans/final-retrieval-heldout-handoff.md with the choices in plans/freeze-record.md:
check the freeze record, the labels and the media, write the private release freeze, score once,
then print counts only (never-abstain primary, frozen threshold secondary). The `prepare` stage
of scripts.team_final_holdout must have run first. Windows PowerShell 5.1 is enough.

This folder is outside vi/, scripts/ and app/, so the freeze record still applies.
"""

import argparse
import csv
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts import freeze_record, team_final_dev as release, team_final_holdout as holdout  # noqa: E402
from scripts.team_final_holdout import ORIGINALS, heldout_labels  # noqa: E402
from vi.schema import VideoMetadata  # noqa: E402
from vi.transcript_pilot import file_sha256  # noqa: E402

RECORD = Path("index/overnight/freeze/freeze-2026-11-29.json")
PROTOCOL = Path("index/team-final-dev/protocol.json")
CALIBRATION = Path("index/public-calibration/ytcommentqa/calibration.json")
RESERVED = CALIBRATION.with_name("reserved-inventory.json")
VIDEOS = Path("data/tl/videos.csv")
CUSTODY = Path.home() / "Documents" / "vi-heldout"
SYSTEM = freeze_record.CHOICE["held_out_system"]


def safe_message(error):
    """Describe a label error without repeating query text or timestamps."""
    text, cause = str(error), error.__cause__
    line = re.match(r"Invalid (?:JSON|label) on line (\d+)", text)
    if line and hasattr(cause, "errors"):
        reasons = [f"field {e['loc']}: {re.split(r'''[:'\[(0-9]''', e['msg'])[0].strip()}"
                   for e in cause.errors()]
        return f"line {line[1]}: " + "; ".join(reasons)
    if line:
        return f"line {line[1]}: not valid JSON (check for a BOM, array brackets or trailing commas)"
    if type(error) is ValueError:
        return re.sub(r"\[[^)]*\)", "[times hidden)", text)
    return type(error).__name__


def videos_for(inputs_path):
    """Durations measured by `prepare` when available, otherwise the roster's."""
    if inputs_path.is_file():
        rows = json.loads(inputs_path.read_bytes())["videos"]
        return {vid: VideoMetadata.model_validate(row["video"]) for vid, row in rows.items()}, "prepared inputs"
    with VIDEOS.open(encoding="utf-8", newline="") as handle:
        roster = {row["video_id"]: float(row["duration_s"]) for row in csv.DictReader(handle)}
    return {Path(name).stem: argparse.Namespace(duration_s=roster[Path(name).stem])
            for name in ORIGINALS}, "videos.csv"


def check_labels(path, inputs_path):
    videos, source = videos_for(inputs_path)
    try:
        labels = heldout_labels(path, videos)
    except Exception as error:
        raise SystemExit(f"Label check failed: {safe_message(error)}") from None
    print(f"Labels OK: {len(labels)} rows, durations from {source}")


def check_media_reservation(inputs_path):
    """Each held-out file must be one reserved before the threshold was fitted, and not used to fit it."""
    calibration = json.loads(CALIBRATION.read_bytes())
    if file_sha256(RESERVED) != calibration["reserved_sha256"]:
        raise SystemExit("The reserved media inventory differs from the one used for calibration")
    reserved = set(json.loads(RESERVED.read_bytes())["media_sha256"])
    used = {row["video"]["sha256"] for row in calibration["videos"].values()}
    held = {vid: row["video"]["sha256"] for vid, row in json.loads(inputs_path.read_bytes())["videos"].items()}
    shared = sorted(vid for vid, digest in held.items() if digest in used)
    unreserved = sorted(vid for vid, digest in held.items() if digest not in reserved)
    if shared:
        raise SystemExit(f"Held-out media were also used for public calibration: {shared}")
    if unreserved:
        raise SystemExit(f"Held-out files are not the ones reserved before calibration: {unreserved}")
    print(f"Media OK: {len(held)} held-out files were reserved before calibration and not used in it")


class Reached(Exception):
    """The scorer passed its own checks and was about to load the search models."""


def rehearse(out, labels_path, freeze):
    """Give the proposed freeze to the real run stage and stop before any model loads or search runs."""
    def stop(*_args, **_kwargs):
        raise Reached

    original = release.LocalSearches
    try:
        protocol, protocol_hash, _ = release.protocol_at(PROTOCOL)
        ids = holdout.heldout_manifest()
        with TemporaryDirectory(dir=out) as scratch:
            draft = Path(scratch) / "freeze.json"
            draft.write_text(json.dumps(freeze), encoding="utf-8")
            release.LocalSearches = stop
            holdout.run(argparse.Namespace(out=out, freeze=draft, calibration=CALIBRATION,
                                           labels=labels_path), protocol, protocol_hash, ids)
    except Reached:
        print("Rehearsal OK: the run stage accepts the freeze, inputs and labels")
        return
    except Exception as error:
        raise SystemExit(f"The run stage would refuse: {safe_message(error)}") from None
    finally:
        release.LocalSearches = original
    raise SystemExit("Rehearsal did not stop before searching. Check for a report in the output folder.")


def release_freeze(inputs_path, labels_path):
    thresholds = json.loads(CALIBRATION.read_bytes())["thresholds"]
    return {
        "variant": SYSTEM,
        "threshold": thresholds[SYSTEM],
        "protocol_sha256": file_sha256(PROTOCOL),
        "inputs_sha256": file_sha256(inputs_path),
        "labels_sha256": file_sha256(labels_path),
        "calibration_sha256": file_sha256(CALIBRATION),
    }


def write_freeze(path, freeze):
    """Create the release freeze once. An existing one must match; it is never replaced."""
    if path.exists():
        if json.loads(path.read_bytes()) != freeze:
            raise SystemExit(f"{path} differs from the current files. Do not edit or delete it; "
                             "find out what changed first.")
        print(f"Using the existing release freeze: {path}")
        return
    with path.open("x", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(freeze, indent=2) + "\n")
    print(f"Release freeze written: {path}")


def module(*args):
    return subprocess.run([sys.executable, "-B", "-m", *map(str, args)], check=False).returncode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--labels", type=Path, default=CUSTODY / "queries_test.jsonl")
    parser.add_argument("--out", type=Path, default=CUSTODY / "out")
    parser.add_argument("--check-only", action="store_true", help="check, then stop before writing anything")
    args = parser.parse_args()
    labels, out = args.labels.resolve(), args.out.resolve()
    os.chdir(ROOT)
    inputs_path, report = out / "heldout-inputs.json", out / "heldout-report.json"
    if report.exists():
        raise SystemExit(f"A held-out report already exists: {report}. The run happens once.")
    if not freeze_record.check(Path("."), RECORD):
        raise SystemExit("Code or settings differ from the freeze record")
    check_labels(labels, inputs_path)
    if not inputs_path.is_file():
        if args.check_only:
            print("Held-out inputs are not prepared yet, so the media check is pending")
            return
        raise SystemExit(f"Run the prepare stage first: {inputs_path} is missing")
    check_media_reservation(inputs_path)
    if (out / ".heldout-running").exists():
        raise SystemExit(f"{out / '.heldout-running'} exists. Confirm that no run is active and no report "
                         "was written before removing it for a retry (see the handoff).")
    freeze = release_freeze(inputs_path, labels)
    rehearse(out, labels, freeze)
    if args.check_only:
        return

    print("\nBefore scoring, confirm for yourself:\n"
          "  1. Someone other than the author watched the originals with sound and checked\n"
          "     q05, q06 and at least one answerable question on every video. If that person\n"
          "     worked on the system, record it as a deviation.\n"
          "  2. No search has been run with these questions.\n"
          "  3. The labels are final. After this step they cannot change.\n"
          f"This scores the frozen {SYSTEM} system once.")
    if input("Type RUN to continue: ").strip() != "RUN":
        raise SystemExit("Stopped. Nothing was written or scored.")
    freeze_path = out / "release-freeze.json"
    if release_freeze(inputs_path, labels) != freeze:
        raise SystemExit("Files changed while waiting for confirmation. Nothing was written or scored.")
    write_freeze(freeze_path, freeze)
    if module("scripts.team_final_holdout", "run", "--protocol", PROTOCOL, "--out", out,
              "--freeze", freeze_path, "--calibration", CALIBRATION, "--labels", labels):
        raise SystemExit("Scoring failed. Keep the freeze and labels unchanged. The output above may "
                         "quote labels, so check it before sharing.")
    print("\nCounts (safe to share):")
    if module("scripts.abstention_options", "--heldout-report", report):
        raise SystemExit(f"The report was saved but the counts failed: {report}")
    print(f"Private report: {report}")


if __name__ == "__main__":
    main()
