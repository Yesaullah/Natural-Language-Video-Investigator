"""Validate ui-contract/mock/*.json against the pydantic models and check openapi.json refs.

Run from the repository root:
    index\\pilot-venv\\Scripts\\python.exe ui-contract/validate_mocks.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from pydantic import TypeAdapter

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.dto_models import (  # noqa: E402
    ErrorResponse,
    Health,
    SearchResponse,
    UploadJob,
    VariantInfo,
    VideoInfo,
)

MOCK_DIR = HERE / "mock"
OPENAPI = HERE / "openapi.json"

MOCK_MODELS = {
    "videos.json": TypeAdapter(list[VideoInfo]),
    "variants.json": TypeAdapter(list[VariantInfo]),
    "health-warming.json": TypeAdapter(Health),
    "health-ready.json": TypeAdapter(Health),
    "health-error.json": TypeAdapter(Health),
    "search-speech-strong.json": TypeAdapter(SearchResponse),
    "search-frame-weak.json": TypeAdapter(SearchResponse),
    "search-mixed.json": TypeAdapter(SearchResponse),
    "search-frame-only-notice.json": TypeAdapter(SearchResponse),
    "search-empty.json": TypeAdapter(SearchResponse),
    "error-empty-query.json": TypeAdapter(ErrorResponse),
    "error-unknown-video.json": TypeAdapter(ErrorResponse),
    "error-engine-not-ready.json": TypeAdapter(ErrorResponse),
    "error-internal.json": TypeAdapter(ErrorResponse),
    "upload-running.json": TypeAdapter(UploadJob),
}


def validate_mock(name: str, mock_dir: Path = MOCK_DIR) -> str | None:
    """Return None if the mock is valid, else an error message."""
    try:
        data = json.loads((mock_dir / name).read_text(encoding="utf-8"))
        MOCK_MODELS[name].validate_python(data)
    except Exception as exc:  # noqa: BLE001
        return str(exc)
    return None


def unmapped_mocks(mock_dir: Path = MOCK_DIR) -> list[str]:
    return sorted(p.name for p in mock_dir.glob("*.json") if p.name not in MOCK_MODELS)


def _walk_refs(node, found):
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "$ref" and isinstance(value, str):
                found.append(value)
            else:
                _walk_refs(value, found)
    elif isinstance(node, list):
        for item in node:
            _walk_refs(item, found)


def check_openapi(path: Path = OPENAPI) -> list[str]:
    """Return problems: unparseable document or $ref values that do not resolve."""
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        return [f"openapi.json not parseable: {exc}"]
    refs: list[str] = []
    _walk_refs(doc, refs)
    problems = []
    for ref in sorted(set(refs)):
        if not ref.startswith("#/"):
            problems.append(f"non-local ref {ref}")
            continue
        node = doc
        for part in ref[2:].split("/"):
            part = part.replace("~1", "/").replace("~0", "~")
            if not isinstance(node, dict) or part not in node:
                problems.append(f"unresolved ref {ref}")
                break
            node = node[part]
    return problems


def main() -> int:
    failed = False
    for name in MOCK_MODELS:
        if not (MOCK_DIR / name).exists():
            print(f"FAIL {name}: file missing")
            failed = True
            continue
        error = validate_mock(name)
        if error:
            print(f"FAIL {name}: {error}")
            failed = True
        else:
            print(f"OK   {name}")
    for name in unmapped_mocks():
        print(f"FAIL {name}: no model mapped")
        failed = True
    problems = check_openapi()
    if problems:
        for p in problems:
            print(f"FAIL openapi.json: {p}")
        failed = True
    else:
        print("OK   openapi.json (parseable, all $ref resolve)")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
