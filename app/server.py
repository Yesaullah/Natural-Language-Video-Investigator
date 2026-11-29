"""FastAPI server for the demo app. Importing this module loads no model and no torch."""
from __future__ import annotations

import json
import logging
import os
import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.datastructures import UploadFile
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.dto import to_response
from app.dto_models import (ErrorResponse, Health, HealthStep, SearchRequest, SearchResponse,
                            UploadJob, VariantInfo, VideoInfo)
from app.media import FrameStore, range_response
from app.uploads import (MAX_BYTES, UploadError, UploadManager, local_indexer, modal_indexer,
                         upload_mode as choose_upload_mode)
from app.variants import UnknownVariant, default_variant, get_variant, list_variants

ROOT = Path(__file__).resolve().parent.parent
CATALOG = ROOT / "app" / "catalog.json"
DEFAULT_STATIC = ROOT / "ui" / "dist"
CORS_ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173"]
NO_STORE_PATHS = {"/api/search", "/api/health"}
LOCAL_HOSTS = {"127.0.0.1", "localhost", "[::1]"}
UPLOAD_HEADER = "x-demo-upload"  # a custom header, so other web pages cannot post without a preflight
log = logging.getLogger("demo.server")
ERR = {"model": ErrorResponse}


def _error(status: int, code: str, message: str, retryable: bool = False) -> JSONResponse:
    body = ErrorResponse(error={"code": code, "message": message, "retryable": retryable})
    return JSONResponse(status_code=status, content=body.model_dump())


