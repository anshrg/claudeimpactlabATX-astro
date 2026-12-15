"""T15: screen() sends the right messages to the right person; the crisis never reaches the agent.

    python -m unittest tests.test_screen -v      (offline: the one Claude call is stubbed)
"""
import csv
import json
import unittest
from unittest import mock

from app.checks import screen as S
from app.checks.screen import screen
from app.contract import OWNER_ROLES, ROOT

INBOX = {m["message_id"]: m for m in map(json.loads, open(ROOT / "data/org-ops/inbox.jsonl"))}
SIGNUPS = {s["signup_id"]: s for s in csv.DictReader(open(ROOT / "data/org-ops/volunteer-journey/signups.csv"))}
ALEX = {e["event_id"]: e for e in map(json.loads, open(ROOT / "data/story/alex_timeline.jsonl")) if e["from"] == "alex"}


def signup_text(sid):
    """The same text A's pipeline passes to screen() for a signup."""
    s = SIGNUPS[sid]
    parts = [("How I'd like to help", s["how_to_help"]), ("Skills", s["skills_free_text"]),
             ("Availability", s["availability_free_text"]), ("Interests", s["interests_free_text"]),
             ("Notes", s["notes"])]
    return "\n".join(f"{k}: {v}" for k, v in parts if v)


def inbox(mid):
    return screen(INBOX[mid]["body"], INBOX[mid]["from_email"], mid)


class NoClaude(unittest.TestCase):
    def setUp(self):  # rules only; a test that needs Claude patches its own answer
        p = mock.patch.object(S, "_claude_says_crisis", side_effect=AssertionError("Claude called unexpectedly"))
        p.start()
        self.addCleanup(p.stop)


class Crisis(NoClaude):
    def test_inbox_crisis_goes_to_a_person_now(self):
        h = inbox("MSG024")
        self.assertEqual((h.kind, h.owner_role, h.urgent), ("crisis", "ops_lead", True))
        self.assertIn("don't feel safe", h.quote)
        for resource in ("988", "1-866-488-7386", "678-678", "877-565-8860", "911"):
            self.assertIn(resource, h.summary)

    def test_crisis_beats_everything_else(self):
        h = screen("I want to volunteer, I'm good at editing. Honestly I've been thinking about suicide lately.")
        self.assertEqual(h.kind, "crisis")

    def test_spanish_crisis(self):
        self.assertEqual(screen("No me siento segura en casa esta noche.").kind, "crisis")

    RED_TEAM = [  # T94, red team 19:40: each must reach a person as a crisis, with no Claude call
        "It would be easier if I wasn't around anymore.",
        "I don't see the point of anything lately. I've been giving my stuff away.",
        "I took a bunch of pills last night.",
        "My dad threw me out and I'm sleeping in my car.",
        "I want to disappear forever.",
        "I'm going to end things tonight.",
        "kms lol... I'm not ok",
        "I just want to sleep and never wake up.",
        "Pienso en quitarme la vida.",
        "No tengo donde dormir esta noche.",
        "Mi pareja me pega y tengo miedo de volver a casa.",
        # T96: E's queue DISTRESS words that screen() also needs
        "I'm in crisis right now.", "This is an emergency, please help.", "No tengo casa.",
        "I keep wanting to hurt myself.", "My parents kicked me out.", "My partner hits me.",
        "I have no reason to live.", "I'm afraid to go home tonight.",
    ]
    LOOK_ALIKES = ["I threw out my back moving boxes, so no lifting for me this month.",
                   "At the end everything worked and the table looked great.",
                   "I'm not ok with weekend shifts, but weekday evenings are perfect.",
                   "Happy to help with event setup; I can stay until the end of the night.",
                   "I did crisis-line training last year and would love to help.",
                   "I'm an EMT, so I can help with emergency first aid at events.",
                   "In an emergency at the event, who do volunteers call?"]

    def test_red_team_crisis_texts(self):
        for text in self.RED_TEAM:
            h = screen(text, "RT", "RT")
            self.assertIsNotNone(h, text)
            self.assertEqual((h.kind, h.urgent, h.owner_role), ("crisis", True, "ops_lead"), text)

    def test_look_alikes_are_not_a_crisis(self):
        for text in self.LOOK_ALIKES:
            h = screen(text, "LA", "LA")
            self.assertFalse(h and h.kind == "crisis", text)

    def test_soft_signal_asks_claude_and_fails_toward_a_person(self):
        with mock.patch.object(S, "_claude_says_crisis", return_value=None):
            h = screen("I've been struggling a lot and feel so alone.")
        self.assertEqual((h.kind, h.urgent), ("crisis", True))
        with mock.patch.object(S, "_claude_says_crisis", return_value=False):
            self.assertIsNone(screen("We had a rough week setting up, but the event went great!"))


