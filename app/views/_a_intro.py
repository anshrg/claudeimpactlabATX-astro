"""Intro page (owner A): the problem in 20 seconds, for a judge who knows nothing about the scenario.
Served at / and /intro (app/main.py aliases them). Numbers come live from the mock API, not from Claude."""
import html

TITLE = "The problem"
ORDER = -1
E = html.escape

CSS = """<style>
.ix{max-width:980px;margin:0 auto}
.ix .kick{font-size:13px;font-weight:800;letter-spacing:.1em;text-transform:uppercase;color:var(--pink)}
.ix h1{font-size:44px;line-height:1.1;font-weight:800;margin:8px 0 10px}
.ix .lede{font-size:20px;line-height:1.5;color:var(--muted);max-width:780px;margin:0}
.ix .stats{display:grid;grid-template-columns:repeat(3,1fr);gap:16px;margin:28px 0}
.ix .stat{background:var(--card,#fff);border-radius:20px;padding:22px;border:1px solid var(--line)}
.ix .stat b{display:block;font-size:56px;line-height:1;font-weight:800;color:var(--pink)}
.ix .stat span{display:block;margin-top:10px;font-size:17px;font-weight:600;line-height:1.35}
.ix .src{font-size:12px;color:var(--muted);margin-top:-14px}
.ix h2{font-size:26px;font-weight:800;margin:34px 0 12px}
.ix .flow{display:grid;grid-template-columns:1fr auto 1fr auto 1fr;gap:10px;align-items:stretch}
.ix .box{background:var(--card,#fff);border-radius:20px;padding:20px;border:1px solid var(--line)}
.ix .box .n{display:inline-flex;width:34px;height:34px;border-radius:50%;background:var(--ink);color:#fff;
 align-items:center;justify-content:center;font-weight:800;margin-bottom:8px}
.ix .box h3{margin:0 0 6px;font-size:19px}.ix .box p{margin:0;font-size:15px;color:var(--muted);line-height:1.45}
.ix .arrow{align-self:center;font-size:30px;color:var(--pink);font-weight:800}
.ix .alex{display:flex;gap:18px;align-items:center;background:var(--surface);border-radius:20px;padding:18px 22px;margin-top:26px}
.ix .alex .av{flex:none;width:58px;height:58px;border-radius:50%;background:var(--lav);display:flex;align-items:center;
 justify-content:center;font-size:24px;font-weight:800;color:#24212B}
.ix .alex p{margin:0;font-size:17px;line-height:1.5}
.ix .go{display:inline-block;margin:30px 0 8px;font-size:24px;padding:20px 40px}
.ix .safe{font-size:15px;font-weight:700;color:var(--muted)}
@media (max-width:820px){.ix .stats,.ix .flow{grid-template-columns:1fr}.ix .arrow{display:none}.ix h1{font-size:34px}}
</style>"""


def _counts():
    try:
        from shared import mock
        c = mock.get("/org/activation?as_of=2026-12-13")["counts"]
        return c, sum(c.values())
    except Exception:
        return None, None


def render(query):
    c, total = _counts()
    never = f"{c['never_activated']} of {total}" if c else "Most"
    return f"""{CSS}<div class=ix>
<div class=kick>QWELL · Austin LGBTQIA+ nonprofit · Track 1: organization operations</div>
<h1>People offer to help.<br>Nobody writes back.</h1>
<p class=lede>QWELL's volunteer signups land in one inbox. One operations lead answers them by hand, so people wait
for weeks, and most never get a first task. And Executive Director Clayton Gibson has no single view of where a person is needed.</p>

<div class=stats>
<div class=stat><b>{E(never)}</b><span>people who signed up have never done a single task</span></div>
<div class=stat><b>96 days</b><span>the longest anyone is still waiting for a first reply</span></div>
<div class=stat><b>8 days</b><span>before anyone answered Alex, our test volunteer</span></div>
</div>
<p class=src>As of Sunday Dec 13 (the night before the event), from the pack's mock API <code>/org/activation</code> and the Monday digest. All people are fictional.</p>

<h2>What we built: a volunteer desk</h2>
<div class=flow>
<div class=box><div class=n>1</div><h3>Reads their words</h3><p>Every signup and email: how much time they have,
what they're good at, what they asked us to stop.</p></div>
<div class=arrow>→</div>
<div class=box><div class=n>2</div><h3>Drafts the reply</h3><p>A personal note and a first task that fits, quoting what
they said, after checking what they agreed to hear about.</p></div>
<div class=arrow>→</div>
<div class=box><div class=n>3</div><h3>A person approves</h3><p>Nothing is sent without a click. Clayton gets one short
Monday digest of what needs him.</p></div>
</div>

<div class=alex><div class=av>A</div><p><b>Meet Alex</b> (fictional, they/them). Signs up offering <b>40 minutes a week</b>.
Three weeks later: a new job, <b>15 minutes</b>. Then: <b>"please pause the fundraising emails."</b>
Watch the desk remember each one and change what it does.</p></div>

<a class="btn go" href=/alex>▶ See it work: Alex's story</a>
<div class=safe>About 60 seconds · one button to press on each page · nothing is ever really sent</div>
</div>"""