class NoStoreMiddleware:
    """Pure ASGI middleware adding Cache-Control: no-store to selected API paths."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["path"] not in NO_STORE_PATHS:
            return await self.app(scope, receive, send)

        async def wrapped(message):
            if message["type"] == "http.response.start":
                headers = [(k, v) for k, v in message.get("headers", []) if k.lower() != b"cache-control"]
                headers.append((b"cache-control", b"no-store"))
                message = {**message, "headers": headers}
            await send(message)

        await self.app(scope, receive, wrapped)


class SPAStaticFiles(StaticFiles):
    """Static files with a client-side-routing fallback: unknown extensionless, non-API paths get index.html."""

    async def get_response(self, path: str, scope):
        try:
            response = await super().get_response(path, scope)
        except StarletteHTTPException as exc:
            if exc.status_code != 404:
                raise
            response = None
        if response is not None and response.status_code != 404:
            return self._shell_no_cache(response)
        norm = path.replace("\\", "/").strip("/")  # Windows hands back backslashes
        first = norm.split("/", 1)[0]
        last = norm.rsplit("/", 1)[-1]
        if first == "api" or "." in last or scope.get("method") not in ("GET", "HEAD"):
            if response is not None:
                return response
            raise StarletteHTTPException(404)
        return self._shell_no_cache(await super().get_response("index.html", scope))

    @staticmethod
    def _shell_no_cache(response):
        """The HTML shell must be revalidated so a rebuilt UI is never hidden by a stale copy; hashed assets stay cacheable."""
        if Path(str(getattr(response, "path", ""))).name == "index.html":
            response.headers["Cache-Control"] = "no-cache"
        return response


def create_app(engine=None, catalog=None, frames=None, static_dir=None, allow_modal=None,
               uploads=None) -> FastAPI:
    if catalog is None:
        catalog = json.loads(CATALOG.read_bytes())
    videos = catalog["videos"] if isinstance(catalog, dict) else list(catalog)
    entries = {v["id"]: v for v in videos}
    frame_store = frames if frames is not None else FrameStore(videos)
    mode = choose_upload_mode(allow_modal)
    static_path = Path(static_dir) if static_dir is not None else DEFAULT_STATIC

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if engine is None:
            from app.engine import Engine  # heavy imports happen here, never at module import

            real = Engine()
            app.state.engine = real

            def warm():
                real.warm()
                if mode != "off" and real.state == "ready":
                    manager().load_saved()  # after warm-up, so a broken upload cannot stop the demo

            threading.Thread(target=warm, name="engine-warm", daemon=True).start()
        yield

    app = FastAPI(title="Natural-Language Video Investigator demo", lifespan=lifespan,
                  separate_input_output_schemas=False)
    app.state.engine = engine
    app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS, allow_methods=["GET", "HEAD", "POST"],
                       allow_headers=["Content-Type", "Range", "X-Demo-Upload"],
                       expose_headers=["Content-Range", "Accept-Ranges", "Content-Length"])
    app.add_middleware(NoStoreMiddleware)

    # ---- error handlers (never leak paths or stack traces)
    @app.exception_handler(RequestValidationError)
    async def on_validation(request: Request, exc: RequestValidationError):
        code, message = "invalid_request", "The request was not valid."
        for err in exc.errors():
            loc = tuple(err.get("loc", ()))
            if loc[-1:] == ("query",):
                if err.get("type") == "string_too_long":
                    code, message = "query_too_long", "The question is too long (500 characters at most)."
                    break
                if err.get("type") == "string_too_short":
                    code, message = "empty_query", "Type a question first."
                    break
        return _error(422, code, message)

    @app.exception_handler(StarletteHTTPException)
    async def on_http(request: Request, exc: StarletteHTTPException):
        if exc.status_code == 404:
            return _error(404, "not_found", "Not found.")
        if exc.status_code == 405:
            return _error(405, "method_not_allowed", "Method not allowed.")
        return _error(exc.status_code, "http_error", "The request could not be served.")

    @app.exception_handler(Exception)
    async def on_unhandled(request: Request, exc: Exception):
        log.exception("unhandled error on %s", request.url.path)
        return _error(500, "internal_error", "Something went wrong while searching.")

    # ---- helpers
    def current_engine():
        return app.state.engine

    def poster(video_id: str) -> str:
        try:
            fid, _ = frame_store.middle_frame(video_id)
        except Exception:  # missing frame table or video without frames
            return ""
        return f"/api/frames/{video_id}/{fid}"

    def register(entry: dict) -> None:
        current_engine().add_video(entry)
        frame_store.register(entry)  # frames first, so a listed video always has a poster
        entries[entry["id"]] = entry

    created = [uploads] if uploads is not None else []
    manager_lock = threading.Lock()

    def index_upload(*job):
        eng = current_engine()
        build = (local_indexer(eng.fits, lambda: eng.encoders) if mode == "local"
                 else modal_indexer(eng.fits))
        return build(*job)

    def manager() -> UploadManager:
        with manager_lock:
            if not created:
                created.append(UploadManager(register, index_upload))
            return created[0]

    app.state.register_video = register

    def video_info(entry: dict) -> VideoInfo:
        vid = entry["id"]
        return VideoInfo(
            id=vid, title=entry["title"], duration_s=entry["duration_s"],
            has_speech=bool(entry["has_speech"]), has_frames=bool(entry["has_frames"]),
            has_captions=bool(entry["has_captions"]), speech_status=str(entry["speech_status"]),
            playback_url=f"/api/media/{vid}", poster_url=poster(vid), note=entry.get("note"),
            example_questions=list(entry.get("example_questions") or []))

    # ---- routes
    @app.get("/api/health", response_model=Health, operation_id="getHealth")
    def health():
        eng = current_engine()
        if eng is None:
            state, steps, message = "warming", [], None
        else:
            state = eng.state
            steps = [HealthStep(name=s["name"], done=bool(s["done"])) for s in eng.steps]
            message = None
            if state == "error":
                log.error("engine failed to start: %s", getattr(eng, "error", None))
                message = "The search engine failed to start. Check the server console for details."
        return Health(state=state, steps=steps, eta_s=None, default_variant=default_variant().key,
                      modal_upload_enabled=mode == "modal", upload_mode=mode, message=message)

    @app.get("/api/videos", response_model=list[VideoInfo], operation_id="listVideos")
    def list_videos():
        return [video_info(e) for e in list(entries.values())]

    @app.get("/api/variants", response_model=list[VariantInfo], operation_id="listVariants")
    def variants():
        return list_variants()

    @app.post("/api/search", response_model=SearchResponse, operation_id="search",
              responses={400: ERR, 404: ERR, 422: ERR, 500: ERR, 503: ERR})
    def search(req: SearchRequest):
        entry = entries.get(req.video_id)
        if entry is None:
            return _error(404, "unknown_video", "That video is not in the demo catalog.")
        try:
            get_variant(req.variant)
        except UnknownVariant:
            return _error(400, "unknown_variant", "That retrieval variant does not exist.")
        eng = current_engine()
        if eng is None or eng.state != "ready":
            return _error(503, "engine_not_ready",
                          "The search engine is still starting up. Try again in a few seconds.", True)
        try:
            result = eng.search(req.video_id, req.query, req.variant)
            return to_response(result, frame_store, entry, req.query)
        except Exception as exc:
            if isinstance(exc, ValueError) and str(exc) == "empty_query":
                return _error(422, "empty_query", "Type a question first.")
            if isinstance(exc, ValueError) and str(exc) == "query_too_long":
                return _error(422, "query_too_long", "The question is too long (500 characters at most).")
            log.exception("search failed for video %s", req.video_id)
            return _error(500, "internal_error", "Something went wrong while searching.")

    @app.head("/api/media/{video_id}", include_in_schema=False)
    @app.get("/api/media/{video_id}", operation_id="getMedia",
             responses={200: {"content": {"video/mp4": {}}}, 206: {"content": {"video/mp4": {}}},
                        404: ERR, 416: ERR})
    def media(video_id: str, request: Request):
        entry = entries.get(video_id)
        if entry is None:
            return _error(404, "unknown_video", "That video is not in the demo catalog.")
        raw = Path(entry["playback_path"])
        path = raw if raw.is_absolute() else ROOT / raw
        if not path.is_file():
            return _error(404, "media_missing", "The video file is not available.")
        return range_response(path, request, "video/mp4")

    @app.head("/api/frames/{video_id}/{frame_id}", include_in_schema=False)
    @app.get("/api/frames/{video_id}/{frame_id}", operation_id="getFrame",
             responses={200: {"content": {"image/jpeg": {}}}, 404: ERR})
    def frame(video_id: str, frame_id: str, request: Request):
        if video_id not in entries or not frame_id.isascii() or not frame_id.isdigit():
            return _error(404, "unknown_frame", "That frame does not exist.")
        try:
            path = frame_store.frame_file(video_id, int(frame_id))
        except (KeyError, OSError, ValueError):
            return _error(404, "unknown_frame", "That frame does not exist.")
        return range_response(path, request, "image/jpeg")

    def uploads_disabled():
        return _error(403, "uploads_disabled", "Live upload is disabled in this session.")

    def job_response(job):
        entry = job.get("entry")
        return UploadJob(job_id=job["job_id"], state=job["state"], progress=job["progress"],
                         message=job["message"], video=video_info(entry) if entry else None)

    @app.post("/api/uploads", status_code=202, response_model=UploadJob, operation_id="createUpload",
              responses={403: ERR, 409: ERR, 422: ERR, 503: ERR})
    async def create_upload(request: Request):
        if mode == "off":
            return uploads_disabled()
        if request.url.hostname not in LOCAL_HOSTS and f"[{request.url.hostname}]" not in LOCAL_HOSTS:
            return _error(403, "uploads_disabled", "Uploads are accepted from this computer only.")
        if request.headers.get(UPLOAD_HEADER) != "1":
            return _error(422, "invalid_request", "The request was not valid.")
        length = request.headers.get("content-length", "")
        if not length.isdigit() or int(length) > MAX_BYTES + (1 << 20):
            return _error(422, "file_too_large",
                          f"The file is larger than {MAX_BYTES // 1024 ** 2} MB.")
        eng = current_engine()
        if eng is None or eng.state != "ready":
            return _error(503, "engine_not_ready",
                          "The search engine is still starting up. Try again in a few seconds.", True)
        try:
            async with request.form(max_files=1, max_fields=0) as form:
                part = form.get("file")
                if not isinstance(part, UploadFile):
                    return _error(422, "invalid_request", "Choose one video file to upload.")
                job = await run_in_threadpool(manager().create, part.filename, part.file)
        except UploadError as error:
            status = 409 if error.code == "upload_busy" else 422
            return _error(status, error.code, error.message, status == 409)
        except StarletteHTTPException:
            return _error(422, "invalid_request", "Choose one video file to upload.")
        return job_response(job)

    @app.get("/api/uploads/{job_id}", response_model=UploadJob, operation_id="getUpload",
             responses={403: ERR, 404: ERR})
    def get_upload(job_id: str):
        if mode == "off":
            return uploads_disabled()
        job = manager().status(job_id)
        if job is None:
            return _error(404, "unknown_job", "That upload does not exist.")
        return job_response(job)

    # ---- static UI last, so /api routes win
    if static_path.is_dir():
        app.mount("/", SPAStaticFiles(directory=static_path, html=True), name="ui")
    else:
        @app.get("/", include_in_schema=False)
        def ui_hint():
            return HTMLResponse("<!doctype html><title>Video Investigator</title>"
                                "<p>UI not built. The API is available under /api.</p>")

    return app


_app = None


def __getattr__(name):
    """Module attribute ``app`` is built on first access (uvicorn app.server:app)."""
    global _app
    if name == "app":
        if _app is None:
            _app = create_app()
        return _app
    raise AttributeError(name)
