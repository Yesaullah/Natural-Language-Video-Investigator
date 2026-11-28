from contextlib import closing
import json
import math
import sqlite3

import numpy as np
import pytest

from scripts.make_stub_index import SYNTHETIC_DIM, build_stub_index_video, make_stub_indexes
from vi.eval.run_eval import main
from vi.search.caption_index import load_caption_index
from vi.search.caption_search import CaptionSearch
from vi.search.windows import project_passages


QUERY = "sands down the smooth wooden edges"
SANDING = "The craftsman sands down the smooth wooden edges."


@pytest.fixture
def indexes(tmp_path):
    return make_stub_indexes(tmp_path / "indexes")


def test_controlled_caption_scores_and_retrieval(indexes):
    spoken, visual = indexes
    assert len(load_caption_index(spoken, spoken.name).captions) == 5
    index = load_caption_index(visual, visual.name)
    assert [(unit.start_s, unit.end_s) for unit in index.captions] == [(0, 5), (4, 11), (10, 18)]
    assert not index.embeddings.flags.writeable

    query_vector = index.embeddings[2].astype(np.float64) * 5
    search = CaptionSearch(index, lambda _: query_vector)
    scores = search.score(QUERY)
    # The fixture texts contain only plain words and terminal punctuation.
    documents = [unit.text.lower().rstrip(".").split() for unit in index.captions]
    average_length = sum(map(len, documents)) / len(documents)
    expected_bm25 = []
    for document in documents:
        saturation = 1.5 * (0.25 + 0.75 * len(document) / average_length)
        score = 0
        for word in QUERY.split():
            frequency = document.count(word)
            document_frequency = sum(word in other for other in documents)
            idf = math.log1p((len(documents) - document_frequency + 0.5) / (document_frequency + 0.5))
            score += idf * frequency / (frequency + saturation)
        expected_bm25.append(score)
    assert scores.bm25 == pytest.approx(expected_bm25)
    expected_cosine = [
        float(np.dot(row, query_vector) / (np.linalg.norm(row) * np.linalg.norm(query_vector)))
        for row in index.embeddings.astype(np.float64)
    ]
    assert scores.cosine == pytest.approx(expected_cosine)
    assert scores.cosine[2] == pytest.approx(1)
    assert scores.lexical_term_count == 6
    assert scores.combined == pytest.approx(0.5 * np.array(expected_bm25) / 6 + 0.5 * np.array(expected_cosine))

    bins = project_passages(index.captions, scores.combined, index.video.duration_s)
    assert scores.combined[1] < scores.combined[2]
    assert bins[9] == scores.combined[1]
    assert bins[10] == scores.combined[2]  # Both rows are active in [10, 11).
    assert bins[11] == scores.combined[2]
    assert bins[18] == -np.inf
    result = search.search(QUERY)
    top = result.results[0]
    assert result.route == "caption" and not result.abstained
    assert (top.start_s, top.end_s) == (10, 18)
    assert top.evidence.captions == [SANDING]
    assert top.path_scores == {
        "caption": scores.combined[2], "bm25": scores.bm25[2], "cosine": scores.cosine[2],
    }
    assert result.confidence == pytest.approx(1 / (1 + math.exp(-top.score)))

    punctuation = search.score("!?")
    assert punctuation.lexical_term_count == 0
    np.testing.assert_array_equal(punctuation.bm25, np.zeros(3))
    np.testing.assert_array_equal(punctuation.combined, 0.5 * scores.cosine)
    with pytest.raises(ValueError, match="non-whitespace"):
        search.search(" ")


