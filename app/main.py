"""Track 1 web app (owner: A). Standard library only.

    python -m app.main              # http://127.0.0.1:8800  (the mock API must run on :8787)
    python -m app.main --reset      # clear state/ for a clean demo, then serve

Pages are discovered from app/views/*.py (see app/contract.py for the interface), so adding a
page never edits this file. Each view's render() returns an HTML fragment; post() handles forms.
"""
import html
import importlib
import os
import pkgutil
import sys
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from app import contract, views

# D14: the demo runs on Haiku 5.5 (D's T28 check: same planted facts as Opus, ~40x cheaper).
# Override with QWELL_MODEL=... in the environment.
os.environ.setdefault("QWELL_MODEL", "claude-haiku-5-5")

PORT = 8800
CSS = """
body{font-family:'Plus Jakarta Sans',system-ui,sans-serif;color:#24212B;background:#F5F1EC;margin:0}
header{background:#24212B;color:#fff;padding:12px 24px;display:flex;gap:20px;align-items:center}
header b{font-weight:800;letter-spacing:.5px} header a{color:#fff;text-decoration:none;opacity:.8}
header a.on{opacity:1;border-bottom:3px solid #E44B7E}
main{max-width:1100px;margin:24px auto;padding:0 24px}
.card{background:#fff;border-radius:16px;padding:16px 20px;margin:12px 0;border:1px solid #E6E0D9}
.btn{background:#E44B7E;color:#fff;border:0;border-radius:999px;padding:8px 16px;font-weight:700;cursor:pointer}
.btn.ghost{background:#24212B}
.tag{display:inline-block;border-radius:999px;padding:2px 10px;font-size:13px;font-weight:600;background:#E6E0D9}
.warn{background:#FABFC5}.ok{background:#D1C4EB}.quote{color:#24212Bb8;font-style:italic}
table{border-collapse:collapse;width:100%} td,th{padding:6px 8px;border-bottom:1px solid #E6E0D9;text-align:left}
textarea,input{font:inherit;border:1px solid #E6E0D9;border-radius:8px;padding:6px;background:#F5F1EC}
.fiction{font-size:12px;opacity:.7}
"""


def discover():
    pages = []
    for m in pkgutil.iter_modules(views.__path__):
        try:
            mod = importlib.import_module(f"app.views.{m.name}")
            if hasattr(mod, "render"):
                pages.append((getattr(mod, "ORDER", 50), m.name, mod))
        except Exception:
            traceback.print_exc()
    return [(name, mod) for _, name, mod in sorted(pages)]


def shell(active, body):
    nav = "".join(
        f'<a class="{"on" if n == active else ""}" href="/{n}">{html.escape(getattr(m, "TITLE", n))}</a>'
        for n, m in discover())
    return (f"<!doctype html><meta charset=utf-8><title>QWELL volunteer desk</title><style>{CSS}</style>"
            f"<header><b>QWELL</b>{nav}</header><main>{body}"
            f'<p class="fiction">All people and numbers are fictional (QWELL Impact Lab pack). '
            f"Nothing is sent: messages go to the mock outbox after a person approves them.</p></main>")


class Handler(BaseHTTPRequestHandler):
    def _page(self, name):
        pages = dict(discover())
        if not pages:
            return None, "No views yet. Add app/views/<name>.py with TITLE, ORDER and render(query)."
        if name not in pages:
            name = next(iter(pages))
        return name, pages[name]

    def _send(self, code, body, ctype="text/html; charset=utf-8", headers=None):
        data = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        u = urlparse(self.path)
        name, mod = self._page(u.path.strip("/").split("/")[0])
        if name is None:
            return self._send(200, shell("", mod))
        try:
            body = mod.render({k: v[0] for k, v in parse_qs(u.query).items()})
        except Exception:
            body = f"<pre>{html.escape(traceback.format_exc())}</pre>"
        if isinstance(body, tuple):  # (content_type, bytes) for downloads such as CSV
            return self._send(200, body[1], ctype=body[0])
        self._send(200, shell(name, body))

    def do_POST(self):
        u = urlparse(self.path)
        name, mod = self._page(u.path.strip("/").split("/")[0])
        n = int(self.headers.get("Content-Length") or 0)
        form = {k: v[0] for k, v in parse_qs(self.rfile.read(n).decode()).items()}
        try:
            target = mod.post(form) if hasattr(mod, "post") else None
        except Exception:
            return self._send(500, shell(name, f"<pre>{html.escape(traceback.format_exc())}</pre>"))
        self._send(303, "", headers={"Location": target or f"/{name}"})

    def log_message(self, *a):  # keep the terminal quiet; nothing personal is logged
        pass


def main():
    if "--reset" in sys.argv:
        contract.reset()
        print("state/ cleared.")
    print(f"QWELL volunteer desk on http://127.0.0.1:{PORT}  (mock API expected on :8787)")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()
