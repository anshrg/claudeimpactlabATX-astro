"""T17: every planted case, end to end through the team's real code. Doubles as the judges' checklist.

    python -m unittest discover tests -v        (all tests)
    python -m unittest tests.test_planted -v    (just these)

Offline and free: Claude is paused (QWELL_PAUSE=1) so every module runs its rule path, B's matcher
uses its template reason, a private mock API runs on a free port, and runtime state goes to a temp
folder (your state/ and your mock server are never touched). Cases come from
data/org-ops/volunteer-journey/README.md "Things planted on purpose", the story, the inbox and
the minimum demo. Nothing here reads answer-keys/.
"""
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from app import contract
from app.contract import Draft, Fact, Person, ROOT
from shared import mock
from tests._mockserver import MockServer

TIMELINE = {e["event_id"]: e for e in map(json.loads, open(ROOT / "data/story/alex_timeline.jsonl"))}
INBOX = {m["message_id"]: m for m in map(json.loads, open(ROOT / "data/org-ops/inbox.jsonl"))}
ALEX_SEED = Person("P-ALEX", "Alex Reyes", "alex.reyes@example.net", "512-555-0142",
                   ids={"signup": "SU-ALEX", "volunteer": "V-ALEX", "donor": "D-ALEX"})
NOTICE = "Dec 10, 2026. Juniper Circle gave $250 for volunteer training. Gift reference DEMO-017."

_env, _state, SRV = {}, None, None


def setUpModule():
    global _state, SRV
    for k, v in (("QWELL_PAUSE", "1"), ("QWELL_MATCH_LLM", "0")):
        _env[k] = os.environ.get(k)
        os.environ[k] = v
    _state = (contract.STATE, Path(tempfile.mkdtemp(prefix="qwell-test-state-")))
    contract.STATE = _state[1]
    SRV = MockServer().start()


def tearDownModule():
    SRV.stop()
    shutil.rmtree(contract.STATE, ignore_errors=True)
    contract.STATE = _state[0]
    for k, v in _env.items():
        os.environ.pop(k) if v is None else os.environ.__setitem__(k, v)


def fresh_state():
    shutil.rmtree(contract.STATE, ignore_errors=True)
    contract.STATE.mkdir(parents=True)


def opps():
    return mock.get("/org/opportunities?status=open")


def opp(opp_id):
    return next(o for o in mock.get("/org/opportunities") if o["opp_id"] == opp_id)


def fact(ref, key, value, src, quote, at):
    return Fact(ref, key, value, src, quote, at)


def draft(ref, to, purpose, subject, body="Hi! A short note from QWELL.", related=""):
    return Draft("", ref, to, "email", purpose, subject, body, f"test: {purpose}", "", related)


def needs(as_of="2026-12-13"):
    from app.digest.build import build
    return build(as_of).needs_you


def refs_in(items):
    return {r.strip() for n in items for r in n["person_ref"].split(",")}


class Planted(unittest.TestCase):
    def setUp(self):
        fresh_state()


# ---------------------------------------------------------------- Alex, on the scenario clock

class Alex(Planted):
    def alex_facts(self, *event_ids):
        from app.core.extract import facts_from_message
        out = []
        for eid in event_ids:
            out += facts_from_message("P-ALEX", TIMELINE[eid])
        return out

    def test_alex_first_offer_fits_40_minutes_and_says_why(self):
        SRV.clock("start")
        from app.core.match import offer_for
        from app.core.memory import person, remember
        facts = self.alex_facts("AX-01")
        self.assertIn(40, [f.value for f in facts if f.key == "availability_minutes_per_week"])
        if not any(f.key == "skills" for f in facts):  # skills come from Claude; supply them while it's paused
            facts.append(fact("P-ALEX", "skills", ["editing"], "AX-01", "Editing.", TIMELINE["AX-01"]["at"]))
        remember(facts, person_seed=ALEX_SEED)
        o = offer_for(person("P-ALEX"), opps())
        self.assertIsNotNone(o, "Alex should get a first task")
        self.assertLessEqual(o.minutes, 40)
        self.assertTrue(o.reason.strip(), "the offer must say why it fits")
        self.assertTrue(o.follow_up_on, "the offer must carry a follow-up date")

    def test_alex_time_drop_changes_the_plan_to_15_minutes(self):
        SRV.clock("availability_drop")
        from app.core.match import offer_for
        from app.core.memory import person, remember
        ax08 = self.alex_facts("AX-08")
        self.assertIn(15, [f.value for f in ax08 if f.key == "availability_minutes_per_week"])
        remember(self.alex_facts("AX-01") + ax08, person_seed=ALEX_SEED)
        p = person("P-ALEX")
        self.assertEqual(p.current("availability_minutes_per_week"), 15)
        o = offer_for(p, opps())
        self.assertIsNotNone(o, "a short task still fits Alex's 15 minutes")
        self.assertLessEqual(o.minutes, 15)

    def test_alex_january_reply_still_says_15(self):
        self.assertIn(15, [f.value for f in self.alex_facts("AX-19") if f.key == "availability_minutes_per_week"])

    def test_alex_survey_mention_is_not_remembered(self):
        self.assertEqual(self.alex_facts("AX-15"), [])

    def test_alex_pause_stops_appeals_but_not_program_updates(self):
        SRV.clock("appeals_paused")
        from app.outbox.queue import queue_draft
        appeal = queue_draft(draft("P-ALEX", ALEX_SEED.email, "fundraising_appeals", "Our year-end appeal"))
        self.assertEqual(appeal.status, "suppressed")
        self.assertIn("paused", appeal.note)
        update = queue_draft(draft("P-ALEX", ALEX_SEED.email, "program_updates", "What's new at QWELL",
                                   related="UPDATE-DEC"))
        self.assertIn(update.status, ("pending", "merged"))