def test_projection_ties_gaps_and_fractional_boundaries(tmp_path):
    rows = [
        (0, 3.99, 4.25, "Last."),
        (1, 0.25, 1.0, "First."),
        (2, 0.75, 1.5, "Second."),
        (3, 0.5, 1.0, "Outscored."),
    ]
    build_stub_index_video(tmp_path, "fractional", 4.25, [], [], rows, 0)
    vectors = np.eye(SYNTHETIC_DIM, dtype=np.float32)[[0, 0, 0, 1]]
    np.save(tmp_path / "captions.npy", vectors)
    index = load_caption_index(tmp_path, "fractional")
    search = CaptionSearch(index, lambda _: vectors[0])
    scores = search.score("!?")
    bins = project_passages(index.captions, scores.combined, index.video.duration_s)
    np.testing.assert_array_equal(bins, [0.5, 0.5, -np.inf, 0.5, 0.5])
    windows = search.search("!?").results
    assert [(w.start_s, w.end_s) for w in windows] == [(0, 2), (3, 4.25)]
    assert [w.evidence.captions for w in windows] == [["First.", "Second."], ["Last."]]
    # Integer ends are excluded from the next bin, even when other rows are active.
    np.testing.assert_array_equal(
        project_passages(index.captions[1:2], np.array([-0.5]), 4.25),
        [-0.5, -np.inf, -np.inf, -np.inf, -np.inf],
    )


def test_empty_caption_index(tmp_path):
    build_stub_index_video(tmp_path, "empty", 0.75, [], [], [], 0)
    index = load_caption_index(tmp_path, "empty")
    assert index.embeddings.shape == (0, SYNTHETIC_DIM)

    def encode(_):
        pytest.fail("Empty caption indexes should skip query encoding")

    result = CaptionSearch(index, encode).search("q")
    assert result.route == "caption" and result.abstained
    assert not result.results and result.confidence == 0


def test_components_match_the_seed_when_growth_reaches_a_higher_peak(tmp_path):
    rows = [(i, i, i + 1, f"Caption {i}.") for i in range(4)]
    build_stub_index_video(tmp_path, "peaks", 4, [], [], rows, 0)
    vectors = np.zeros((4, SYNTHETIC_DIM), dtype=np.float32)
    vectors[:, 0] = [0.62, 0.8, 0.64, 1]
    vectors[:, 1] = np.sqrt(1 - vectors[:, 0] ** 2)
    np.save(tmp_path / "captions.npy", vectors)
    search = CaptionSearch(load_caption_index(tmp_path, "peaks"), lambda _: vectors[3])
    top, grown = search.search("!?").results
    assert (top.start_s, top.end_s) == (3, 4)
    assert (grown.start_s, grown.end_s) == (0, 4)
    assert grown.evidence.captions == [row[3] for row in rows]
    assert grown.path_scores["caption"] == grown.score == pytest.approx(0.4)
    assert grown.path_scores["cosine"] == pytest.approx(0.8)


@pytest.mark.parametrize("statement,message", [
    ("DROP TABLE caption_units", "caption_units"),
    ("UPDATE caption_units SET unit_id = 9 WHERE unit_id = 2", "contiguous"),
    ("UPDATE caption_units SET text = '   ' WHERE unit_id = 2", "usable text"),
    ("UPDATE caption_units SET text = x'6162' WHERE unit_id = 2", "usable text"),
    ("UPDATE caption_units SET start_s = 'bad' WHERE unit_id = 2", "timestamps"),
    ("UPDATE caption_units SET start_s = -1 WHERE unit_id = 2", "non-negative"),
    ("UPDATE caption_units SET start_s = end_s WHERE unit_id = 2", "strictly less"),
    ("UPDATE caption_units SET end_s = 21 WHERE unit_id = 2", "exceeds video duration"),
    ("UPDATE caption_units SET end_s = 1e999 WHERE unit_id = 2", "finite"),
    ("UPDATE video SET video_id = 'other'", "identity"),
    ("UPDATE video SET dataset = 'other'", "identity"),
])
def test_invalid_caption_rows(indexes, statement, message):
    _, visual = indexes
    with closing(sqlite3.connect(visual / "index.sqlite")) as conn, conn:
        conn.execute(statement)
    with pytest.raises(ValueError, match=message):
        load_caption_index(visual, visual.name)


