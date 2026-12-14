"""Tiny client for the pack's mock GREATER API (standard library only).

    from shared.mock import get, post
    get("/clock")
    post("/clock/advance", {"to": "availability_drop"})
    status, body = post("/outbox", {...}, allow_error=True)   # 409 = suppressed, which is a valid outcome

Base URL comes from MOCK_API (default http://127.0.0.1:8787). Start the server with
`python mock-api/server.py`. Each teammate runs their own; its state is in memory.
"""
import json
import os
import urllib.error
import urllib.request

BASE = os.environ.get("MOCK_API", "http://127.0.0.1:8787").rstrip("/")


def _call(method, path, body=None, allow_error=False):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            payload = json.load(r)
            return (r.status, payload) if allow_error else payload
    except urllib.error.HTTPError as e:
        payload = json.loads(e.read() or b"{}")
        if allow_error:
            return e.code, payload
        raise RuntimeError(f"{method} {path} -> {e.code}: {payload}") from None
    except urllib.error.URLError as e:
        raise RuntimeError(f"Mock API not reachable at {BASE} ({e.reason}). "
                           "Start it with: python mock-api/server.py") from None


def get(path, allow_error=False):
    return _call("GET", path, allow_error=allow_error)


def post(path, body=None, allow_error=False):
    return _call("POST", path, body if body is not None else {}, allow_error=allow_error)
