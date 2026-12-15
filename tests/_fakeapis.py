"""Fake Attio + Google APIs for offline integration tests (T65). Standard library only.

    from tests._fakeapis import FakeAPIs
    fake = FakeAPIs().start()      # sets QWELL_ATTIO_BASE / QWELL_GOOGLE_BASE / fake tokens in os.environ
    ...run a connector's push(apply=True)...
    fake.calls        # every request: {"method", "path", "system", "body"}
    fake.sends        # any Gmail send attempt (must stay empty: drafts only)
    fake.violations   # payloads that app.checks.egress refused (must stay empty)
    fake.bodies("attio", "/people")  # request bodies whose path contains that text
    fake.stop()       # restores the environment

Every write gets a stable fake id back; the same Attio person (by lower-cased email) keeps its id, so
an idempotent connector can be checked by running it twice. Nothing here talks to the internet.
Connectors read their API base from QWELL_ATTIO_BASE / QWELL_GOOGLE_BASE (D22), so the tests can
point them here; the real defaults are https://api.attio.com and https://www.googleapis.com.
"""
import json
import os
import re
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from app.checks.egress import allowed

ENV = {"QWELL_ATTIO_BASE": "{base}/attio", "QWELL_GOOGLE_BASE": "{base}/google",
       "ATTIO_API_KEY": "test-attio-key", "GOOGLE_CLIENT_ID": "test-client", "GOOGLE_CLIENT_SECRET": "test-secret",
       "GOOGLE_REFRESH_TOKEN": "test-refresh", "QWELL_GOOGLE_TOKEN_URL": "{base}/google/token",
       "QWELL_INTEGRATIONS": "api"}


def _system(path):
    p = path.lower()
    if p.startswith("/attio"):
        return "attio"
    if "/gmail/" in p:
        return "gmail"
    if "/calendar/" in p:
        return "google_calendar"
    if "/sheets" in p or "/v4/spreadsheets" in p:
        return "google_sheets"
    if "/docs" in p or "/documents" in p:
        return "google_docs"
    if "/drive" in p or "/upload" in p:
        return "google_drive"
    return "google_drive" if p.startswith("/google") else "unknown"


class FakeAPIs:
    def __init__(self):
        self.calls, self.sends, self.violations = [], [], []
        self.people = {}  # lower-cased email -> record id
        self._n = 0
        self._lock = threading.Lock()

    # -------------------------------------------------------------- lifecycle
    def start(self):
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        s.close()
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def _do(self):
                n = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(n) if n else b""
                try:
                    body = json.loads(raw) if raw else None
                except ValueError:
                    body = raw.decode("utf-8", "replace")
                code, out = fake._handle(self.command, self.path, body)
                data = json.dumps(out).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = _do

            def log_message(self, *a):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{port}"
        self._old = {k: os.environ.get(k) for k in ENV}
        for k, v in ENV.items():
            os.environ[k] = v.format(base=self.base)
        return self

    def stop(self):
        self.server.shutdown()
        self.server.server_close()
        for k, v in self._old.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)

    def reset(self):
        with self._lock:
            self.calls.clear(), self.sends.clear(), self.violations.clear(), self.people.clear()

    # -------------------------------------------------------------- what the tests read
    def writes(self, system=None):
        return [c for c in self.calls if c["method"] != "GET" and (system is None or c["system"] == system)]

    def bodies(self, system=None, path_has=""):
        return [c["body"] for c in self.writes(system) if path_has in c["path"]]

    def text(self, system=None):
        return "\n".join(json.dumps(b, default=str) for b in self.bodies(system))

    # -------------------------------------------------------------- the fake endpoints
    def _id(self, prefix):
        self._n += 1
        return f"{prefix}_{self._n:04d}"

    def _handle(self, method, path, body):
        system = _system(path)
        with self._lock:
            self.calls.append({"method": method, "path": path, "system": system, "body": body})
            if method != "GET" and body is not None:
                ok, why = allowed(system, body)
                if not ok:
                    self.violations.append({"path": path, "why": why})
            if re.search(r"/send\b|:send\b", path):
                self.sends.append(path)
                return 403, {"error": "fake: sending is never allowed; create a draft instead"}
            if path.rstrip("/").endswith("/token"):
                return 200, {"access_token": "fake-access", "expires_in": 3600, "token_type": "Bearer"}
            if method == "GET":
                return 200, {"data": [], "items": [], "files": []}
            if system == "attio" and "/people" in path:
                email = self._email(body)
                rid = self.people.setdefault(email, self._id("person")) if email else self._id("person")
                return 200, {"data": {"id": {"record_id": rid}, "values": {}}}
            return 200, {"data": {"id": {"record_id": self._id("rec"), "task_id": self._id("task"),
                                         "entry_id": self._id("entry")}},
                         "id": self._id("g"), "spreadsheetId": "sheet_1", "updates": {"updatedRows": 1}}

    @staticmethod
    def _email(body):
        m = re.search(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", json.dumps(body or {}))
        return m.group(0).lower() if m else ""
