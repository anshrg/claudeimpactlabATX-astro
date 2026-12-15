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
    try:
        base = importlib.import_module("app.integrations.base")
        pkg = importlib.import_module("app.integrations")
    except Exception:
        return None
    for m in pkgutil.iter_modules(pkg.__path__):
        if m.name not in ("base", "http", "google_auth") and not m.name.startswith("_"):
            try:
                importlib.import_module(f"app.integrations.{m.name}")
            except Exception:
                pass
    out, todo = [], list(getattr(base, "Connector", object).__subclasses__())
    while todo:
        c = todo.pop()
        todo += c.__subclasses__()
        out.append(c)
    return out or None


def _action(change):
    return change.get("action") if isinstance(change, dict) else getattr(change, "action", None)


CONNECTORS = _connectors()


@unittest.skipUnless(CONNECTORS, "no connectors yet: app/integrations/base.py (T60) and its Connector subclasses")
class Connectors(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._state = contract.STATE
        contract.STATE = Path(tempfile.mkdtemp(prefix="qwell-int-"))
        cls.srv = MockServer().start()
        cls.fake = FakeAPIs().start()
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
    def _run_sequence(cls):
        """Once, on fresh state: paused push, dry run, real push, second push. Tests read the snapshots."""
        snap = {}
        with umock.patch.dict(os.environ, {"QWELL_PAUSE": "1"}):
            cls.push_all()
        snap["paused"] = cls.fake.writes()
        cls.fake.reset()
        with umock.patch.dict(os.environ, {"QWELL_PAUSE": ""}):
            cls.push_all(apply=False)
            snap["dry"] = cls.fake.writes()
            cls.fake.reset()
            cls.push_all()
            snap["first"] = list(cls.fake.calls)
            snap["sends"], snap["violations"] = list(cls.fake.sends), list(cls.fake.violations)
            cls.fake.reset()
            cls.push_all()
            snap["second"] = cls.fake.writes()
            snap["replan"] = {c.__name__: [ch for ch in (c().plan(mock.get("/clock")["now"]) or [])
                                           if _action(ch) in ("create", "update")] for c in CONNECTORS}
        cls.snap = snap

    def bodies(self, system, path_has=""):
        return [c["body"] for c in self.snap["first"]
                if c["method"] != "GET" and c["system"] == system and path_has in c["path"]]

    def need(self, system):
        if not self.bodies(system):
            self.skipTest(f"no connector writes to {system} yet")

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
        dana = [b for b in self.bodies("attio", "/people") if "dana.okafor@example.org" in json.dumps(b).lower()]
        self.assertEqual(len(dana), 1, "same person, emails differ only in capitals: one record")

    def test_alex_consent_in_the_crm_follows_the_pause(self):
        self.need("attio")
        alex = " ".join(json.dumps(b) for b in self.bodies("attio", "/people") if "alex.reyes@example.net" in json.dumps(b))
        self.assertRegex(alex, r"consent_fundraising_appeals\W+(\w+\W+){0,3}paused")
        self.assertRegex(alex, r"consent_program_updates\W+(\w+\W+){0,3}(allowed|opted_in)")
        self.assertNotRegex(alex.lower(), r"survey|research")

    def test_alex_december_gift_is_one_sheet_row(self):
        self.need("google_sheets")
        self.assertEqual(" ".join(json.dumps(b) for b in self.bodies("google_sheets")).count("DEMO-AX-1201"), 1)

    def test_crisis_task_has_no_quote(self):
        self.need("attio")
        crisis = [b for b in self.bodies("attio") if "MSG024" in json.dumps(b)]
        self.assertTrue(crisis, "the crisis hand-off becomes a task for a person")
        self.assertFalse(any(re.search(r"feel safe|go back there", json.dumps(b), re.I) for b in crisis))


if __name__ == "__main__":
    unittest.main()
