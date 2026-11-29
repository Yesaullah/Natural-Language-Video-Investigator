import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CATALOG = json.loads((ROOT / "app/catalog.json").read_text(encoding="utf-8"))
FITS = json.loads((ROOT / "app/fits.json").read_text(encoding="utf-8"))
VIDEOS = {v["id"]: v for v in CATALOG["videos"]}
ORIGINAL = ["ac-03-lacemaking", "ac-09-origami", "mx-02-motion-capture",
            "mx-09-fantasy-art", "sp-01-jane-goodall", "sp-07-noam-chomsky"]
EXTRA = ["ac-01-bmx", "mx-08-outreach-dashboard", "sp-03-alyssa-wright", "sp-06-david-suzuki"]
ALLOW = ORIGINAL + EXTRA
NOTE = "Previously exposed during design; do not cite as evidence of performance."


def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for k, v in value.items():
            yield k
            yield from strings(v)
    elif isinstance(value, list):
        for v in value:
            yield from strings(v)


def test_ids_exact():
    assert [v["id"] for v in CATALOG["videos"]] == ALLOW


def test_no_label_strings():
    for text in strings(CATALOG):
        low = text.lower()
        assert "queries_" not in low and "labels" not in low and "data/tl" not in low


def test_speech_and_caption_flags():
    assert not VIDEOS["ac-03-lacemaking"]["has_speech"]
    assert not VIDEOS["ac-09-origami"]["has_speech"]
    for vid in ("sp-01-jane-goodall", "sp-07-noam-chomsky"):
        assert VIDEOS[vid]["has_captions"] is False
        assert VIDEOS[vid]["note"] == NOTE
        assert VIDEOS[vid]["indexes"]["B3"] is None
    for vid in ("ac-03-lacemaking", "ac-09-origami", "mx-02-motion-capture", "mx-09-fantasy-art"):
        assert VIDEOS[vid]["has_captions"] and VIDEOS[vid]["note"] is None


def test_questions_and_indexes():
    for entry in VIDEOS.values():
        assert len(entry["example_questions"]) == 5
        assert all(q.strip() and not q.rstrip().endswith(")") for q in entry["example_questions"])
        for mod, item in entry["indexes"].items():
            if item is not None:
                assert (ROOT / item["path"]).is_dir(), (entry["id"], mod)
        assert entry["dataset"] == "team" and entry["split"] == "dev"


def test_playback_files():
    for entry in VIDEOS.values():
        path = ROOT / entry["playback_path"]
        assert path.is_file(), path
        assert entry["playback_sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()


def test_all_videos_are_manifest_dev():
    records = json.loads((ROOT / "data/tl/manifest.json").read_text(encoding="utf-8"))["records"]
    splits = {row["video_id"]: row["split"] for row in records}
    assert {splits[vid] for vid in VIDEOS} == {"dev"}


def test_extra_videos():
    for vid in EXTRA:
        entry = VIDEOS[vid]
        assert entry["has_frames"] and entry["has_captions"]
        assert entry["note"].startswith("Added for the demo.")
        for item in entry["indexes"].values():
            assert item["path"].startswith("index/demo-extra/"), (vid, item["path"])
    for vid in ORIGINAL:
        for item in VIDEOS[vid]["indexes"].values():
            assert item is None or not item["path"].startswith("index/demo-extra/")


def test_fits():
    for key in ("mean", "scale"):
        assert isinstance(FITS["speech_fit"][key], float)
    assert isinstance(FITS["logit_scale"], float) and isinstance(FITS["logit_bias"], float)
    assert FITS["encoders"]["siglip"]


def test_no_held_out_videos():
    section = (ROOT / "plans/team-video-labeling.md").read_text(encoding="utf-8")
    section = section.split("## 2. Held-out final evaluation videos", 1)[1].split("\n## ", 1)[0]
    names = re.findall(r"^\|\s*`([^`|]+\.(?:webm|ogv|mp4|mkv))`", section, flags=re.M)
    assert len(names) == 6
    blob = json.dumps(CATALOG)
    for name in names:
        assert Path(name).stem not in blob


def test_questions_not_dev_queries():
    path = ROOT / "data/tl/queries_dev.jsonl"
    dev = {json.loads(line)["query"].strip().lower() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()}
    for entry in VIDEOS.values():
        for q in entry["example_questions"]:
            assert q.strip().lower() not in dev, q