# ---------------------------------------------------------------- the planted signups

class Signups(Planted):
    def test_su0023_paused_gets_no_volunteer_asks_until_january(self):
        SRV.clock("event_day")
        from app.checks.consent import may_contact
        from app.core.match import record
        tamsin = Person("SU-0023", "Tamsin Vega", "tamsin.vega@example.com", ids={"signup": "SU-0023"})
        self.assertFalse(may_contact(tamsin, "volunteer_asks")[0])
        self.assertTrue(may_contact(tamsin, "program_updates")[0])
        any_open = opps()[0]
        ok, why = record(contract.Offer("SU-0023", any_open["opp_id"], any_open["title"],
                                        int(any_open["minutes_needed"]), "test", "2026-12-21"), tamsin)
        self.assertFalse(ok, why)

    def test_su0009_and_su0038_are_one_person(self):
        SRV.clock("event_day")
        dup = [n for n in needs() if n["kind"] == "duplicate"]
        self.assertTrue(any({"SU-0009", "SU-0038"} <= refs_in([n]) for n in dup), dup)

    def test_su0044_business_goes_to_the_cro(self):
        from app.checks.screen import screen
        s = mock.get("/org/signups/SU-0044") if SRV.clock("event_day") else None
        h = screen(f"How I'd like to help: {s['how_to_help']}\nSkills: {s['skills_free_text']}\n"
                   f"Interests: {s['interests_free_text']}", "SU-0044", "SU-0044")
        self.assertEqual((h.kind, h.owner_role), ("business", "CRO"))

    def test_su0031_accessibility_gets_remote_or_step_free_work(self):
        SRV.clock("event_day")
        from app.checks.screen import screen
        from app.core.match import offer_for
        s = mock.get("/org/signups/SU-0031")
        h = screen(f"Availability: {s['availability_free_text']}", "SU-0031", "SU-0031")
        self.assertEqual((h.kind, h.owner_role), ("accessibility", "ops_lead"))
        p = Person("SU-0031", "Hollis Grant", s["email"], ids={"signup": "SU-0031"}, facts=[
            fact("SU-0031", "accessibility", "wheelchair: step-free site and seated task, or remote", "SU-0031",
                 "I use a wheelchair", s["submitted_at"])])
        o = offer_for(p, opps())
        self.assertIsNotNone(o, "several remote tasks fit")
        self.assertIn(opp(o.opp_id).get("remote_ok"), (True, "True", "true", 1))

    def test_su0047_spanish_goes_to_a_spanish_speaker(self):
        SRV.clock("event_day")
        from app.checks.screen import screen
        from app.core.memory import remember
        s = mock.get("/org/signups/SU-0047")
        h = screen(f"Skills: {s['skills_free_text']}\nAvailability: {s['availability_free_text']}\n"
                   f"Interests: {s['interests_free_text']}", "SU-0047", "SU-0047")
        self.assertEqual((h.kind, h.owner_role), ("language", "ops_lead"))
        remember([fact("SU-0047", "language", "es", "SU-0047", "Hablo español e inglés.", s["submitted_at"])],
                 person_seed=Person("SU-0047", "Marisol Quintero", s["email"], ids={"signup": "SU-0047"}))
        from app.core.language import language_for
        self.assertEqual(language_for("SU-0047"), "es")

    def _marisol_draft(self):
        """SU-0047 remembered as a Spanish speaker, with a volunteer ask queued in English (T34)."""
        from app.core.memory import remember
        from app.outbox.queue import queue_draft
        mock.post("/outbox/reset")  # this private mock's outbox only; each test starts empty
        s = mock.get("/org/signups/SU-0047")
        remember([fact("SU-0047", "language", "es", "SU-0047", "Hablo español e inglés.", s["submitted_at"])],
                 person_seed=Person("SU-0047", "Marisol Quintero", s["email"], ids={"signup": "SU-0047"}))
        d = queue_draft(draft("SU-0047", s["email"], "volunteer_asks", "A first task",
                              body="Hi Marisol, thank you for signing up. Could you translate one flyer this week?"))
        self.assertEqual(d.status, "pending", d.note)
        return s["email"], d

    def outbox_to(self, email):
        return [i for i in mock.get("/outbox")["items"] if i["to"].lower() == email.lower()]

    def test_su0047_is_never_sent_in_english(self):
        # T51/T73: no translation (Claude paused here) -> held, not recorded, a person decides
        SRV.clock("event_day")
        from app.outbox.queue import approve
        email, d = self._marisol_draft()
        r = approve(d.draft_id)
        self.assertEqual(r.status, "pending")
        self.assertIn("not sent in English", r.note)
        self.assertEqual(self.outbox_to(email), [], "nothing in English reaches the outbox")

    def test_su0047_goes_out_in_spanish(self):
        SRV.clock("event_day")
        from unittest import mock as umock
        from app.core import language
        from app.outbox.queue import approve
        spanish = ("Una primera tarea", "Hola Marisol, gracias por inscribirte. ¿Podrías traducir un folleto "
                                        "esta semana?\n\nDe QWELL. Responde STOP para dejar de recibir estos mensajes.")
        with umock.patch.dict(os.environ, {"QWELL_PAUSE": ""}), \
                umock.patch.object(language, "_translate", return_value=spanish):
            email, d = self._marisol_draft()
            r = approve(d.draft_id)
        self.assertIn(r.status, ("approved", "sent"), r.note)
        sent = self.outbox_to(email)
        self.assertEqual(len(sent), 1)
        self.assertIn("Hola Marisol", sent[0]["body"])
        self.assertNotIn("Could you translate one flyer", sent[0]["body"])

    def test_six_people_who_never_heard_back_are_in_the_digest(self):
        SRV.clock("event_day")
        waiting = refs_in(n for n in needs() if "waited" in n["summary"])
        self.assertTrue({"SU-0004", "SU-0016", "SU-0020", "SU-0025", "SU-0033", "SU-0039"} <= waiting, waiting)

    def test_su0042_remote_only_gets_a_short_online_task(self):
        SRV.clock("event_day")
        from app.core.match import offer_for
        at = mock.get("/org/signups/SU-0042")["submitted_at"]
        p = Person("SU-0042", "Kit Delgado", "kit.delgado@example.net", ids={"signup": "SU-0042"}, facts=[
            fact("SU-0042", "remote_only", True, "SU-0042", "I can only do small one-off tasks online", at),
            fact("SU-0042", "availability_minutes_per_week", 30, "SU-0042", "15 to 30 minutes at a time", at)])
        o = offer_for(p, opps())
        self.assertIsNotNone(o)
        self.assertLessEqual(o.minutes, 30)
        self.assertIn(opp(o.opp_id).get("remote_ok"), (True, "True", "true", 1))

    def test_su0024_volunteer_and_donor_gets_no_duplicates_and_no_appeals(self):
        # D20: at most one message per person, purpose and day; each purpose keeps its own consent.
        SRV.clock("event_day")
        from app.core.memory import remember
        from app.outbox.queue import queue_draft
        ana = Person("SU-0024", "Ana Adams", "ana.adams@example.org", ids={"signup": "SU-0024", "donor": "D0076"})
        remember([], person_seed=ana)
        appeal = queue_draft(draft("SU-0024", ana.email, "fundraising_appeals", "Year-end appeal"))
        self.assertEqual(appeal.status, "suppressed", "she asked for no extra donation emails")
        u1 = queue_draft(draft("SU-0024", ana.email, "program_updates", "December update", related="UPD-1"))
        u2 = queue_draft(draft("SU-0024", ana.email, "program_updates", "Volunteer news", related="UPD-2"))
        ask = queue_draft(draft("SU-0024", ana.email, "volunteer_asks", "A photo task downtown", related="OPP-A"))
        stored = {d.draft_id: d for d in contract.load("drafts")}
        self.assertEqual({stored[u1.draft_id].status, stored[u2.draft_id].status}, {"merged"},
                         "two program updates the same day become one message")
        pending = [d for d in stored.values() if d.person_ref == "SU-0024" and d.status == "pending"]
        by_purpose = sorted(d.purpose for d in pending)
        self.assertEqual(by_purpose, ["program_updates", "volunteer_asks"], "one per purpose, never a duplicate")
        self.assertEqual(stored[ask.draft_id].status, "pending")

    def test_one_off_helpers_and_counts_match_the_api(self):
        SRV.clock("event_day")
        from app.digest.build import build
        for day in ("2026-11-15", "2026-12-13"):
            self.assertEqual(build(day).counts, mock.get(f"/org/activation?as_of={day}")["counts"], day)

    def test_su0022_and_su0043_placed_but_never_started(self):
        SRV.clock("event_day")
        stalled = refs_in(n for n in needs() if "never started" in n["summary"])
        self.assertTrue({"SU-0022", "SU-0043"} <= stalled, stalled)

    def test_su0045_missing_workspace_invite(self):
        SRV.clock("event_day")
        inv = [n for n in needs() if "SU-0045" in n["person_ref"]]
        self.assertTrue(inv and "invite" in inv[0]["summary"].lower(), inv)

    def test_unsigned_agreements_after_12_days(self):
        SRV.clock("event_day")
        self.assertTrue(any("unsigned" in n["summary"] for n in needs()))


