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
:root{--ink:#24212B;--muted:#24212Bb8;--pink:#E44B7E;--surface:#F5F1EC;--line:#E6E0D9;
 --lav:#D1C4EB;--rose:#E7C2D8;--blush:#FABFC5;--peach:#FFD6B6;--butter:#FFEFC2;
 --card:#fff;--bg:#F5F1EC;--head:#fffffff0;--on-ink:#fff;--crisis-bg:#FFF5F8;--crisis-ink:#9C1046;
 --grad:linear-gradient(180deg,#FAC1AC33 0,#FFDC9433 220px,#FAC1AC22 480px,#D5AFE21f 900px,#F5F1EC 1300px);color-scheme:light}
[data-theme=dark]{--ink:#EEEAF3;--muted:#EEEAF3a8;--surface:#2A2631;--line:#3B3644;
 --lav:#4E4370;--rose:#5E3F52;--blush:#6E3440;--peach:#6B4A33;--butter:#5E5230;
 --card:#211E28;--bg:#16141B;--head:#1B1921f0;--on-ink:#16141B;--crisis-bg:#341A25;--crisis-ink:#FF8FB3;
 --grad:linear-gradient(180deg,#E44B7E14 0,#16141B 640px);color-scheme:dark}
[data-theme=dark] header .logo{filter:drop-shadow(0 0 1px #ffffffaa)}
*{box-sizing:border-box}
body{font-family:'Plus Jakarta Sans',system-ui,-apple-system,'Segoe UI',sans-serif;font-weight:500;color:var(--ink);
 margin:0;font-size:16px;line-height:1.5;
 background:var(--grad) var(--bg)}
header{position:sticky;top:0;z-index:10;background:var(--head);backdrop-filter:blur(8px);border-bottom:1px solid var(--line);
 padding:10px 28px;display:flex;gap:6px;align-items:center}
header .logo{height:32px;display:block}
header a.home{display:flex;align-items:center;gap:10px;padding:0;margin-right:18px;opacity:1;background:none}
header .brand{font-weight:800;font-size:20px;letter-spacing:.06em;line-height:1}header .brand small{display:block;font-size:11px;letter-spacing:.08em;text-transform:uppercase;font-weight:700;color:var(--muted);margin-top:3px}
header b{font-weight:800;letter-spacing:.5px;margin-right:14px}
header a{color:var(--ink);text-decoration:none;font-weight:700;font-size:15px;padding:7px 14px;border-radius:999px;opacity:.75}
header a:hover{opacity:1;background:var(--surface)}
header a.on{opacity:1;background:var(--ink);color:var(--on-ink)}
header .theme{margin-left:auto;font:inherit;font-size:14px;font-weight:700;color:var(--ink);background:var(--surface);
 border:1px solid var(--line);border-radius:999px;padding:6px 12px;cursor:pointer}
header .paused{margin-left:8px;background:#C8302A;color:#fff;font-weight:800;border-radius:999px;padding:6px 14px;font-size:14px}
main{max-width:1180px;margin:28px auto 40px;padding:0 28px}
h1,h2,h3,h4{font-weight:800;letter-spacing:-.01em;margin:0 0 8px}
h1{font-size:32px;line-height:40px} h2{font-size:24px;line-height:32px} h3{font-size:18px;line-height:26px}
a{color:var(--pink)}
.card{background:var(--card);border-radius:16px;padding:18px 22px;margin:14px 0;border:1px solid var(--line);
 box-shadow:0 1px 2px #24212B0a,0 6px 20px #24212B08}
.btn{background:var(--pink);color:#fff;border:0;border-radius:999px;padding:9px 18px;font:inherit;font-weight:800;
 font-size:15px;cursor:pointer;transition:transform .08s,box-shadow .15s;box-shadow:0 2px 8px #E44B7E40}
.btn:hover{transform:translateY(-1px);box-shadow:0 4px 14px #E44B7E55}
.btn.ghost{background:var(--ink);color:var(--on-ink);box-shadow:none}
.btn.quiet{background:var(--card);color:var(--ink);border:1px solid var(--line);box-shadow:none}
.btn.big{font-size:19px;padding:14px 28px}
.btn[disabled]{opacity:.35;cursor:default;transform:none}
.tag{display:inline-block;border-radius:999px;padding:3px 11px;font-size:13px;font-weight:700;background:var(--line);
 line-height:18px;vertical-align:middle}
.warn{background:var(--blush)}.ok{background:var(--lav)}.pend{background:var(--butter)}.peach{background:var(--peach)}
.rose{background:var(--rose)}.new{background:var(--pink);color:#fff}
.quote{color:var(--muted);font-style:italic}
.muted{color:var(--muted)}
table{border-collapse:collapse;width:100%} td,th{padding:8px 10px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
th{font-size:13px;text-transform:uppercase;letter-spacing:.04em;color:var(--muted)}
textarea,input,select{font:inherit;border:1px solid var(--line);border-radius:8px;padding:7px 9px;background:var(--surface);color:var(--ink)}
.fiction{font-size:12px;opacity:.7}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:16px}.grid2>.card{margin:0}
.grid4{display:grid;grid-template-columns:repeat(4,1fr);gap:14px}.grid4>.card{margin:0}
@media (max-width:900px){.grid2,.grid4{grid-template-columns:1fr}}
.kicker{font-size:13px;font-weight:800;text-transform:uppercase;letter-spacing:.08em;color:var(--pink)}
.hero{background:var(--card);border-radius:24px;padding:28px 32px;border:1px solid var(--line);
 box-shadow:0 10px 30px #24212B0d;margin:14px 0}
footer.page{margin-top:28px;padding-top:14px;border-top:1px solid var(--line)}
.busy{opacity:.6;pointer-events:none}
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


def _paused():
    try:
        from shared.llm import is_paused
        return is_paused()
    except Exception:
        return False


# Dark theme (T43): read the saved choice, or the system setting, before the first paint.
THEME_JS = """<script>
(function(){var t=null;try{t=localStorage.getItem('qwell-theme')}catch(e){}
 if(!t)t=window.matchMedia&&matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light';
 document.documentElement.dataset.theme=t;})();
function qwellTheme(){var t=document.documentElement.dataset.theme==='dark'?'light':'dark';
 document.documentElement.dataset.theme=t;try{localStorage.setItem('qwell-theme',t)}catch(e){}}
</script>"""

JS = """<script>
document.addEventListener('submit',function(e){var f=e.target,b=f.querySelector('button');
 if(!b)return;var t=f.getAttribute('data-busy');document.querySelectorAll('button').forEach(function(x){x.disabled=true});
 if(t){b.textContent=t;}document.body.classList.add('busy');});
</script>"""


def shell(active, body):
    nav = "".join(
        f'<a class="{"on" if n == active else ""}" href="/{n}">{html.escape(getattr(m, "TITLE", n))}</a>'
        for n, m in discover())
    paused = '<span class="paused">Agents paused</span>' if _paused() else ""
    return ("<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
            "<title>QWELL volunteer desk</title>"
            "<link rel=preconnect href=https://fonts.googleapis.com>"
            "<link href='https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap' rel=stylesheet>"
            f"<style>{CSS}</style>{THEME_JS}"
            f'<header><a class=home href="/home"><img class=logo src="/static/qwell-logo.png" alt=""><span class=brand>QWELL<small>volunteer desk</small></span></a>'
            f"{nav}<button class=theme type=button onclick='qwellTheme()' title='Light or dark'>◐ Theme</button>{paused}</header><main>{body}"
            f'<footer class=page><p class="fiction">All people and numbers are fictional (QWELL Impact Lab pack). '
            f"Nothing is sent: messages go to the mock outbox after a person approves them.</p></footer></main>{JS}")


BRAND = contract.ROOT / "brand"


def static(name):
    """Files from brand/ only (logos). No subpaths, no traversal."""
    if not name or "/" in name or "\\" in name or name.startswith(".") or not name.endswith(".png"):
        return None
    p = BRAND / name
    return p.read_bytes() if p.is_file() and p.resolve().parent == BRAND.resolve() else None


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
        if u.path.startswith("/static/"):
            data = static(u.path[len("/static/"):])
            if data is None:
                return self._send(404, "not found", ctype="text/plain")
            return self._send(200, data, ctype="image/png", headers={"Cache-Control": "max-age=3600"})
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
        for f in contract.STATE.glob("_a_*.json"):  # T39: the Alex replay log too
            f.unlink()
        print("state/ cleared.")
    print(f"QWELL volunteer desk on http://127.0.0.1:{PORT}  (mock API expected on :8787)")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()
