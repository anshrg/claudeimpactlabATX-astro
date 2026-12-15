"""T64: nothing private leaves for Attio or Google.   python -m unittest tests.test_egress -v  (offline)"""
import csv
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from app import contract
from app.checks.egress import EgressBlocked, allowed, handoff_task, require
from app.contract import ROOT, Handoff


def inbox(mid):
    with open(ROOT / "data/org-ops/inbox.jsonl") as fh:
        return next(json.loads(l) for l in fh if mid in l)


def first(path, col):
    with open(ROOT / path, newline="") as fh:
        return next(csv.DictReader(fh))[col]


class Egress(unittest.TestCase):
    def setUp(self):
        self._state = contract.STATE
        contract.STATE = Path(tempfile.mkdtemp(prefix="qwell-egress-"))

    def tearDown(self):
        shutil.rmtree(contract.STATE, ignore_errors=True)
        contract.STATE = self._state

    def no(self, system, payload, word):
        ok, why = allowed(system, payload)
        self.assertFalse(ok, payload)
        self.assertIn(word, why)

    def test_a_clean_person_record_passes(self):
        ok, why = allowed("attio", {"email": "alex.reyes@example.net", "name": "Alex Reyes",
                                    "availability_minutes_per_week": 15, "consent_fundraising_appeals": "paused",
                                    "notes": [{"source_id": "AX-08", "quote": "about 15 minutes a week"}]})
        self.assertTrue(ok, why)

    def test_unknown_system_and_gmail_send_refused(self):
        self.no("slack", {"text": "hi"}, "allowlist")
        self.no("gmail", {"action": "send", "to": "clayton@example.org"}, "nothing is ever sent")
        self.assertTrue(allowed("gmail", {"action": "drafts.create", "to": "clayton@example.org"})[0])

    def test_member_ref_never_leaves(self):
        self.no("google_sheets", {"member_ref": "x"}, "member_ref")
        ref = first("data/privacy/redemptions.csv", "member_ref")
        self.no("google_docs", {"row": f"redeemed by {ref}"}, "member_ref")

    def test_survey_answers_and_fields_never_leave(self):
        self.no("google_docs", {"cell": "DEMO_PRIVATE_0001"}, "survey marker")
        self.no("attio", {"loneliness_score": 3}, "survey field")
        with open(ROOT / "data/privacy/survey_free_text.jsonl") as fh:
            text = json.loads(fh.readline())["text"]
        if len(text) >= 20:
            self.no("google_docs", {"note": f"someone wrote: {text}"}, "survey answer")

    def test_research_stays_out_of_the_relationship_record(self):
        ax15 = "No action needed. I just wanted to say I filled out the GREATER wellbeing survey."
        self.no("attio", {"note": ax15}, "relationship record")
        ok, why = allowed("attio", {"email": "su0056@example.org", "skills": ["research", "fact-checking"],
                                    "notes": [{"source_id": "SU-0056", "quote": "Research and fact-checking."}]})
        self.assertTrue(ok, f"research as a skill is fine (T81): {why}")
        self.assertTrue(allowed("google_docs", {"digest": "Wellbeing research program: no change"})[0])

    def test_crisis_stays_with_a_person(self):
        msg = inbox("MSG024")
        self.no("attio", {"note": msg["body"]}, "crisis")
        h = Handoff("MSG024", "crisis", "ops_lead", "May be in crisis", "MSG024", "I don't feel safe.", True)
        self.no("attio", {"kind": h.kind, "owner_role": h.owner_role, "quote": h.quote}, "summary only")

    def test_every_inbox_handoff_can_leave_as_a_summary_task(self):
        from app.checks.inbox import screen_inbox
        with mock.patch.dict(os.environ, {"QWELL_PAUSE": "1"}):
            screen_inbox()
        hs = contract.load("handoffs")
        self.assertTrue(hs)
        for h in hs:
            task = handoff_task(h)
            ok, why = allowed("attio", task)
            self.assertTrue(ok, f"{h.source_id}: {why}")
            self.assertNotIn("@", json.dumps(task))
            self.assertNotIn("quote", task)
        crisis = handoff_task(next(h for h in hs if h.kind == "crisis"))
        self.assertTrue(crisis["urgent"])
        self.assertIn("988", crisis["body"])

    def test_addresses(self):
        dnc = first("data/fundraising/do_not_contact.csv", "email")
        self.no("attio", {"email": dnc}, "do-not-contact")
        self.no("attio", {"email": "someone@gmail.com"}, "isn't a fake or sandbox")
        with mock.patch.dict(os.environ, {"QWELL_SANDBOX_EMAILS": "clayton.sandbox@gmail.com"}):
            self.assertTrue(allowed("gmail", {"action": "drafts.create", "to": "clayton.sandbox@gmail.com"})[0])
        scam = inbox("MSG029")
        self.no("attio", {"from": scam["from_email"]}, "inbox sender")

    def test_require_raises(self):
        with self.assertRaises(EgressBlocked):
            require("attio", {"member_ref": "x"})
        payload = {"email": "alex.reyes@example.net"}
        self.assertIs(require("attio", payload), payload)


if __name__ == "__main__":
    unittest.main()
