import copy
import importlib.util
import json
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "ui-contract"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.dto_models import SearchRequest, SearchResponse  # noqa: E402


def _load(name):
    spec = importlib.util.spec_from_file_location(name, CONTRACT / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


validate_mocks = _load("validate_mocks")
build_contract = _load("build_contract")

MOCK_FILES = sorted(p.name for p in (CONTRACT / "mock").glob("*.json"))


@pytest.mark.parametrize("name", MOCK_FILES)
def test_mock_validates(name):
    assert name in validate_mocks.MOCK_MODELS
    assert validate_mocks.validate_mock(name) is None


def test_every_mapped_mock_exists_and_none_unmapped():
    assert set(validate_mocks.MOCK_MODELS) == set(MOCK_FILES)
    assert validate_mocks.unmapped_mocks() == []


def test_openapi_refs_resolve():
    assert validate_mocks.check_openapi() == []


def test_openapi_is_regenerated_identically(tmp_path):
    out = tmp_path / "openapi.json"
    assert build_contract.main(["x", str(out)]) == 0
    assert out.read_bytes() == (CONTRACT / "openapi.json").read_bytes()


def test_openapi_paths_and_version():
    doc = json.loads((CONTRACT / "openapi.json").read_text(encoding="utf-8"))
    assert doc["openapi"] == "3.1.0"
    assert set(doc["paths"]) == {
        "/api/health", "/api/videos", "/api/variants", "/api/search", "/api/media/{video_id}",
        "/api/frames/{video_id}/{frame_id}", "/api/uploads", "/api/uploads/{job_id}",
    }
    assert set(doc["paths"]["/api/search"]["post"]["responses"]) == {"200", "400", "404", "422", "500", "503"}


def _good():
    return json.loads((CONTRACT / "mock" / "search-speech-strong.json").read_text(encoding="utf-8"))


def test_good_response_accepted():
    SearchResponse.model_validate(_good())


def test_rejects_non_contiguous_ranks():
    data = _good()
    data["results"][1]["rank"] = 3
    with pytest.raises(ValidationError):
        SearchResponse.model_validate(data)


def test_rejects_end_not_after_start():
    data = _good()
    r = data["results"][0]
    r["end_s"] = r["start_s"]
    r["duration_s"] = 0.0
    with pytest.raises(ValidationError):
        SearchResponse.model_validate(data)


def test_rejects_inconsistent_duration():
    data = _good()
    data["results"][0]["duration_s"] += 0.5
    with pytest.raises(ValidationError):
        SearchResponse.model_validate(data)


@pytest.mark.parametrize("value", [float("nan"), float("inf")])
def test_rejects_non_finite(value):
    data = _good()
    data["took_ms"] = value
    with pytest.raises(ValidationError):
        SearchResponse.model_validate(data)
    data = _good()
    data["results"][0]["diagnostics"]["standardized_score"] = value
    with pytest.raises(ValidationError):
        SearchResponse.model_validate(data)


def test_rejects_relative_strength_out_of_range():
    data = copy.deepcopy(_good())
    data["results"][0]["relative_strength"] = 1.5
    with pytest.raises(ValidationError):
        SearchResponse.model_validate(data)


def test_rejects_bad_bounds_length():
    data = _good()
    data["results"][0]["diagnostics"]["evidence_bounds_s"] = [1.0, 2.0, 3.0]
    with pytest.raises(ValidationError):
        SearchResponse.model_validate(data)


def test_search_request_query_rules():
    assert SearchRequest(video_id="demo-bread", query="  hello  ").query == "hello"
    for bad in ["", "   \t\n", "x" * 501]:
        with pytest.raises(ValidationError):
            SearchRequest(video_id="demo-bread", query=bad)
    SearchRequest(video_id="demo-bread", query="x" * 500)


FORBIDDEN = ["queries_", "labels", "data/tl", "index/", "C:\\", "D:\\"]


@pytest.mark.parametrize("name", MOCK_FILES)
def test_mock_has_no_path_leakage(name):
    text = (CONTRACT / "mock" / name).read_text(encoding="utf-8")
    for needle in FORBIDDEN:
        assert needle not in text, f"{needle!r} found in {name}"