@pytest.mark.parametrize("field,value,message", [
    ("video_id", "other", "identity"),
    ("synthetic", False, "mode"),
    ("synthetic_dimension", True, "dimension"),
    ("models", {}, "encoder provenance"),
    ("revisions", {"caption": "some-revision"}, "text_embed"),
    ("config_hash", "", "config provenance"),
])
def test_invalid_caption_metadata(indexes, field, value, message):
    _, visual = indexes
    path = visual / "meta.json"
    metadata = json.loads(path.read_bytes())
    metadata[field] = value
    path.write_text(json.dumps(metadata), encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        load_caption_index(visual, visual.name)


@pytest.mark.parametrize("issue", ["count", "dimension", "dtype", "nonfinite", "norm", "pickle", "archive"])
def test_invalid_caption_vectors(indexes, issue):
    _, visual = indexes
    path = visual / "captions.npy"
    vectors = np.load(path, allow_pickle=False)
    if issue == "count":
        vectors = vectors[:0]
    elif issue == "dimension":
        vectors = vectors[:, :-1]
    elif issue == "dtype":
        vectors = vectors.astype(np.float64)
    elif issue == "nonfinite":
        vectors[0, 0] = np.nan
    elif issue == "norm":
        vectors[0] = 0
    elif issue == "pickle":
        vectors = vectors.astype(object)
    if issue == "archive":
        with path.open("wb") as stream:
            np.savez(stream, vectors)
    else:
        np.save(path, vectors)
    with pytest.raises(ValueError, match="Invalid caption index"):
        load_caption_index(visual, visual.name)


def test_b3_cli_parity_and_failed_rerun(indexes, tmp_path):
    output = tmp_path / "reports"
    args = [
        "--split", "dev", "--index-root", str(indexes[0].parent), "--output-dir", str(output),
        "--n-trials", "8", "--n-bootstrap", "16",
    ]

    def run(systems):
        main([*args, "--mode", "synthetic", "--systems", systems])
        return json.loads((output / f"dev_{systems}.json").read_bytes())

    standalone = run("B3")
    paired = run("B0,B3")
    combined = run("B0,B1,B2,B3")
    for directory in indexes:
        (directory / "transcript.npy").unlink()
        (directory / "frames.npy").unlink()
        for jpeg in (directory / "frames").glob("*.jpg"):
            jpeg.unlink()
    assert run("B3")["predictions"] == standalone["predictions"]
    assert len(standalone["query_keys"]) == 9
    assert standalone["settings"]["lexical_weight"] == standalone["settings"]["dense_weight"] == 0.5
    for index_report in standalone["indexes"].values():
        assert index_report["query_encoder"]["algorithm"] == "SHAKE-256"
        assert set(index_report["artifact_sha256"]) == {"index.sqlite", "captions.npy", "meta.json"}
    for report in (paired, combined):
        assert report["query_keys"] == standalone["query_keys"]
        for system_report in report["system_reports"].values():
            assert system_report["query_keys"] == report["query_keys"]
        b3 = report["system_reports"]["B3"]
        assert b3["predictions"] == standalone["predictions"]
        assert b3["indexes"] == standalone["indexes"]
        assert b3["settings"] == standalone["settings"]
        assert report["temporal_comparison"]["query_keys"] == [
            ["stub-spoken", "syn-dev-003"], ["stub-visual", "syn-dev-007"],
        ]
    assert paired["temporal_comparison"] == combined["temporal_comparison"]
    assert combined["spoken_comparison"]["query_count"] == 1
    assert combined["visual_comparison"]["query_count"] == 2

    path = output / "dev_B3.json"
    previous = path.read_bytes()
    (indexes[1] / "captions.npy").unlink()
    with pytest.raises(FileNotFoundError, match="captions.npy"):
        run("B3")
    assert path.read_bytes() == previous
    with pytest.raises(ValueError, match="Real B3 requires --visual-config and --visual-fit-dir"):
        main([*args, "--mode", "real", "--systems", "B0,B3"])
