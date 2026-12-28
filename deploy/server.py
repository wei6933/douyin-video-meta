#!/usr/bin/env python3
"""Optional HTTP API for ChatGPT Actions and remote agents.

Run:
    python deploy/server.py

Environment:
    DOUYIN_META_HOST=0.0.0.0
    DOUYIN_META_PORT=8765
    DOUYIN_META_API_KEY=change-me

The API is intentionally read-only and only accepts a user-supplied public
Douyin URL or video ID. Put it behind HTTPS and an API gateway in production.
"""

from __future__ import annotations

import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from douyin_video_meta import (  # noqa: E402
    check_play_url,
    detect_environment,
    get_video_meta,
    render_card_html,
)


class Handler(BaseHTTPRequestHandler):
    server_version = "DouyinMetaSkill/1.0"

    def _send_json(self, status: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _authorized(self) -> bool:
        expected = os.getenv("DOUYIN_META_API_KEY")
        if not expected:
            return True
        authorization = self.headers.get("Authorization", "")
        return authorization == f"Bearer {expected}"

    def do_GET(self) -> None:  # noqa: N802
        if self.path == "/health":
            self._send_json(200, {"ok": True, "service": "douyin-video-meta"})
            return
        if self.path == "/v1/doctor":
            env = detect_environment()
            self._send_json(200 if env["python_ok"] else 503, {"ok": env["python_ok"], "data": env})
            return
        self._send_json(404, {"ok": False, "error": "not found"})

    def do_POST(self) -> None:  # noqa: N802
        if self.path not in {"/v1/video-meta", "/v1/video-card"}:
            self._send_json(404, {"ok": False, "error": "not found"})
            return
        if not self._authorized():
            self._send_json(401, {"ok": False, "error": "unauthorized"})
            return

        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(400, {"ok": False, "error": "invalid JSON"})
            return

        source = payload.get("input") or payload.get("url") or payload.get("video_id")
        if not isinstance(source, str) or not source.strip():
            self._send_json(400, {"ok": False, "error": "input/url/video_id is required"})
            return

        try:
            meta = get_video_meta(source)
            if payload.get("check_play"):
                recommended = (meta.get("play_sources") or {}).get("recommended") or {}
                play_url = recommended.get("url")
                if play_url:
                    meta["play_sources"]["access_check"] = check_play_url(play_url)
        except Exception as exc:
            self._send_json(422, {"ok": False, "error": str(exc)})
            return

        if self.path == "/v1/video-card":
            html = render_card_html(meta)
            body = html.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        self._send_json(200, {"ok": True, "data": meta})

    def log_message(self, fmt: str, *args: Any) -> None:
        # Keep stdout concise for service logs.
        print(f"[douyin-meta] {fmt % args}", file=sys.stderr)


def main() -> None:
    host = os.getenv("DOUYIN_META_HOST", "127.0.0.1")
    port = int(os.getenv("DOUYIN_META_PORT", "8765"))
    server = ThreadingHTTPServer((host, port), Handler)
    print(f"Douyin metadata API listening on http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
