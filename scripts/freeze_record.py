"""Write and check the machine part of the freeze record. Reads files; runs no model.

  python -B -m scripts.freeze_record --write index/overnight/freeze/<name>.json --readable plans/freeze-record.md
  python -B -m scripts.freeze_record --check index/overnight/freeze/<name>.json

The held-out labels and inputs are never opened; their hashes stay pending. A record is not
overwritten: a changed choice or a changed file needs a new name. Hashes are of the files as
they are on this laptop (line endings included).
"""
import argparse
import hashlib
import json
import subprocess
import sys
from datetime import datetime
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

HELD_OUT = ("ac-02-skate-paris", "ac-08-farm-drive", "mx-10-whiskers", "mx-03-desert-painter",
            "sp-04-jimmy-wales", "sp-02-pale-red-dot")
PROTOCOL = "index/team-final-dev/protocol.json"
CALIBRATION = "index/public-calibration/ytcommentqa/calibration.json"
CAPTION_CONFIG = "index/charades-sta-dev/config-0e837fb426ee865b.json"
SETTINGS = [PROTOCOL, CALIBRATION, "index/public-calibration/ytcommentqa/calibration-check.json",
            "index/public-calibration/ytcommentqa/verified-review.csv", CAPTION_CONFIG,
            "data/tl/manifest.json", "app/catalog.json", "run_demo.ps1"]
CODE_ROOTS = ("vi", "scripts", "app")
PACKAGES = ("numpy", "torch", "transformers", "sentence-transformers", "faster-whisper", "ctranslate2",
            "bm25s", "pillow", "pydantic")
# The choice made by queue items O7, O11 and O12. Changing it means writing a new record.
CHOICE = {
    "held_out_system": "baseline",
    "held_out_reason": "The frozen release rule keeps the baseline when a gate fails, and the "
                       "completeness gate failed (complete answers 14 baseline, 11 candidate).",
    "demo_default_variant": "candidate",
    "primary_operating_point": "never abstain",
    "secondary_operating_point": "frozen public-calibration threshold",
}


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def allowed(path):
    text = Path(path).as_posix()
    if any(name in text for name in HELD_OUT):
        raise ValueError(f"A freeze record never reads held-out files: {text}")
    return text


def hash_files(root, paths):
    return {allowed(path): sha256(root / path) for path in sorted(paths)}


def code_files(root):
    found = []
    for name in CODE_ROOTS:
        for path in (root / name).rglob("*.py"):
            relative = path.relative_to(root)
            if "__pycache__" not in relative.parts and relative.parts[:2] != ("app", "uploads"):
                found.append(relative.as_posix())
    return found


def tree_digest(root, directory):
    """One digest over every file below an index directory, with the file count."""
    base = root / allowed(directory)
    files = sorted(p for p in base.rglob("*") if p.is_file())
    if not files:
        raise ValueError(f"No index files in {directory}")
    digest = hashlib.sha256()
    for path in files:
        digest.update(f"{allowed(path.relative_to(base))}\0{sha256(path)}\n".encode())
    return {"files": len(files), "sha256": digest.hexdigest()}


def dev_indexes(root):
    catalog = json.loads((root / "app/catalog.json").read_bytes())
    return {allowed(entry["path"]): tree_digest(root, entry["path"])
            for video in catalog["videos"] for _, entry in sorted(video["indexes"].items()) if entry}


def model_revisions(root):
    protocol = json.loads((root / PROTOCOL).read_bytes())
    caption = json.loads((root / CAPTION_CONFIG).read_bytes())
    return {"protocol_encoders": protocol["encoders"], "caption_models": caption["models"],
            "caption_revisions": caption["revisions"]}


def threshold(root, system):
    return json.loads((root / CALIBRATION).read_bytes())["thresholds"][system]


def machine_part(root):
    """Everything that must be identical when the record is checked again."""
    return {
        "choice": CHOICE,
        "secondary_threshold": threshold(root, CHOICE["held_out_system"]),
        "iou_cutoff": json.loads((root / PROTOCOL).read_bytes())["metrics"]["iou_cutoff"],
        "model_revisions": model_revisions(root),
        "settings_files": hash_files(root, SETTINGS),
        "code_files": hash_files(root, code_files(root)),
        "dev_indexes": dev_indexes(root),
    }


