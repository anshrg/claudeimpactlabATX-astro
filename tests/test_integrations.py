"""T65: integrations against fake Attio + Google, offline.   python -m unittest tests.test_integrations -v

FakeSelfTest runs now. Connectors runs every connector found under app/integrations/ (subclasses of
app.integrations.base.Connector, per T60: plan(as_of) -> changes, push(apply=False)) and skips until
that base exists. A planted check skips while no connector writes to its system yet.
Claude is never called here; the mock API and the fake APIs run on free ports; state is a temp folder.
"""
import importlib
import json
import os
import pkgutil
import re
import shutil
import tempfile
import unittest
import urllib.request
from pathlib import Path
from unittest import mock as umock

from app import contract
from app.contract import ROOT, Person
from shared import mock
from tests._fakeapis import FakeAPIs
from tests._mockserver import MockServer


def _post(url, body):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


class FakeSelfTest(unittest.TestCase):
    """The harness itself: a send is refused and recorded; egress problems are flagged; env is restored."""

    def setUp(self):
        self.before = os.environ.get("QWELL_ATTIO_BASE")
        self.fake = FakeAPIs().start()

    def tearDown(self):
        self.fake.stop()
        self.assertEqual(os.environ.get("QWELL_ATTIO_BASE"), self.before)

    def test_send_is_refused_and_recorded(self):
        g = os.environ["QWELL_GOOGLE_BASE"]
        code, _ = _post(f"{g}/gmail/v1/users/me/messages/send", {"raw": "x"})
        self.assertEqual((code, len(self.fake.sends)), (403, 1))
        code, _ = _post(f"{g}/gmail/v1/users/me/drafts", {"message": {"raw": "x"}})
        self.assertEqual((code, len(self.fake.sends)), (200, 1))

    def test_egress_violations_are_flagged(self):
        a = os.environ["QWELL_ATTIO_BASE"]
        _post(f"{a}/v2/objects/people/records", {"data": {"values": {"member_ref": "m_x"}}})
        self.assertEqual(len(self.fake.violations), 1)
        _post(f"{a}/v2/objects/people/records", {"data": {"values": {"email_addresses": ["alex.reyes@example.net"]}}})
        self.assertEqual(len(self.fake.violations), 1)

    def test_same_person_same_id(self):
        a = os.environ["QWELL_ATTIO_BASE"]
        _, r1 = _post(f"{a}/v2/objects/people/records", {"email": "dana.okafor@example.org"})
        _, r2 = _post(f"{a}/v2/objects/people/records", {"email": "Dana.Okafor@example.org"})
        self.assertEqual(r1["data"]["id"]["record_id"], r2["data"]["id"]["record_id"])


def _connectors():
    """Every connector class in app/integrations/: defined there, with plan() and push()."""
    try:
        pkg = importlib.import_module("app.integrations")
    except Exception:
        return None
    out = []
    for m in pkgutil.iter_modules(pkg.__path__):
        if m.name in ("base", "http", "google_auth") or m.name.startswith("_"):
            continue
        try:
            mod = importlib.import_module(f"app.integrations.{m.name}")
        except Exception:
            continue
        for obj in vars(mod).values():
            if (isinstance(obj, type) and obj.__module__ == mod.__name__
                    and callable(getattr(obj, "plan", None)) and callable(getattr(obj, "push", None))):
                out.append(obj)
    return out or None


def _action(change):
    return change.get("action") if isinstance(change, dict) else getattr(change, "action", None)


CONNECTORS = _connectors()


