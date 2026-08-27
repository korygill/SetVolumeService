"""Talk to the running localhost service (ignore / resume / health)."""

from __future__ import annotations

import json
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from . import settings


def base_url() -> str:
    host = settings.env("VOLUME_HTTP_HOST", settings.DEFAULT_HTTP_HOST)
    port = settings.int_env("VOLUME_HTTP_PORT", settings.DEFAULT_HTTP_PORT)
    return f"http://{host}:{port}"


def request(path: str, fields: dict[str, str] | None = None) -> dict:
    url = base_url() + path
    data = urlencode(fields).encode("utf-8") if fields is not None else None
    req = Request(url, data=data, method="POST" if fields is not None else "GET")
    req.add_header("Accept", "application/json")
    if data is not None:
        req.add_header("Content-Type", "application/x-www-form-urlencoded")
    try:
        with urlopen(req, timeout=10) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        try:
            parsed = json.loads(body)
        except json.JSONDecodeError:
            print(f"Service returned HTTP {exc.code}: {body}", file=sys.stderr)
            raise SystemExit(1) from exc
        return parsed
    except URLError as exc:
        print(
            f"Cannot reach {url} ({exc.reason}). "
            "Start the service first: python -m setvolume serve "
            "(or nssm start).",
            file=sys.stderr,
        )
        raise SystemExit(1) from exc
