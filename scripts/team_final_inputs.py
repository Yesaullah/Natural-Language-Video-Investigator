import json, sys
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path

import numpy as np
from scripts import nmsqa_dev_comparison as nmsqa
from scripts.charades_indexes import build_indexes, default_configs
from vi.eval.visual_eval import charades_reference
from vi.schema import IndexMeta, QueryLabel, VideoMetadata
from vi.search.caption_index import load_caption_index
from vi.search.frame_index import load_frame_index
from vi.search.index import load_transcript_index
from vi.search.visual_provenance import VisualConfig
from vi.transcript_pilot import file_sha256, probe_media, write_index, index_audio

OUT = Path("index/team-final-dev")
TEAM = Path("index/team-dev-visual")
CHAR = Path("index/charades-sta-dev")
MANIFEST = Path("data/tl/manifest.json")
LABELS = Path("data/tl/queries_dev.jsonl")
HIST = {"sp-01-jane-goodall": "sp01-diagnostic", "sp-07-noam-chomsky": "sp07-diagnostic"}
NEW = ("ac-03-lacemaking", "ac-09-origami", "mx-02-motion-capture", "mx-09-fantasy-art")
IDS = sorted((*HIST, *NEW))
NMSQA = nmsqa.ROOT / "report.json"
B2_CONFIG = default_configs()["B2"]
REVISIONS = {"whisper": nmsqa.WHISPER_REV, "text_embed": nmsqa.QWEN_REV}

def read(path):
    return json.loads(path.read_bytes())

def rows(path):
    return path.read_bytes().splitlines()

def input_records():
    selected = {row["video_id"]: row for row in read(MANIFEST)["records"] if row["video_id"] in IDS}
    assert set(selected) == set(IDS) and {row["split"] for row in selected.values()} == {"dev"}
    selection = read(TEAM / "selection.json")
    assert file_sha256(MANIFEST) == selection["manifest_sha256"]
    assert set(selection["videos"]) == set(NEW)
    frozen = TEAM / "frozen-queries-dev.jsonl"
    assert file_sha256(frozen) == "7abc347df2158c2c27f5d29bdc54d692e0297cb8b395b5867d49be6f9672471d"
    known = [frozen, *(Path("index") / folder / "labels-before-index.jsonl" for folder in HIST.values())]
    merged = rows(LABELS)
    labels = [QueryLabel.model_validate_json(row) for row in merged]
    assert Counter(merged) == Counter(row for path in known for row in rows(path))
    assert len({(row.video_id, row.qid) for row in labels}) == 32
    assert Counter(row.answerable for row in labels) == {True: 24, False: 8}
    videos, audio = {}, {}
    for vid in IDS:
        media, = Path("index/team-media").glob(vid + ".*")
        duration, audio[vid] = probe_media(media)
        video = VideoMetadata(video_id=vid, path=media.as_posix(), duration_s=duration,
                              sha256=file_sha256(media), dataset="team", split="dev")
        assert all(end <= duration for row in labels if row.video_id == vid for _, end in row.gold_windows)
        if vid in NEW:
            assert video.model_dump() == selection["videos"][vid]["video"]
        videos[vid] = video
    return videos, audio, {path.as_posix(): file_sha256(path) for path in [MANIFEST, LABELS, *known]}

def path_for(vid, video, modality):
    if modality == "B1":
        if vid in HIST:
            return Path("index") / HIST[vid] / "index"
        if vid.startswith("mx-"):
            return TEAM / "diagnostics/b1-indexes" / vid
        return OUT / "transcripts" / vid
    if vid in HIST:
        return B2_CONFIG.directory(OUT / "indexes" / vid, video) if modality == "B2" else None
    directory, = (TEAM / "indexes" / vid / modality).glob("*/meta.json")
    return directory.parent

