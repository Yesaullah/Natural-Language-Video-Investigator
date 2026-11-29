"""Finish the held-out `prepare` stage when the published frame indexes record different path forms.

    python -B experiments/heldout/prepare_recorded_paths.py --out <custodian output directory>

Three indexes were built with `--media` given as an absolute path and three with a relative
one. The frozen check compares the whole video record, path included, so no single `--media`
value matches all six. This does what the prepare branch of scripts.team_final_holdout does,
except that each video is passed the path its own frame index recorded. No index is edited or
rebuilt and no label file is opened.

This folder is outside vi/, scripts/ and app/, so the freeze record still applies.
"""

import argparse
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts import team_final_dev as release, team_final_holdout as holdout, team_final_inputs as inputs  # noqa: E402
from vi.schema import VideoMetadata  # noqa: E402
from vi.transcript_pilot import file_sha256  # noqa: E402

PROTOCOL = Path("index/team-final-dev/protocol.json")
MEDIA = Path("index/team-media")


def recorded_path(out, name):
    """The media path stored in this video's one published frame index."""
    metas = list((out / "indexes" / Path(name).stem / "B2").glob("[!.]*/meta.json"))
    release.require(len(metas) == 1, f"{name}: expected one published frame index, found {len(metas)}")
    database = (metas[0].parent / "index.sqlite").resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(database, uri=True)) as conn:
        path = Path(conn.execute("SELECT path FROM video").fetchone()[0])
    release.require(path.resolve() == (MEDIA / name).resolve(),
                    f"{name}: the frame index records a different file: {path}")
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    out = args.out.resolve()
    os.chdir(ROOT)
    target = out / "heldout-inputs.json"
    release.require(not target.exists(), f"Held-out inputs already exist: {target}")
    protocol, protocol_hash, _ = release.protocol_at(PROTOCOL)
    holdout.heldout_manifest()
    os.environ.setdefault("HF_HOME", str(Path("index/pilot-model-cache").resolve()))
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    media = [recorded_path(out, name) for name in holdout.ORIGINALS]
    for path in media:
        print(f"Media path: {path.as_posix()}", flush=True)
    videos = holdout.build_inputs(protocol, media, out, dataset="team", split="test")
    # The scoring stage repeats this comparison. Do it before writing the write-once file.
    for vid, row in videos.items():
        video = VideoMetadata.model_validate(row["video"])
        for system, item in row["inputs"].items():
            release.require(inputs.artifact(vid, video, system, Path(item["path"]),
                                            allow_reserved=True) == item,
                            f"Unexpected artifact provenance for {vid} {system}")
        print(f"Verified {vid}: {', '.join(row['inputs'])}", flush=True)
    release.immutable(target, {
        "protocol_sha256": protocol_hash, "manifest_sha256": file_sha256(inputs.MANIFEST),
        "videos": videos,
    })
    print(f"Wrote {target}")


if __name__ == "__main__":
    main()
