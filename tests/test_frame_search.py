import json
from contextlib import closing
from pathlib import Path
import sqlite3

import numpy as np
from PIL import Image
import pytest

from scripts.make_stub_index import SYNTHETIC_DIM, build_stub_index_video, make_stub_indexes
from vi.eval.run_eval import main
from vi.search.frame_index import load_frame_index
from vi.search.frame_search import FrameSearch


@pytest.fixture
def indexes(tmp_path):
    return make_stub_indexes(tmp_path / "indexes")


def test_fixture_rows_and_controlled_8_second_prediction(indexes):
    spoken, visual = indexes
    # B2 requires neither transcript nor caption artifacts.
    (spoken / "transcript.npy").unlink()
    (visual / "captions.npy").unlink()
    assert [f.t_s for f in load_frame_index(spoken, spoken.name).frames] == [0, 5, 10, 15, 20, 25]
    index = load_frame_index(visual, visual.name)
    assert [(f.frame_id, f.t_s) for f in index.frames] == list(enumerate((0, 4, 8, 12, 16)))
    assert not index.embeddings.flags.writeable

    search = FrameSearch(index, encoder=lambda _: index.embeddings[2] * 5)
    result = search.search("controlled query")
    top = result.results[0]
    assert (top.start_s, top.end_s) == (8, 9)
    assert top.start_s <= index.frames[2].t_s < top.end_s
    jpeg = visual / "frames/f0008.jpg"
    assert top.evidence.frames == [jpeg.as_posix()]
    with Image.open(jpeg) as image:
        assert image.format == "JPEG"
        image.verify()
    assert result.route == "frame" and not result.abstained
    assert result.confidence == top.score == top.path_scores["frame"]
    assert result.confidence == pytest.approx(1 / (1 + np.exp(-1)))
    assert {w.start_s for w in result.results} == {0, 4, 8, 12, 16}


def test_projection_max_ties_and_fractional_duration(tmp_path):
    directory = tmp_path / "projection"
    timestamps = [3.24, 0.1, 0.4, 0.8, 1.4]
    rows = [(i, t, f"frames/{i}.jpg", (0, 0, 0)) for i, t in enumerate(timestamps)]
    build_stub_index_video(directory, directory.name, 3.25, [], rows, [], 0)
    vectors = np.eye(SYNTHETIC_DIM, dtype=np.float32)[[0, 1, 0, 0, 0]]
    np.save(directory / "frames.npy", vectors)
    result = FrameSearch(load_frame_index(directory, directory.name), lambda _: vectors[0]).search("q")
    assert [(w.start_s, w.end_s) for w in result.results] == [(0, 2), (3, 3.25)]
    assert [Path(w.evidence.frames[0]).name for w in result.results] == ["2.jpg", "0.jpg"]


@pytest.mark.parametrize("anchor,duration,expected", [
    (0.25, 12.5, (0, 8)),
    (11.75, 12.5, (4.5, 12.5)),
    (3.25, 6.5, (0, 6.5)),
])
def test_fixed_playback_replaces_only_rank_one_with_bounds_containing_the_frame(tmp_path, anchor, duration, expected):
    other_time = 4.25 if anchor < 3 else 0.0
    rows = [(0, anchor, "frames/anchor.jpg", (0, 0, 0)), (1, other_time, "frames/other.jpg", (0, 0, 0))]
    build_stub_index_video(tmp_path, "playback", duration, [], rows, [], 0)
    vectors = np.eye(SYNTHETIC_DIM, dtype=np.float32)[:2]
    np.save(tmp_path / "frames.npy", vectors)
    search = FrameSearch(load_frame_index(tmp_path, "playback"), lambda _: vectors[0])
    default = search.search("q")
    assert default.model_dump(exclude={"timings_ms"}) == search.search(
        "q", playback="classical",
    ).model_dump(exclude={"timings_ms"})

    fixed = search.search("q", playback="fixed-8s")
    assert len(default.results) == len(fixed.results) == 2
    assert expected[0] <= anchor < expected[1] <= duration
    assert fixed.results[0].model_dump() == {
        **default.results[0].model_dump(), "start_s": expected[0], "end_s": expected[1],
    }
    assert fixed.results[1:] == default.results[1:]
    assert fixed.confidence == default.confidence


def test_fixed_playback_uses_fractional_evidence_timestamp(tmp_path):
    rows = [(0, 4.25, "frames/anchor.jpg", (0, 0, 0))]
    build_stub_index_video(tmp_path, "playback", 15, [], rows, [], 0)
    search = FrameSearch(load_frame_index(tmp_path, "playback"))
    top = search.search("q", playback="fixed-8s").results[0]
    assert (top.start_s, top.end_s) == (0.25, 8.25)