def package_versions():
    found = {"python": sys.version.split()[0]}
    for name in PACKAGES:
        try:
            found[name] = version(name)
        except PackageNotFoundError:
            found[name] = None
    return found


def git_state(root):
    def run(*args):
        return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=True).stdout

    changed = run("status", "--porcelain", "--untracked-files=all", "--", *CODE_ROOTS, "run_demo.ps1")
    return {"head": run("rev-parse", "HEAD").strip(),
            "uncommitted_code_files": sorted(line[3:] for line in changed.splitlines())}


def differences(recorded, current, prefix=""):
    if isinstance(recorded, dict) and isinstance(current, dict):
        found = []
        for key in sorted(recorded.keys() | current.keys()):
            found += differences(recorded.get(key), current.get(key), f"{prefix}{key} / ")
        return found
    return [] if recorded == current else [prefix.rstrip(" /")]


def readable(record, name):
    part = record["machine"]
    choice = part["choice"]
    lines = [
        "# Freeze record (readable copy)", "",
        f"Written {record['created']} by an unattended AI run. The record of authority is "
        f"[`{name}`](../{name}), which stays on this laptop. Check it with:", "",
        "```powershell",
        f".\\index\\pilot-venv\\Scripts\\python.exe -B -m scripts.freeze_record --check {name}",
        "```", "",
        "## Choice", "",
        f"- Held-out system: **{choice['held_out_system']}**. {choice['held_out_reason']}",
        f"- Primary result: **{choice['primary_operating_point']}**.",
        f"- Secondary result: **{choice['secondary_operating_point']}**, "
        f"{part['secondary_threshold']!r}, accepted when confidence is at least the threshold.",
        f"- Match rule: rank-one result, IoU at least {part['iou_cutoff']}.",
        f"- Demo default (development only): `{choice['demo_default_variant']}`.", "",
        "## Model revisions", "", "| Use | Revision |", "|---|---|",
    ]
    revisions = part["model_revisions"]
    lines += [f"| {key} | `{value}` |" for key, value in revisions["protocol_encoders"].items()]
    lines += [f"| {key} (captions) | `{value}` |" for key, value in revisions["caption_revisions"].items()]
    lines += ["", "## Hashes", "", "| File | SHA-256 |", "|---|---|"]
    lines += [f"| `{path}` | `{digest}` |" for path, digest in part["settings_files"].items()]
    lines += ["", f"Code files hashed: {len(part['code_files'])} under `vi/`, `scripts/` and `app/`. "
              f"Dev index directories hashed: {len(part['dev_indexes'])}. Full list in the record.", "",
              "## Git", "", f"HEAD when written: `{record['git']['head']}`. "
              f"{len(record['git']['uncommitted_code_files'])} code files were not committed, so the "
              "HEAD commit alone does not contain the frozen code.", "",
              "## Pending", ""]
    lines += [f"- {item}" for item in record["pending"]]
    return "\n".join(lines) + "\n"


def write(root, target, page):
    if (root / target).exists():
        raise SystemExit(f"{target} exists; a freeze record is never overwritten")
    record = {"created": datetime.now().astimezone().isoformat(timespec="seconds"),
              "machine": machine_part(root), "packages": package_versions(), "git": git_state(root),
              "labels_sha256": None, "inputs_sha256": None,
              "pending": ["Held-out label hash (custodian)", "Held-out input hash (built after the freeze)",
                          "Git commit containing the frozen code (maintainer)",
                          "Independent verification of the held-out labels"]}
    (root / target).parent.mkdir(parents=True, exist_ok=True)
    (root / target).write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
    if page:
        (root / page).write_text(readable(record, Path(target).as_posix()), encoding="utf-8")
    print(f"{target}: {len(record['machine']['code_files'])} code files, "
          f"{len(record['machine']['dev_indexes'])} index directories, sha256 {sha256(root / target)}")


def check(root, target):
    recorded = json.loads((root / target).read_bytes())["machine"]
    found = differences(recorded, machine_part(root))
    for item in found[:40]:
        print("changed:", item)
    print(f"{len(found)} differences from {target}")
    return not found


def main():
    parser = argparse.ArgumentParser()
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--write")
    action.add_argument("--check")
    parser.add_argument("--readable")
    args = parser.parse_args()
    if args.write:
        write(Path("."), args.write, args.readable)
    elif not check(Path("."), args.check):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
