"""Generate ui-contract/openapi.json from app/dto_models.py.

Run from the repository root:
    index\\pilot-venv\\Scripts\\python.exe ui-contract/build_contract.py [output_path]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.dto_models import ALL_MODELS  # noqa: E402

DEFAULT_OUT = Path(__file__).resolve().parent / "openapi.json"
REF_TEMPLATE = "#/components/schemas/{model}"


def schemas() -> dict:
    out: dict = {}
    for model in ALL_MODELS:
        schema = model.model_json_schema(ref_template=REF_TEMPLATE)
        for name, sub in schema.pop("$defs", {}).items():
            out[name] = sub
        out[model.__name__] = schema
    return out


def ref(name: str) -> dict:
    return {"$ref": f"#/components/schemas/{name}"}


def json_content(schema: dict) -> dict:
    return {"application/json": {"schema": schema}}


def err(description: str) -> dict:
    return {"description": description, "content": json_content(ref("ErrorResponse"))}


def build() -> dict:
    video_id = {
        "name": "video_id", "in": "path", "required": True,
        "schema": {"type": "string"}, "description": "Catalog video id, for example demo-bread.",
    }
    paths = {
        "/api/health": {"get": {
            "operationId": "getHealth", "summary": "Engine warm-up state",
            "responses": {"200": {"description": "Current state", "content": json_content(ref("Health"))}},
        }},
        "/api/videos": {"get": {
            "operationId": "listVideos", "summary": "Demo video catalog",
            "responses": {"200": {"description": "Videos", "content": json_content(
                {"type": "array", "items": ref("VideoInfo")})}},
        }},
        "/api/variants": {"get": {
            "operationId": "listVariants", "summary": "Retrieval variants",
            "responses": {"200": {"description": "Variants", "content": json_content(
                {"type": "array", "items": ref("VariantInfo")})}},
        }},
        "/api/search": {"post": {
            "operationId": "search", "summary": "Find moments in one video for a question",
            "requestBody": {"required": True, "content": json_content(ref("SearchRequest"))},
            "responses": {
                "200": {"description": "Ranked moments (may be empty)", "content": json_content(ref("SearchResponse"))},
                "400": err("Unknown variant (code unknown_variant)"),
                "404": err("Unknown video (code unknown_video)"),
                "422": err("Empty or too long query (code empty_query or query_too_long)"),
                "500": err("Internal error (code internal_error)"),
                "503": err("Engine not ready (code engine_not_ready, retryable)"),
            },
        }},
        "/api/media/{video_id}": {"get": {
            "operationId": "getMedia", "summary": "Playback video (H.264 mp4) with HTTP Range support",
            "parameters": [video_id, {
                "name": "Range", "in": "header", "required": False,
                "schema": {"type": "string"}, "description": "Example: bytes=0-99",
            }],
            "responses": {
                "200": {"description": "Full video", "content": {"video/mp4": {"schema": {"type": "string", "format": "binary"}}}},
                "206": {"description": "Partial content", "headers": {
                    "Content-Range": {"schema": {"type": "string"}},
                    "Accept-Ranges": {"schema": {"type": "string"}},
                }, "content": {"video/mp4": {"schema": {"type": "string", "format": "binary"}}}},
                "404": err("Unknown video"),
                "416": {"description": "Range not satisfiable"},
            },
        }},
        "/api/frames/{video_id}/{frame_id}": {"get": {
            "operationId": "getFrame", "summary": "Indexed frame thumbnail",
            "parameters": [video_id, {
                "name": "frame_id", "in": "path", "required": True, "schema": {"type": "integer", "minimum": 0},
            }],
            "responses": {
                "200": {"description": "JPEG frame", "content": {"image/jpeg": {"schema": {"type": "string", "format": "binary"}}}},
                "404": err("Unknown video or frame"),
            },
        }},
        "/api/uploads": {"post": {
            "operationId": "createUpload", "summary": "Upload a clip for indexing",
            "description": "Off unless the server was started with uploads enabled.",
            "parameters": [{"name": "X-Demo-Upload", "in": "header", "required": True,
                            "schema": {"type": "string", "const": "1"}}],
            "requestBody": {"required": True, "content": {"multipart/form-data": {"schema": {
                "type": "object", "required": ["file"],
                "properties": {"file": {"type": "string", "format": "binary"}},
            }}}},
            "responses": {
                "202": {"description": "Job accepted", "content": json_content(ref("UploadJob"))},
                "403": err("Uploads disabled (code uploads_disabled)"),
                "409": err("Another upload is running (code upload_busy)"),
                "422": err("Unsupported, reserved or too large file"),
                "503": err("Engine not ready"),
            },
        }},
        "/api/uploads/{job_id}": {"get": {
            "operationId": "getUpload", "summary": "Upload job status",
            "parameters": [{"name": "job_id", "in": "path", "required": True, "schema": {"type": "string"}}],
            "responses": {
                "200": {"description": "Job state", "content": json_content(ref("UploadJob"))},
                "403": err("Uploads disabled (code uploads_disabled)"),
                "404": err("Unknown job"),
            },
        }},
    }
    return {
        "openapi": "3.1.0",
        "info": {
            "title": "Video Investigator demo API (development)",
            "version": "0.1.0",
            "description": "Contract for the demo UI. Times are seconds (floats).",
        },
        "paths": paths,
        "components": {"schemas": schemas()},
    }


def render() -> str:
    return json.dumps(build(), indent=2, sort_keys=True) + "\n"


def main(argv: list[str]) -> int:
    out = Path(argv[1]) if len(argv) > 1 else DEFAULT_OUT
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(render())
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
