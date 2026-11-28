"""Team development subset, real readers, and visual transfer CLI contracts."""

from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import shutil
import subprocess
from types import SimpleNamespace

import numpy as np
from PIL import Image
import pytest

from scripts.charades_indexes import LOADERS, build_video, decode_frames, default_configs
from vi.eval import visual_eval
from vi.eval.run_eval import main
from vi.manifest import CATEGORY_ORDER, split_team_videos
from vi.schema import QueryLabel, TeamVideoRecord, VideoMetadata
from vi.search.settings import FIXTURE_SETTINGS


def write_json(path, payload):
    path.write_text(json.dumps(payload), encoding="utf-8")
    return sha256(path.read_bytes()).hexdigest()


@pytest.mark.parametrize(("suffix", "codec"), [("ogv", "libtheora"), ("webm", "libvpx")])
def test_real_sampler_with_ogv_and_webm(tmp_path, suffix, codec):
    if not shutil.which("ffmpeg"):
        pytest.skip("FFmpeg is unavailable")
    media = tmp_path / f"isolated.{suffix}"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=64x64:r=10:d=2",
                    "-c:v", codec, "-threads", "1", str(media)], check=True)
    rows = decode_frames(media, tmp_path / "decode", 2, default_configs()["B2"].indexing["decode"])
    assert [t for t, _ in rows] == pytest.approx([0, 0.5, 1, 1.5])