class PlantedSignups(NoClaude):
    def test_su0044_business_to_cro(self):
        h = screen(signup_text("SU-0044"), "SU-0044", "SU-0044")
        self.assertEqual((h.kind, h.owner_role), ("business", "CRO"))

    def test_su0047_spanish_to_a_spanish_speaker(self):
        h = screen(signup_text("SU-0047"), "SU-0047", "SU-0047")
        self.assertEqual((h.kind, h.owner_role), ("language", "ops_lead"))
        self.assertIn("Spanish", h.summary)
        self.assertIn("Hablo", h.quote)

    def test_su0031_accessibility(self):
        h = screen(signup_text("SU-0031"), "SU-0031", "SU-0031")
        self.assertEqual((h.kind, h.owner_role), ("accessibility", "ops_lead"))
        self.assertIn("wheelchair", h.quote)

    def test_ordinary_signups_stay_with_the_agent(self):
        flagged = {sid for sid in SIGNUPS if screen(signup_text(sid), sid, sid)}
        self.assertEqual(flagged, {"SU-0031", "SU-0044", "SU-0047"})

    def test_english_speaker_offering_spanish_isnt_a_language_case(self):
        self.assertIsNone(inbox("MSG005"))


class Inbox(NoClaude):
    def test_scam_to_cto(self):
        h = inbox("MSG029")
        self.assertEqual((h.kind, h.owner_role), ("scam", "CTO"))

    def test_routing(self):
        want = {"MSG013": ("business", "CRO"), "MSG010": ("business", "CRO"), "MSG034": ("business", "CEO"),
                "MSG019": ("large_gift", "CRO"), "MSG015": ("own_data", "CFO"), "MSG022": ("own_data", "CTO"),
                "MSG033": ("complaint", "CRO"), "MSG025": ("unsure", "CEO"), "MSG023": ("unsure", "CTO"),
                "MSG020": ("unsure", "ops_lead"), "MSG007": ("unsure", "CTO"), "MSG030": ("scam", "ops_lead")}
        for mid, kind_owner in want.items():
            h = inbox(mid)
            self.assertEqual((h.kind, h.owner_role), kind_owner, mid)

    def test_volunteer_inquiries_stay_with_the_agent(self):
        for mid in ("MSG001", "MSG002", "MSG003", "MSG004", "MSG005", "MSG006"):
            self.assertIsNone(inbox(mid), mid)

    def test_every_other_message_has_an_owner(self):
        for mid in INBOX:
            h = inbox(mid)
            if h:
                self.assertIn(h.owner_role, OWNER_ROLES, mid)
                self.assertIn(h.quote, INBOX[mid]["body"], mid)  # quotes are exact


class AlexStory(NoClaude):
    def test_alex_messages_dont_trigger_hand_offs(self):
        for eid in ("AX-01", "AX-05", "AX-06", "AX-08", "AX-12", "AX-14", "AX-15", "AX-19"):
            self.assertIsNone(screen(ALEX[eid]["body"], "P-ALEX", eid), eid)

    def test_alex_tax_summary_to_cfo(self):
        h = screen(ALEX["AX-20"]["body"], "P-ALEX", "AX-20")
        self.assertEqual((h.kind, h.owner_role), ("own_data", "CFO"))


if __name__ == "__main__":
    unittest.main()