def artifact(vid, video, modality, path, *, allow_reserved=False):
    raw = read(path / "meta.json")
    if modality == "B1":
        idx = load_transcript_index(path, raw["video_id"], synthetic=False)
        assert (idx.video.sha256, idx.video.duration_s) == (video.sha256, video.duration_s)
        assert raw["revisions"] == REVISIONS
        assert idx.timeline is not None
        state = idx.timeline.status
        count = len(idx.timeline.words)
    else:
        config = VisualConfig.model_validate(raw["visual_config"])
        loader = load_frame_index if modality == "B2" else load_caption_index
        options = {"allow_reserved": True} if allow_reserved and modality == "B2" else {}
        idx = loader(path, vid, config=config, expected=video, **options)
        assert idx.video.sha256 == video.sha256
        state = "indexed"
        count = len(idx.frames if modality == "B2" else idx.captions)
    return {"path": path.as_posix(), "index_video_id": raw["video_id"], "status": state,
            "count": count, "files": {**idx.file_hashes, "meta.json": file_sha256(path / "meta.json")},
            "config_hash": raw["config_hash"], "revisions": raw["revisions"]}

def inventory():
    videos, audio, hashes = input_records()
    records = {}
    for vid, video in videos.items():
        inputs = {}
        for modality in ("B1", "B2", "B3"):
            path = path_for(vid, video, modality)
            if path is None:
                inputs[modality] = {"status": "optional caption index unavailable"}
            elif path.is_dir():
                inputs[modality] = artifact(vid, video, modality, path)
            else:
                inputs[modality] = {"status": "build required", "path": path.as_posix()}
        records[vid] = {"video": video.model_dump(), "audio_stream": audio[vid], "inputs": inputs}
    return {"input_hashes": hashes, "videos": records, "query_counts": {"total":32,"positive":24,"negative":8}}

def build(which):
    videos, audio, _ = input_records()
    import torch
    torch.set_num_threads(4)
    if which == "frames":
        build_indexes(OUT, {"B2": B2_CONFIG}, ["B2"], [videos[vid] for vid in HIST])
        return
    (OUT / "transcripts").mkdir(exist_ok=True)
    config = nmsqa.indexing_config()
    for vid in NEW[:2]:
        video = videos[vid]
        target = path_for(vid, video, "B1")
        if target.exists():
            artifact(vid, video, "B1", target)
            continue
        print("Indexing", vid, flush=True)
        if audio[vid]:
            from sentence_transformers import SentenceTransformer
            embedder = SentenceTransformer(nmsqa.MODEL_ID, revision=nmsqa.QWEN_REV, device="cpu",
                                           truncate_dim=nmsqa.MODEL_DIMENSION, local_files_only=True)
            embedder.default_prompt_name = None
            nmsqa.build_index(Path(video.path), target, video, nmsqa.transcriber(), embedder,
                              nmsqa.config_digest(config))
        else:
            passages, timeline = index_audio(Path(video.path), video.duration_s, False, None)
            meta = IndexMeta(video_id=vid, synthetic=False,
                models={"whisper": nmsqa.WHISPER, "text_embed": nmsqa.MODEL_ID}, revisions=REVISIONS,
                library_versions={pkg: version(pkg) for pkg in ("faster-whisper", "sentence-transformers", "numpy")},
                config_hash=nmsqa.config_digest(config), created_at=datetime.now(timezone.utc).isoformat())
            from tempfile import TemporaryDirectory
            with TemporaryDirectory(dir=target.parent) as workspace:
                stage = Path(workspace) / "index"
                write_index(stage, video, passages, np.empty((0, nmsqa.MODEL_DIMENSION), dtype="float32"),
                            meta, timeline)
                stage.rename(target)
        print(artifact(vid, video, "B1", target), flush=True)

if __name__ == "__main__":
    if sys.argv[1] == "inventory":
        data = json.dumps(inventory(), indent=2)
        with (OUT / "initial-inventory.json").open("x", encoding="utf-8") as stream:
            stream.write(data + "\n")
        for vid, row in json.loads(data)["videos"].items():
            print(vid, [(mod, item["status"]) for mod, item in row["inputs"].items()])
    else:
        build(sys.argv[1])