def test_transfer_cli_uses_only_selected_dev_and_preserves_reports(tmp_path, monkeypatch):
    monkeypatch.setattr("scripts.charades_indexes.version", lambda _: "fixture")
    monkeypatch.setattr("scripts.charades_indexes.peak_memory", lambda _: {})
    roster = [TeamVideoRecord(video_id=f"fixture-{i}-{j}", category=category,
                              source=f"https://example.invalid/{i}/{j}", licence="CC0")
              for i, category in enumerate(CATEGORY_ORDER) for j in range(10)]
    manifest = split_team_videos(roster)
    dev, missing, unrelated = [r.video_id for r in manifest.records if r.split == "dev"][:3]
    other_splits = [next(r.video_id for r in manifest.records if r.split == split) for split in ("cal", "test")]
    manifest_path = tmp_path / "manifest.json"
    manifest_hash = write_json(manifest_path, manifest.model_dump())
    source = tmp_path / "fixture.ogv"
    source.write_bytes(b"isolated media identity")
    video = VideoMetadata(video_id=dev, path=str(source), duration_s=10,
                          sha256=sha256(source.read_bytes()).hexdigest(), dataset="team", split="dev")
    configs = default_configs(frame_device="cuda")
    selection = tmp_path / "selection.json"
    write_json(selection, {"manifest_sha256": manifest_hash, "video_ids": [dev, missing],
                           "videos": {vid: {"video": video.model_copy(update={"video_id": vid}).model_dump()}
                                      for vid in (dev, missing)},
                           "configs": {s: {"config_hash": c.config_hash} for s, c in configs.items()}})
    label_path = tmp_path / "fixture.jsonl"
    queries = [QueryLabel(video_id=vid, qid="fixture-query", query="an isolated query", answerable=True,
                          gold_windows=[(0, 1)], qtype="visual") for vid in (dev, unrelated, unrelated)]
    label_path.write_text("\n".join(q.model_dump_json() for q in queries), encoding="utf-8")
    output = tmp_path / "results"
    fits = tmp_path / "fits"
    fits.mkdir()
    indexes = tmp_path / "indexes"
    jpeg = BytesIO()
    Image.new("RGB", (8, 8)).save(jpeg, format="JPEG")
    scale, bias = 2.0, -1.0

    def vector(config):
        values = np.zeros(config.dimension, dtype=np.float32)
        values[0] = 1
        return values

    def pixels(_, config_data):
        config = configs[config_data["system"]]
        if config.system == "B2":
            return {"rows": [(0, 0.2, "frames/00000.jpg")], "jpegs": [jpeg.getvalue()],
                    "vectors": vector(config)[None], "logit_scale": scale, "logit_bias": bias,
                    "parity": {}, "timings_s": {}}
        return {"captions": [{"start_s": 0., "end_s": 3., "text": "an isolated caption",
                              "sample_times_s": [0.2]}], "timings_s": {}}

    def encoder(config):
        frame = config.system == "B2"
        role = "siglip" if frame else "text_embed"
        return {"model": config.models[role], "revision": config.revisions[role], "dimension": config.dimension,
                "query_prompt": None if frame else "query", "synthetic": False,
                "device": "cpu", "precision": "float32"}

    def encode(config, texts):
        assert texts == ["an isolated query"]
        return {texts[0]: vector(config)}, encoder(config), SimpleNamespace(scale=scale, bias=bias), 0.0

    monkeypatch.setattr(visual_eval, "query_vectors", encode)
    reference = tmp_path / "reference.json"
    system_reports = {}
    fit_paths = {}
    for system, config in configs.items():
        parent = indexes / dev
        directory = config.directory(parent, video)
        embedder = SimpleNamespace(corpus=lambda texts: vector(config)[None])

        def interrupted_publish(*args):
            raise OSError("interrupted publication")

        with monkeypatch.context() as publishing:
            publishing.setattr(Path, "rename", interrupted_publish)
            with pytest.raises(OSError, match="interrupted publication"):
                build_video(video, config, parent, remote=pixels, embedder=embedder)
        assert not directory.exists()
        assert not list(directory.parent.glob(".building-*"))
        build_video(video, config, parent, remote=pixels, embedder=embedder)
        build_video(video, config, parent, remote=interrupted_publish)

        matrix = directory / ("frames.npy" if system == "B2" else "captions.npy")
        saved_matrix = matrix.read_bytes()
        np.save(matrix, np.roll(vector(config), 1)[None], allow_pickle=False)
        with pytest.raises(ValueError, match="content SHA-256"):
            build_video(video, config, parent, remote=interrupted_publish)
        matrix.write_bytes(saved_matrix)

        for wrong in ({"split": "test"}, {"dataset": "charades-sta"}, {"sha256": "a" * 64}):
            expected = video.model_copy(update=wrong)
            with pytest.raises(ValueError, match="media or split provenance"):
                LOADERS[system](directory, dev, config=config, expected=expected)
        config_path = tmp_path / f"{system}.json"
        write_json(config_path, config.model_dump())
        population = {"config": config.model_dump(), "manifest_sha256": "source",
                      "index_artifacts_sha256": "source-indexes", "label_sha256": "source-labels",
                      "query_keys_sha256": "source-keys", "video_ids": ["source-id"],
                      "query_encoder": {**encoder(config), "query_cache_sha256": "source-cache"},
                      "fit_weighting": "equal_covered_bins_population_sd",
                      "scoring": {"logit_scale": scale, "logit_bias": bias} if system == "B2"
                      else FIXTURE_SETTINGS.scoring_identity()}
        fit = {"population": population, "standardization": {"mean": 0.1, "sd": 0.2, "covered_bins": 31},
               "fit_s": 0.1}
        path = visual_eval.fit_path(fits, system, population)
        fit_paths[system] = path
        system_reports[system] = {"fit": {**fit, "fit_sha256": write_json(path, fit)}}
    ref = {"dataset": "charades-sta", "split": "dev", "synthetic": False, "system_reports": system_reports}
    monkeypatch.setattr(visual_eval, "CHARADES_REFERENCE_SHA256", write_json(reference, ref))
    common = ["--mode", "real", "--manifest", str(manifest_path), "--label-file", str(label_path),
              "--index-root", str(indexes), "--visual-fit-dir", str(fits),
              "--visual-input-selection", str(selection), "--visual-transfer-reference", str(reference),
              "--visual-query-cache", str(tmp_path / "query-cache"), "--output-dir", str(output),
              "--video-id", dev, "--n-bootstrap", "8"]
    b2 = ["--visual-config", str(tmp_path / "B2.json")]
    b3 = ["--visual-config", str(tmp_path / "B3.json")]
    fixed = ["--b2-playback", "fixed-8s"]
    for systems, extra in [("B2", b2), ("B2", b2 + fixed), ("B3", b3), ("B2,B3", b2 + b3 + fixed)]:
        main([*common, "--systems", systems, *extra])
    reports = output / "team"
    if os.name == "nt":
        reports = Path("\\\\?\\" + str(reports))
    standalone = {system: json.loads(next(reports.glob(pattern)).read_bytes())
                  for system, pattern in {"B2": "dev_B2_*fixed-8s*.json", "B3": "dev_B3_*.json"}.items()}
    combined = json.loads(next(reports.glob("dev_B2,B3_*.json")).read_bytes())
    classical = json.loads(next(p for p in reports.glob("dev_B2_*.json") if "fixed-8s" not in p.name).read_bytes())
    assert combined["query_keys"] == [[dev, "fixture-query"]]
    for system in configs:
        report = standalone[system]
        assert report["fit"]["standardization"] == system_reports[system]["fit"]["standardization"]
        assert report["fit"]["population"]["label_sha256"] == "source-labels"
        target = report["fit"]["target_evaluation_population"]
        assert target["label_sha256"] == sha256(label_path.read_bytes()).hexdigest()
        assert target["query_encoder"]["query_cache_sha256"] != "source-cache"
        assert report["predictions"] == combined["system_reports"][system]["predictions"]
    assert classical["predictions"] != standalone["B2"]["predictions"]
    assert len(list((tmp_path / "query-cache").glob("*.json"))) == 2

    before = {p: p.read_bytes() for p in reports.glob("*.json")}
    for vid, error in [(dev, "Duplicate"), ("unknown", "Unknown"), (missing, "not represented"),
                       *((vid, "outside dev split") for vid in other_splits)]:
        with pytest.raises(ValueError, match=error):
            main([*common, "--systems", "B2", *b2, "--video-id", vid])
    fit_paths["B2"].write_bytes(fit_paths["B3"].read_bytes())
    with pytest.raises(ValueError, match="does not match the verified reference"):
        main([*common, "--systems", "B2,B3", *b2, *b3, *fixed])
    assert {p: p.read_bytes() for p in reports.glob("*.json")} == before

    source_fit = ref["system_reports"]["B3"]["fit"]["population"]
    for key, bad in [("scoring", {}), ("query_encoder", {}), ("config", {})]:
        with pytest.raises(ValueError, match="compatibility mismatch"):
            visual_eval.transferred_fit(fit_paths["B3"], "B3", {}, {**source_fit, key: bad}, ref)
