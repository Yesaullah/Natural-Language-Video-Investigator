"""Index the four extra dev videos for the demo, under index/demo-extra/.

Run from the repository root:
  python -m scripts.demo_extra_index transcribe <video_id>   (local CPU, one video per process)
  python -m scripts.demo_extra_index inventory               (validate indexes, write inputs.json once)

Visual indexes are built by scripts/demo_extra_modal.py. Builders and settings are the pinned
ones used for the earlier team dev videos. Videos are named one by one; nothing is globbed.
Reads no labels and no queries.
"""
import gc
import json
import sys
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory

from vi.schema import IndexMeta, VideoMetadata
from vi.search.visual_provenance import VisualConfig
from vi.transcript_pilot import file_sha256, index_audio, probe_media, write_index

OUT = Path("index/demo-extra")
MANIFEST = Path("data/tl/manifest.json")
SELECTION = Path("index/team-dev-visual/selection.json")
MEDIA = {
    "ac-01-bmx": "index/team-media/ac-01-bmx.webm",
    "mx-08-outreach-dashboard": "index/team-media/mx-08-outreach-dashboard.webm",
    "sp-03-alyssa-wright": "index/demo-extra/media/sp-03-alyssa-wright.mkv",
    "sp-06-david-suzuki": "index/team-media/sp-06-david-suzuki.webm",
}
# The original Ogg file has midstream Theora headers that the pinned strict decoder (-xerror)
# rejects. All three indexes use one derived copy: video re-encoded, audio stream copied.
#   ffmpeg -threads 1 -i <source> -map 0:v:0 -map 0:a:0 -c:v libx264 -preset veryfast -crf 14
#          -pix_fmt yuv420p -fps_mode passthrough -c:a copy -threads 2 <derived>
DERIVED = {
    "sp-03-alyssa-wright": {
        "source": "index/team-media/sp-03-alyssa-wright.ogv",
        "source_sha256": "1d03ffaba1895b92633ade9f17cf5137664d075bc05d828c9a3fe2c792569ace",
        "sha256": "42b4e1ce84ebf6bc98ddfbe24b10f25a3113e1cd2c0bf444fe2eaae9387204f0",
    },
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def video(video_id):
    require(video_id in MEDIA, f"Not an extra demo video: {video_id}")
    records = json.loads(MANIFEST.read_bytes())["records"]
    splits = [row["split"] for row in records if row["video_id"] == video_id]
    require(splits == ["dev"], f"{video_id} is not a dev video in the manifest")
    path = Path(MEDIA[video_id])
    duration, has_audio = probe_media(path)
    metadata = VideoMetadata(video_id=video_id, path=path.as_posix(), duration_s=duration,
                             sha256=file_sha256(path), dataset="team", split="dev")
    if video_id in DERIVED:
        origin = DERIVED[video_id]
        require(metadata.sha256 == origin["sha256"]
                and file_sha256(Path(origin["source"])) == origin["source_sha256"],
                f"{video_id} derived media or its source changed")
    return metadata, has_audio


def configs():
    """The frozen team dev B2 and B3 configurations (T4, float16 captions)."""
    frozen = json.loads(SELECTION.read_bytes())["configs"]
    result = {}
    for system, info in frozen.items():
        path = Path(info["path"])
        require(file_sha256(path) == info["sha256"], f"Frozen {system} configuration changed")
        result[system] = VisualConfig.model_validate_json(path.read_bytes())
    return result


def transcript_path(video_id):
    return OUT / "transcripts" / video_id


def transcribe(video_id):
    """Pinned B1 builder. Whisper is released before the sentence model loads (low-memory laptop)."""
    import numpy as np
    import torch

    from scripts import nmsqa_dev_comparison as nmsqa

    torch.set_num_threads(4)
    metadata, has_audio = video(video_id)
    target = transcript_path(video_id)
    if target.exists():
        print(f"{video_id}: transcript index exists", flush=True)
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    config_hash = nmsqa.config_digest(nmsqa.indexing_config())

    def recognize(audio):
        recognizer = nmsqa.transcriber()
        yield from recognizer(audio)

    class LazyEmbedder:
        def encode(self, texts, **options):
            gc.collect()
            from sentence_transformers import SentenceTransformer

            model = SentenceTransformer(nmsqa.MODEL_ID, revision=nmsqa.QWEN_REV, device="cpu",
                                        truncate_dim=nmsqa.MODEL_DIMENSION, local_files_only=True)
            model.default_prompt_name = None
            return model.encode(texts, **options)

    if has_audio:
        nmsqa.build_index(Path(metadata.path), target, metadata, recognize, LazyEmbedder(), config_hash)
    else:
        passages, timeline = index_audio(Path(metadata.path), metadata.duration_s, False, None)
        meta = IndexMeta(
            video_id=video_id, synthetic=False,
            models={"whisper": nmsqa.WHISPER, "text_embed": nmsqa.MODEL_ID},
            revisions={"whisper": nmsqa.WHISPER_REV, "text_embed": nmsqa.QWEN_REV},
            library_versions={name: version(name) for name in ("faster-whisper", "sentence-transformers", "numpy")},
            config_hash=config_hash, created_at=datetime.now(timezone.utc).isoformat())
        with TemporaryDirectory(dir=target.parent) as workspace:
            stage = Path(workspace) / "index"
            write_index(stage, metadata, passages, np.empty((0, nmsqa.MODEL_DIMENSION), dtype="float32"),
                        meta, timeline)
            stage.rename(target)
    from vi.search.index import load_transcript_index

    index = load_transcript_index(target, video_id, synthetic=False)
    print(f"{video_id}: status={index.timeline.status} passages={len(index.passages)} "
          f"words={len(index.timeline.words)}", flush=True)


def inventory():
    from scripts import team_final_inputs as inputs

    frozen = configs()
    records = {}
    for video_id in MEDIA:
        metadata, has_audio = video(video_id)
        entries = {"B1": inputs.artifact(video_id, metadata, "B1", transcript_path(video_id))}
        for system, config in frozen.items():
            directory = config.directory(OUT / "indexes" / video_id, metadata)
            entries[system] = inputs.artifact(video_id, metadata, system, directory)
        records[video_id] = {"video": metadata.model_dump(), "audio_stream": has_audio, "inputs": entries}
        if video_id in DERIVED:
            records[video_id]["derived_from"] = DERIVED[video_id]
        print(video_id, {name: (item["status"], item["count"]) for name, item in entries.items()}, flush=True)
    with (OUT / "inputs.json").open("x", encoding="utf-8") as stream:
        stream.write(json.dumps({"version": 1, "videos": records}, indent=2) + "\n")


def main(argv):
    if argv[:1] == ["transcribe"] and len(argv) == 2:
        transcribe(argv[1])
    elif argv == ["inventory"]:
        inventory()
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
