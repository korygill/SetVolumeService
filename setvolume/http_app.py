"""Localhost status page. Not a public API."""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from urllib.parse import urlparse

from . import state


def _path(handler: BaseHTTPRequestHandler) -> str:
    return urlparse(handler.path).path.rstrip("/") or "/"


def _html(data: dict) -> str:
    error = data.get("last_error") or ""
    quiet = data.get("in_quiet_hours")
    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Set volume</title>
<meta http-equiv="refresh" content="30">
<style>
 body {{ font-family: Segoe UI, sans-serif; margin: 2rem; max-width: 40rem; }}
 dt {{ font-weight: 600; }} dd {{ margin: 0 0 0.6rem 0; }}
 .err {{ color: #b00020; }}
 button {{ font-size: 1rem; padding: 0.4rem 0.8rem; }}
</style></head><body>
<h1>Set volume</h1>
<p>Enforces a quiet volume during the configured hours. Manual CLI still works:
<code>python -m setvolume 40</code></p>
<form method="post" action="/pulse">
  <button type="submit">Apply quiet volume now</button>
</form>
<p>Runs even outside the schedule (same as a manual set to the quiet level).</p>
<dl>
<dt>running</dt><dd>{data.get("running")}</dd>
<dt>quiet hours now</dt><dd>{quiet}</dd>
<dt>schedule</dt><dd>{data.get("schedule")}</dd>
<dt>quiet level</dt><dd>{data.get("quiet_level")}%</dd>
<dt>check interval</dt><dd>{data.get("interval_s")}s</dd>
<dt>listen</dt><dd>{data.get("host")}:{data.get("port")}</dd>
<dt>last volume read</dt><dd>{data.get("last_volume")}</dd>
<dt>last applied</dt><dd>{data.get("last_applied")}</dd>
<dt>last cycle (UTC)</dt><dd>{data.get("last_cycle_utc")}</dd>
<dt>last ok (UTC)</dt><dd>{data.get("last_ok_utc")}</dd>
<dt>cycles / applied / skipped / pulses</dt>
<dd>{data.get("cycles")} / {data.get("applied")} / {data.get("skipped")} / {data.get("pulses")}</dd>
<dt>last error</dt><dd class="err">{error}</dd>
</dl>
<p>JSON: <a href="/health">/health</a></p>
</body></html>
"""


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, format, *args) -> None:
        return

    def _send(self, code: int, body: bytes, content_type: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _wants_html(self) -> bool:
        accept = self.headers.get("Accept", "")
        return "text/html" in accept and "application/json" not in accept.split(",")[0]

    def _pulse(self) -> None:
        result = state.pulse_and_wait(30.0)
        if self._wants_html() or self.command == "POST":
            self.send_response(303)
            self.send_header("Location", "/")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            return
        payload = json.dumps(result, indent=2).encode("utf-8")
        self._send(200 if result.get("ok") else 503, payload, "application/json; charset=utf-8")

    def do_GET(self) -> None:  # noqa: N802
        path = _path(self)
        if path == "/pulse":
            self._pulse()
            return
        data = state.snapshot()
        if path in ("/", "/index.html"):
            self._send(200, _html(data).encode("utf-8"), "text/html; charset=utf-8")
            return
        if path in ("/health", "/health.json"):
            payload = json.dumps(data, indent=2).encode("utf-8")
            self._send(200, payload, "application/json; charset=utf-8")
            return
        self._send(404, b"not found\n", "text/plain; charset=utf-8")

    def do_POST(self) -> None:  # noqa: N802
        path = _path(self)
        if path == "/pulse":
            self._pulse()
            return
        self._send(404, b"not found\n", "text/plain; charset=utf-8")


def start(host: str, port: int) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer((host, port), _Handler)
    thread = Thread(target=server.serve_forever, name="setvolume-http", daemon=True)
    thread.start()
    return server
