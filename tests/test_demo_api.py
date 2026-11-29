"""API tests: a stub engine, the real catalog and its real (read-only) B2 frame tables."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.dto_models import Health, SearchRequest, SearchResponse, VideoInfo
from app.media import FrameStore
from app.server import create_app
from tests.asgi_client import ASGIClient
from tests.test_demo_dto import (assert_clean, engine_result, frame_audit, transcript_audit, window)

ROOT = Path(__file__).resolve().parent.parent
CATALOG = json.loads((ROOT / "app" / "catalog.json").read_bytes())
IDS = [v["id"] for v in CATALOG["videos"]]
SPEECH_ID = next(v["id"] for v in CATALOG["videos"] if v["has_speech"])
NOSPEECH_ID = next(v["id"] for v in CATALOG["videos"] if not v["has_speech"])


class StubEngine:
    def __init__(self, state="ready"):
        self.state = state
        self.steps = [{"name": "Loading text model", "done": True}, {"name": "Opening videos", "done": False}]
        self.error = "RuntimeError: C:\\secret\\path failed" if state == "error" else None
        self.calls = []

    def search(self, video_id, query, variant_key=None):
        self.calls.append((video_id, query, variant_key))
        entry = next(v for v in CATALOG["videos"] if v["id"] == video_id)
        if "boom" in query:
            raise RuntimeError("C:\\secret\\trace failed")
        if "nothing" in query:
            return engine_result(entry, [], [], "empty", "spoken", variant=variant_key or "candidate")
        if not entry["has_speech"]:
            return engine_result(entry, [window(4, 12, 1.2, captions=["Invented caption."])],
                                 [frame_audit(z=1.6, fid=7)], "visual", "spoken")
        return engine_result(entry, [window(10, 16, 1.7, ["Invented sentence."])], [transcript_audit()],
                             "spoken", "spoken", variant=variant_key or "candidate")


@pytest.fixture(scope="module")
def frames():
    return FrameStore(CATALOG)


def client_for(engine=None, frames=None, **kw):
    kw.setdefault("static_dir", ROOT / "does-not-exist")
    return ASGIClient(create_app(engine=engine, catalog=CATALOG, frames=frames, **kw))


@pytest.fixture(scope="module")
def stub():
    return StubEngine()


@pytest.fixture(scope="module")
def client(stub, frames):
    return client_for(stub, frames)


def search(client, **body):
    body.setdefault("video_id", SPEECH_ID)
    body.setdefault("query", "What is said about the topic?")
    return client.post("/api/search", json=body)


def err(resp, status, code):
    assert resp.status == status, resp.text
    body = resp.json()
    assert set(body) == {"error"} and body["error"]["code"] == code
    assert set(body["error"]) == {"code", "message", "retryable"}
    assert_clean(body)
    return body["error"]


# ------------------------------------------------------------------ health / lists


def test_health_states(frames):
    ready = client_for(StubEngine("ready"), frames).get("/api/health")
    assert ready.status == 200 and ready.headers["cache-control"] == "no-store"
    h = Health.model_validate(ready.json())
    assert h.state == "ready" and h.default_variant == "candidate" and h.modal_upload_enabled is False
    warming = client_for(StubEngine("warming"), frames).get("/api/health").json()
    assert warming["state"] == "warming" and warming["steps"][0] == {"name": "Loading text model", "done": True}
    bad = client_for(StubEngine("error"), frames).get("/api/health").json()
    assert bad["state"] == "error" and "secret" not in json.dumps(bad) and bad["message"]
    none = client_for(None, frames).get("/api/health").json()
    assert none["state"] == "warming" and none["steps"] == []


def test_health_modal_flag_from_env(monkeypatch, frames):
    monkeypatch.setenv("DEMO_ALLOW_MODAL", "1")
    assert client_for(StubEngine(), frames).get("/api/health").json()["modal_upload_enabled"] is True
    monkeypatch.setenv("DEMO_ALLOW_MODAL", "0")
    assert client_for(StubEngine(), frames).get("/api/health").json()["modal_upload_enabled"] is False
    assert client_for(StubEngine(), frames, allow_modal=True).get("/api/health").json()["modal_upload_enabled"]


def test_videos(client):
    r = client.get("/api/videos")
    assert r.status == 200
    items = [VideoInfo.model_validate(v) for v in r.json()]
    assert [v.id for v in items] == IDS and len(items) == 10
    for v in items:
        assert v.playback_url == f"/api/media/{v.id}"
        assert v.poster_url.startswith(f"/api/frames/{v.id}/")
        assert client.get(v.poster_url).status == 200
    assert_clean(r.json())


def test_variants(client):
    r = client.get("/api/variants")
    assert r.status == 200
    assert [(v["key"], v["default"]) for v in r.json()] == [
        ("candidate", True), ("baseline", False), ("candidate-compact", False),
        ("candidate-complete", False), ("candidate-both", False)]
    assert sum(v["default"] for v in r.json()) == 1


# ------------------------------------------------------------------ search


def test_search_success(client, stub):
    r = search(client, query="  What is said?  ")
    assert r.status == 200 and r.headers["cache-control"] == "no-store"
    p = SearchResponse.model_validate(r.json())
    assert p.query == "What is said?" and p.video_id == SPEECH_ID and p.results[0].rank == 1
    assert stub.calls[-1] == (SPEECH_ID, "What is said?", None)
    assert_clean(r.json())
    r = search(client, variant="baseline")
    assert r.status == 200 and r.json()["variant"]["key"] == "baseline"


def test_search_no_speech_video_notice(client):
    r = search(client, video_id=NOSPEECH_ID, query="What does she say?")
    assert r.status == 200 and r.json()["notice"] == "This video has no speech, so only the picture was searched."


def test_search_empty_result(client):
    r = search(client, query="nothing here")
    assert r.status == 200 and r.json()["results"] == [] and r.json()["empty_reason"]


def test_error_bodies(frames, client):
    assert err(search(client, variant="nope"), 400, "unknown_variant")["retryable"] is False
    assert err(search(client, video_id="not-a-video"), 404, "unknown_video")
    assert err(search(client, query=""), 422, "empty_query")
    assert err(search(client, query="   \t "), 422, "empty_query")
    assert err(search(client, query="x" * 501), 422, "query_too_long")
    assert err(client.post("/api/search", json={"video_id": SPEECH_ID}), 422, "invalid_request")
    assert err(client.post("/api/search", json={"video_id": SPEECH_ID, "query": "q", "extra": 1}), 422,
               "invalid_request")
    assert err(client.post("/api/search", content=b"{not json", headers={"content-type": "application/json"}),
               422, "invalid_request")
    busy = client_for(StubEngine("warming"), frames)
    assert err(search(busy), 503, "engine_not_ready")["retryable"] is True
    assert err(client_for(None, frames).post("/api/search", json={"video_id": SPEECH_ID, "query": "q"}),
               503, "engine_not_ready")
    boom = err(search(client, query="boom"), 500, "internal_error")
    assert boom["retryable"] is False and "secret" not in boom["message"]


def test_query_length_boundary(client, stub):
    assert search(client, query="a" * 500).status == 200
    assert stub.calls[-1][1] == "a" * 500
    assert search(client, query="a" * 501).status == 422


def test_unknown_video_never_reaches_engine(frames):
    eng = StubEngine()
    c = client_for(eng, frames)
    search(c, video_id="../../etc/passwd")
    assert eng.calls == []


# ------------------------------------------------------------------ media


def media_size(video_id):
    return (ROOT / next(v["playback_path"] for v in CATALOG["videos"] if v["id"] == video_id)).stat().st_size


def test_media_full(client):
    r = client.get(f"/api/media/{SPEECH_ID}")
    assert r.status == 200 and r.headers["accept-ranges"] == "bytes" and r.headers["content-type"] == "video/mp4"
    assert int(r.headers["content-length"]) == len(r.body) == media_size(SPEECH_ID)
    assert r.body[4:8] == b"ftyp"


def test_media_ranges(client):
    size = media_size(SPEECH_ID)
    full = client.get(f"/api/media/{SPEECH_ID}").body
    r = client.get(f"/api/media/{SPEECH_ID}", headers={"Range": "bytes=0-99"})
    assert r.status == 206 and r.headers["content-range"] == f"bytes 0-99/{size}"
    assert r.body == full[:100] and r.headers["content-length"] == "100"
    r = client.get(f"/api/media/{SPEECH_ID}", headers={"Range": "bytes=-100"})
    assert r.status == 206 and r.headers["content-range"] == f"bytes {size - 100}-{size - 1}/{size}"
    assert r.body == full[-100:]
    r = client.get(f"/api/media/{SPEECH_ID}", headers={"Range": f"bytes={size - 10}-"})
    assert r.status == 206 and r.body == full[-10:]
    r = client.get(f"/api/media/{SPEECH_ID}", headers={"Range": "bytes=100000-100999"})
    assert r.status == 206 and r.body == full[100000:101000]  # spans the 64 KiB chunk boundary
    r = client.get(f"/api/media/{SPEECH_ID}", headers={"Range": f"bytes={size}-"})
    assert r.status == 416 and r.headers["content-range"] == f"bytes */{size}"
    r = client.get(f"/api/media/{SPEECH_ID}", headers={"Range": f"bytes={size + 5}-{size + 9}"})
    assert r.status == 416


def test_media_head(client):
    size = media_size(SPEECH_ID)
    r = client.head(f"/api/media/{SPEECH_ID}")
    assert r.status == 200 and r.body == b"" and r.headers["content-length"] == str(size)
    assert r.headers["accept-ranges"] == "bytes"
    r = client.head(f"/api/media/{SPEECH_ID}", headers={"Range": "bytes=0-9"})
    assert r.status == 206 and r.headers["content-range"] == f"bytes 0-9/{size}" and r.body == b""


@pytest.mark.parametrize("vid", ["..", "%2e%2e", "a/b", "../app/catalog.json", "not-a-video", "%2e%2e%2fcatalog.json"])
def test_media_rejects_bad_ids(client, vid):
    r = client.get(f"/api/media/{vid}")
    assert r.status == 404
    assert "error" in r.json()
    assert_clean(r.json())


# ------------------------------------------------------------------ frames


def test_real_frame_jpeg(client, frames):
    fid, _ = frames.nearest_frame(SPEECH_ID, 0.0)
    r = client.get(f"/api/frames/{SPEECH_ID}/{fid}")
    assert r.status == 200 and r.headers["content-type"] == "image/jpeg"
    assert r.body[:3] == b"\xff\xd8\xff" and r.body[-2:] == b"\xff\xd9"


@pytest.mark.parametrize("path", [
    "/api/frames/not-a-video/0", f"/api/frames/{SPEECH_ID}/99999999", f"/api/frames/{SPEECH_ID}/abc",
    f"/api/frames/{SPEECH_ID}/-1", f"/api/frames/{SPEECH_ID}/..", f"/api/frames/{SPEECH_ID}/0.jpg",
    f"/api/frames/{SPEECH_ID}/frames/00000.jpg",
])
def test_unknown_frames(client, path):
    r = client.get(path)
    assert r.status == 404 and r.json()["error"]["code"] in {"unknown_frame", "not_found"}


def test_catalog_ids_only_never_touch_filesystem(monkeypatch, frames):
    """An id outside the catalog is refused before any filesystem lookup."""
    touched = []

    class Spy(FrameStore):
        def frame_file(self, *a):
            touched.append(a)
            return super().frame_file(*a)

    spy = Spy(CATALOG)
    c = client_for(StubEngine(), spy)
    real_is_file = Path.is_file
    monkeypatch.setattr(Path, "is_file", lambda self: touched.append(str(self)) or real_is_file(self))
    for path in ("/api/media/unknown", "/api/frames/unknown/1", "/api/media/..", "/api/frames/../1"):
        c.get(path)
    assert touched == []


# ------------------------------------------------------------------ uploads, CORS, static


def test_uploads_disabled_and_enabled(frames):
    off = client_for(StubEngine(), frames, allow_modal=False)
    for r in (off.post("/api/uploads", content=b"x"), off.get("/api/uploads/job-1")):
        e = err(r, 403, "uploads_disabled")
        assert e["message"] == "Live upload is disabled in this session." and e["retryable"] is False
    on = client_for(StubEngine(), frames, allow_modal=True)
    err(on.get("/api/uploads/job-1"), 404, "unknown_job")  # enabled behaviour: test_demo_uploads


def test_cors(client):
    ok = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:5173"
    ok = client.get("/api/health", headers={"Origin": "http://127.0.0.1:5173"})
    assert ok.headers.get("access-control-allow-origin") == "http://127.0.0.1:5173"
    for origin in ("http://evil.example", "http://localhost:8000", "http://localhost:5174"):
        r = client.get("/api/health", headers={"Origin": origin})
        assert "access-control-allow-origin" not in r.headers
    pre = client.options("/api/search", headers={"Origin": "http://localhost:5173",
                                                  "Access-Control-Request-Method": "POST",
                                                  "Access-Control-Request-Headers": "content-type"})
    assert pre.status == 200 and pre.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_cache_control_scope(client):
    assert client.get("/api/health").headers["cache-control"] == "no-store"
    assert search(client).headers["cache-control"] == "no-store"
    assert "cache-control" not in client.get("/api/variants").headers


def test_ui_hint_and_static(tmp_path, frames):
    hint = client_for(StubEngine(), frames).get("/")
    assert hint.status == 200 and "UI not built" in hint.text
    (tmp_path / "index.html").write_text("<!doctype html><title>built</title>")
    built = client_for(StubEngine(), frames, static_dir=tmp_path)
    assert "built" in built.get("/").text
    assert built.get("/api/variants").status == 200  # API routes win over the static mount
    missing = built.get("/api/nope")
    assert missing.status == 404 and missing.json()["error"]["code"] == "not_found"


def test_spa_fallback(tmp_path, frames):
    (tmp_path / "index.html").write_text("<!doctype html><title>shell</title>")
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "a.js").write_text("console.log(1)")
    c = client_for(StubEngine(), frames, static_dir=tmp_path)
    for path in ("/", "/some/route", "/some"):
        r = c.get(path)
        assert r.status == 200 and "shell" in r.text, path
    assert c.get("/assets/a.js").text == "console.log(1)"
    assert c.get("/assets/missing.js").status == 404  # missing asset is not the shell
    assert c.get("/favicon.svg").status == 404
    assert c.get("/api/health").json().get("state") is not None  # API unaffected
    r = c.get("/api/nope")
    assert r.status == 404 and r.json()["error"]["code"] == "not_found"
    assert c.get("/api/nope/deeper").status == 404


def test_spa_shell_no_cache_assets_cacheable(tmp_path, frames):
    (tmp_path / "index.html").write_text("<!doctype html><title>shell</title>")
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "a-1.js").write_text("console.log(1)")
    c = client_for(StubEngine(), frames, static_dir=tmp_path)
    for path in ("/", "/index.html", "/some/route"):
        assert c.get(path).headers.get("cache-control") == "no-cache", path
    assert "cache-control" not in c.get("/assets/a-1.js").headers


def test_missing_static_dir_keeps_hint(frames):
    c = client_for(StubEngine(), frames)
    assert "UI not built" in c.get("/").text
    assert c.get("/some/route").status == 404


def test_unknown_route_and_method(client):
    assert client.get("/api/nope").status == 404
    r = client.post("/api/health", json={})
    assert r.status == 405 and r.json()["error"]["code"] == "method_not_allowed"


# ------------------------------------------------------------------ guards and contract


def test_source_guard_no_label_or_query_files():
    for name in ("server.py", "dto.py", "media.py", "confidence.py"):
        text = (ROOT / "app" / name).read_text(encoding="utf-8")
        for banned in ("data/tl", "inputs.json", "protocol.json", "queries", "labels"):
            assert banned not in text, (name, banned)


def test_openapi_matches_contract():
    contract = json.loads((ROOT / "ui-contract" / "openapi.json").read_text(encoding="utf-8"))
    live = create_app(engine=None, catalog=CATALOG, static_dir=ROOT / "does-not-exist").openapi()
    mine, theirs = live["components"]["schemas"], contract["components"]["schemas"]
    for name in ("SearchRequest", "SearchResponse", "Result", "Health", "VideoInfo"):
        assert set(mine[name]["properties"]) == set(theirs[name]["properties"]), name
        assert set(mine[name].get("required", [])) == set(theirs[name].get("required", [])), name
    assert set(live["paths"]) == set(contract["paths"])
    # every contract component exists in the live schema with identical property and required sets
    for name, schema in theirs.items():
        assert name in mine, name
        assert set(mine[name].get("properties", {})) == set(schema.get("properties", {})), name
        assert set(mine[name].get("required", [])) == set(schema.get("required", [])), name
    assert SearchRequest.model_fields["query"].metadata  # length bounds live in the model
