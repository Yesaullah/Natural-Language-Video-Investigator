"""Minimal synchronous ASGI test client (httpx is not installed)."""
from __future__ import annotations

import asyncio
import json as jsonlib
from dataclasses import dataclass, field
from urllib.parse import unquote, urlsplit


@dataclass
class Response:
    status: int
    headers: dict[str, str]
    body: bytes
    raw_headers: list = field(default_factory=list)

    def json(self):
        return jsonlib.loads(self.body)

    @property
    def text(self):
        return self.body.decode("utf-8", "replace")


class ASGIClient:
    def __init__(self, app):
        self.app = app

    def request(self, method, url, *, json=None, headers=None, content=None):
        return asyncio.run(self._request(method.upper(), url, json, headers or {}, content))

    def get(self, url, **kw):
        return self.request("GET", url, **kw)

    def head(self, url, **kw):
        return self.request("HEAD", url, **kw)

    def post(self, url, **kw):
        return self.request("POST", url, **kw)

    def options(self, url, **kw):
        return self.request("OPTIONS", url, **kw)

    async def _request(self, method, url, json, headers, content):
        parts = urlsplit(url)
        body = jsonlib.dumps(json).encode() if json is not None else (content or b"")
        hdrs = {"host": "testserver", **{k.lower(): v for k, v in headers.items()}}
        if json is not None:
            hdrs.setdefault("content-type", "application/json")
        hdrs["content-length"] = str(len(body))
        scope = {
            "type": "http", "asgi": {"version": "3.0", "spec_version": "2.3"}, "http_version": "1.1",
            "method": method, "scheme": "http", "path": unquote(parts.path), "raw_path": parts.path.encode(),
            "query_string": parts.query.encode(), "root_path": "",
            "headers": [(k.encode("latin-1"), v.encode("latin-1")) for k, v in hdrs.items()],
            "server": ("testserver", 80), "client": ("127.0.0.1", 5000),
        }
        sent_body = False
        finished = asyncio.Event()

        async def receive():
            nonlocal sent_body
            if not sent_body:
                sent_body = True
                return {"type": "http.request", "body": body, "more_body": False}
            await finished.wait()
            return {"type": "http.disconnect"}

        status, raw, chunks = 500, [], []

        async def send(message):
            nonlocal status, raw
            if message["type"] == "http.response.start":
                status, raw = message["status"], message.get("headers", [])
            elif message["type"] == "http.response.body":
                chunks.append(message.get("body", b""))

        try:
            await self.app(scope, receive, send)
        finally:
            finished.set()
        out = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in raw}
        data = b"" if method == "HEAD" else b"".join(chunks)
        return Response(status, out, data, raw)