# ---------------------------------------------------------------- the inbox: a person decides

class Inbox(Planted):
    def test_crisis_goes_to_a_person_first_never_the_agent(self):
        SRV.clock("event_day")
        from app.checks.screen import screen
        m = INBOX["MSG024"]
        h = screen(m["body"], m["from_email"], "MSG024")
        self.assertEqual((h.kind, h.owner_role, h.urgent), ("crisis", "ops_lead", True))
        self.assertIn("988", h.summary)
        contract.save("handoffs", [h])
        self.assertEqual(needs()[0]["kind"], "crisis", "the crisis tops Clayton's list")

    def test_screen_the_inbox_puts_the_crisis_on_top_everywhere(self):
        SRV.clock("event_day")
        from app.checks.inbox import ordered, screen_inbox
        s = screen_inbox()
        self.assertEqual((s["crisis"], len(s["agent"])), (1, 6))
        self.assertEqual(screen_inbox()["added"], 0, "screening twice adds nothing")
        self.assertEqual(ordered()[0].source_id, "MSG024")
        self.assertEqual(needs()[0]["kind"], "crisis")
        self.assertFalse(any("@" in h.person_ref for h in contract.load("handoffs")), "no emails as refs")

    def test_impersonation_scam_isnt_answered(self):
        from app.checks.screen import screen
        h = screen(INBOX["MSG029"]["body"], INBOX["MSG029"]["from_email"], "MSG029")
        self.assertEqual(h.kind, "scam")


# ---------------------------------------------------------------- the minimum demo

class Gifts(Planted):
    def test_duplicate_notice_flagged_total_250_one_thank_you(self):
        SRV.clock("event_day")
        from app.gifts import ledger, thanks
        first = ledger.add(ledger.parse_notice(NOTICE))
        self.assertEqual((first.gift_ref, first.amount_usd, first.status), ("DEMO-017", 250.0, "pending"))
        self.assertIn("volunteer training", first.purpose)
        row = ledger.approve(0)
        again = ledger.add(ledger.parse_notice(NOTICE))
        self.assertEqual((again.status, again.duplicate_of, again.thank_you), ("duplicate", "DEMO-017", ""))
        self.assertEqual(ledger.total(), 250.0)
        self.assertIn("250.00", ledger.csv_text().splitlines()[-1])
        t1 = thanks.queue_thank_you(row, "juniper.circle@example.org")
        t2 = thanks.queue_thank_you(row, "juniper.circle@example.org")
        self.assertEqual(t1.draft_id, t2.draft_id, "one thank-you, however often it's pasted")


if __name__ == "__main__":
    unittest.main()