@unittest.skipUnless(CONNECTORS, "no connectors yet in app/integrations/ (classes with plan() and push())")
class Connectors(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._state = contract.STATE
        contract.STATE = Path(tempfile.mkdtemp(prefix="qwell-int-"))
        cls.srv = MockServer().start()
        cls.fake = FakeAPIs().start()
        # API mode needs A's Google/Attio clients (T60); until they exist, connectors run in file mode.
        import importlib.util
        cls.mode = "api" if importlib.util.find_spec("app.integrations.google_auth") else "file"
        cls.no_claude = umock.patch("shared.llm.ask", side_effect=RuntimeError("no Claude in integration tests"))
        cls.no_claude.start()
        cls._build_state()
        cls._run_sequence()

    @classmethod
    def tearDownClass(cls):
        cls.no_claude.stop()
        cls.fake.stop()
        cls.srv.stop()
        shutil.rmtree(contract.STATE, ignore_errors=True)
        contract.STATE = cls._state

    @classmethod
    def _build_state(cls):
        """The planted cases, built with the team's own code (rules only)."""
        cls.srv.clock("event_day")
        from app.checks.inbox import screen_inbox
        from app.core.extract import facts_from_message
        from app.core.memory import remember
        screen_inbox()
        with open(ROOT / "data/story/alex_timeline.jsonl") as fh:
            tl = {e["event_id"]: e for e in map(json.loads, fh)}
        alex = Person("P-ALEX", "Alex Reyes", "alex.reyes@example.net",
                      ids={"signup": "SU-ALEX", "volunteer": "V-ALEX", "donor": "D-ALEX"})
        facts = [f for e in ("AX-01", "AX-08", "AX-14") for f in facts_from_message("P-ALEX", tl[e])]
        remember(facts, person_seed=alex)
        for sid in ("SU-0009", "SU-0038"):
            s = mock.get(f"/org/signups/{sid}")
            remember([], person_seed=Person(sid, f"{s['first_name']} {s['last_name']}", s["email"], s.get("phone") or "",
                                            ids={"signup": sid}))
        gift = next((e for e in tl.values() if (e.get("refs") or {}).get("gift_ref") == "DEMO-AX-1201"), None)
        if gift:
            from app.gifts import ledger
            for _ in range(2):  # the platform export lists it twice
                ledger.add(ledger.parse_notice(gift["body"]))
            # the platform notice has no donor label or purpose; a person fills them in, then approves
            ledger.update(0, donor_label="Alex Reyes", purpose="General support (monthly gift)")
            ledger.approve(0)
        from app.contract import Draft
        from app.outbox import queue
        for purpose, subject in (("fundraising_appeals", "Our year-end appeal"), ("program_updates", "What's new at QWELL")):
            d = queue.queue_draft(Draft("", "P-ALEX", "alex.reyes@example.net", "email", purpose, subject,
                                        "Hi Alex, a short note from QWELL.", "integration test", "", f"IT-{purpose}"))
            if d.status == "pending":
                try:
                    queue.approve(d.draft_id)
                except Exception:
                    pass

    @classmethod
    def push_all(cls, apply=True):
        results = {}
        for c in CONNECTORS:
            try:
                results[c.__name__] = c().push(apply=apply)
            except Exception as e:  # a connector refusing (PAUSED, egress) is an outcome, not a crash
                results[c.__name__] = e
        return results

    @classmethod
    def _files(cls):
        root = contract.STATE / "integrations"
        return {str(f.relative_to(root)): f.read_bytes() for f in root.rglob("*")
                if f.is_file() and f.suffix != ".jsonl"} if root.exists() else {}

    @classmethod
    def _outputs(cls, before):
        """What a step produced: API writes plus new or changed files (path, system, text)."""
        out = [(c["path"], c["system"], json.dumps(c["body"], default=str)) for c in cls.fake.writes()]
        for path, data in cls._files().items():
            if before.get(path) != data:
                system = next((v for k, v in (("gmail", "gmail"), ("sheet", "google_sheets"), ("attio", "attio"),
                                              ("doc", "google_docs"), ("calendar", "google_calendar")) if k in path),
                              "file")
                out.append((path, system, data.decode("utf-8", "replace")))
        return out

    @classmethod
    def _run_sequence(cls):
        """Once, on fresh state: paused push, dry run, real push, second push. Tests read the snapshots."""
        from app.checks.egress import allowed
        snap = {}
        with umock.patch.dict(os.environ, {"QWELL_PAUSE": "1", "QWELL_INTEGRATIONS": cls.mode}):
            before = cls._files()
            cls.push_all()
            snap["paused"] = cls._outputs(before)
        cls.fake.reset()
        with umock.patch.dict(os.environ, {"QWELL_PAUSE": "", "QWELL_INTEGRATIONS": cls.mode}):
            before = cls._files()
            cls.push_all(apply=False)
            snap["dry"] = cls._outputs(before)
            cls.fake.reset()
            before = cls._files()
            cls.results = cls.push_all()
            snap["first"] = cls._outputs(before)
            snap["sends"] = list(cls.fake.sends)
            snap["violations"] = list(cls.fake.violations) + [
                {"path": p, "why": allowed(sysname, text)[1]} for p, sysname, text in snap["first"]
                if sysname != "file" and not allowed(sysname, text)[0]]
            cls.fake.reset()
            before = cls._files()
            cls.push_all()
            snap["second"] = cls._outputs(before)
            snap["replan"] = {c.__name__: [ch for ch in (c().plan(mock.get("/clock")["now"]) or [])
                                           if _action(ch) in ("create", "update")] for c in CONNECTORS}
        cls.snap = snap

    def bodies(self, system, path_has=""):
        return [text for path, sysname, text in self.snap["first"] if sysname == system and path_has in path]

    def need(self, system):
        if not self.bodies(system):
            self.skipTest(f"no connector writes to {system} yet")

    def test_every_connector_pushes_without_crashing(self):
        crashed = {k: repr(v) for k, v in self.results.items() if isinstance(v, Exception)}
        self.assertEqual(crashed, {}, f"mode={self.mode}")

    def test_paused_pushes_nothing(self):
        self.assertEqual(self.snap["paused"], [], "PAUSED must stop every push")

    def test_dry_run_writes_nothing(self):
        self.assertEqual(self.snap["dry"], [])

    def test_nothing_is_ever_sent_and_every_payload_passes_egress(self):
        self.assertEqual(self.snap["sends"], [], "Gmail is drafts only")
        self.assertEqual(self.snap["violations"], [])

    def test_rerun_is_idempotent(self):
        self.assertEqual(self.snap["second"], [], "a second push must change nothing")
        for name, changes in self.snap["replan"].items():
            self.assertEqual(changes, [], f"{name} wants to change things it already pushed")

    # ---------------------------------------------------------------- planted cases
    def test_su0009_and_su0038_are_one_attio_record(self):
        self.need("attio")
        dana = [b for b in self.bodies("attio", "people") if "dana.okafor@example.org" in json.dumps(b).lower()]
        self.assertEqual(len(dana), 1, "same person, emails differ only in capitals: one record")

    def test_alex_consent_in_the_crm_follows_the_pause(self):
        self.need("attio")
        alex = " ".join(json.dumps(b) for b in self.bodies("attio", "people") if "alex.reyes@example.net" in json.dumps(b))
        self.assertRegex(alex, r"consent_fundraising_appeals\W+(\w+\W+){0,3}paused")
        self.assertRegex(alex, r"consent_program_updates\W+(\w+\W+){0,3}(allowed|opted_in)")
        self.assertNotRegex(alex.lower(), r"survey|research")

    def test_alex_december_gift_is_one_sheet_row(self):
        self.need("google_sheets")
        rows = [line for path, sysname, text in self.snap["first"] if sysname == "google_sheets"
                and not path.endswith("_state.json") for line in re.split(r"\n|\],\s*\[", text)
                if re.match(r'\W*"?DEMO-AX-1201"?,', line.strip())]
        self.assertEqual(len(rows), 1, "listed twice in the export, one row in the sheet")

    def test_crisis_task_has_no_quote(self):
        self.need("attio")
        crisis = [b for b in self.bodies("attio") if "MSG024" in json.dumps(b)]
        self.assertTrue(crisis, "the crisis hand-off becomes a task for a person")
        self.assertFalse(any(re.search(r"feel safe|go back there", json.dumps(b), re.I) for b in crisis))


if __name__ == "__main__":
    unittest.main()