def test_empty_frames(tmp_path):
    build_stub_index_video(tmp_path, "empty", 0.75, [], [], [], 0)

    def encode(_):
        pytest.fail("Empty frame indexes should skip query encoding")

    search = FrameSearch(load_frame_index(tmp_path, "empty"), encode)
    for policy in ("classical", "fixed-8s"):
        result = search.search("q", playback=policy)
        assert result.abstained and not result.results and result.confidence == 0


@pytest.mark.parametrize("statement,message", [
    ("UPDATE frames SET frame_id = 9 WHERE frame_id = 2", "contiguous"),
    ("UPDATE frames SET t_s = 20 WHERE frame_id = 2", "precede video end"),
    ("UPDATE frames SET jpg_path = '../outside.jpg' WHERE frame_id = 2", "inside the index"),
    ("UPDATE frames SET jpg_path = 'frames/missing.jpg' WHERE frame_id = 2", "JPEG evidence"),
    ("UPDATE video SET video_id = 'other'", "identity"),
])
def test_invalid_frame_rows(indexes, statement, message):
    _, visual = indexes
    with closing(sqlite3.connect(visual / "index.sqlite")) as conn, conn:
        conn.execute(statement)
    with pytest.raises(ValueError, match=message):
        load_frame_index(visual, visual.name)


@pytest.mark.parametrize("issue", ["count", "dimension", "nonfinite", "norm", "pickle", "missing"])
def test_invalid_frame_vectors(indexes, issue):
    _, visual = indexes
    artifact = visual / "frames.npy"
    vectors = np.load(artifact, allow_pickle=False)
    if issue == "missing":
        artifact.unlink()
        with pytest.raises(FileNotFoundError, match="frames.npy"):
            load_frame_index(visual, visual.name)
        return
    if issue == "count":
        vectors = vectors[:-1]
    elif issue == "dimension":
        vectors = vectors[:, :-1]
    elif issue == "nonfinite":
        vectors[0, 0] = np.nan
    elif issue == "norm":
        vectors[0] = 0
    else:
        vectors = vectors.astype(object)
    np.save(artifact, vectors)
    with pytest.raises(ValueError, match="Invalid frame index"):
        load_frame_index(visual, visual.name)


def test_b2_cli_parity_and_failed_rerun(indexes, tmp_path):
    output = tmp_path / "reports"
    args = [
        "--split", "dev", "--index-root", str(indexes[0].parent), "--output-dir", str(output),
        "--n-trials", "8", "--n-bootstrap", "16",
    ]

    def run(systems):
        main([*args, "--systems", systems])
        return json.loads((output / f"dev_{systems}.json").read_bytes())

    standalone = run("B2")
    paired = run("B0,B2")
    combined = run("B0,B1,B2")
    assert len(standalone["query_keys"]) == 9
    for index_report in standalone["indexes"].values():
        encoder = index_report["query_encoder"]
        assert encoder["algorithm"] == "SHAKE-256"
        assert encoder["model"] == "synthetic-sha256"
    for report in (paired, combined):
        assert report["query_keys"] == standalone["query_keys"]
        for system_report in report["system_reports"].values():
            assert system_report["query_keys"] == report["query_keys"]
        b2_report = report["system_reports"]["B2"]
        assert b2_report["indexes"] == standalone["indexes"]
        assert b2_report["predictions"] == standalone["predictions"]
        assert report["visual_comparison"]["query_count"] == 2
        assert report["visual_comparison"]["resampling_video_count"] == 2
    assert paired["visual_comparison"] == combined["visual_comparison"]
    assert combined["spoken_comparison"]["query_count"] == 1
    b1_encoder = combined["system_reports"]["B1"]["settings"]["query_encoder"]
    assert b1_encoder["model"] == "synthetic-sha256"
    assert "algorithm" not in b1_encoder

    previous = (output / "dev_B2.json").read_bytes()
    main([*args, "--systems", "B2", "--b2-playback", "fixed-8s"])
    fixed_path = output / "dev_B2_playback-fixed-8s.json"
    fixed = json.loads(fixed_path.read_bytes())
    assert fixed["settings"]["playback"]["policy"] == "fixed-8s"
    assert fixed["settings"]["playback"]["width_s"] == 8
    assert fixed["query_keys"] == standalone["query_keys"]
    assert fixed["predictions"] != standalone["predictions"]
    assert (output / "dev_B2.json").read_bytes() == previous
    fixed_before = fixed_path.read_bytes()
    main([*args, "--systems", "B2", "--b2-playback", "classical"])
    assert json.loads((output / "dev_B2.json").read_bytes())["predictions"] == standalone["predictions"]
    assert fixed_path.read_bytes() == fixed_before
    previous = (output / "dev_B2.json").read_bytes()
    (indexes[1] / "frames.npy").unlink()
    with pytest.raises(FileNotFoundError, match="frames.npy"):
        run("B2")
    assert (output / "dev_B2.json").read_bytes() == previous
    with pytest.raises(ValueError, match="Real B2 requires --visual-config and --visual-fit-dir"):
        main([*args, "--mode", "real", "--systems", "B0,B2"])
