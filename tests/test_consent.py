"""T16: may_contact() honours consent per purpose, as of the scenario clock.

    python -m unittest tests.test_consent -v
"""
import unittest

from app.checks.consent import check, may_contact
from app.contract import Fact, Person
from tests._mockserver import MockServer

ALEX = Person("P-ALEX", "Alex Reyes", "alex.reyes@example.net",
              ids={"signup": "SU-ALEX", "volunteer": "V-ALEX", "donor": "D-ALEX"})
TAMSIN = Person("SU-0023", "Tamsin Vega", "tamsin.vega@example.com", ids={"signup": "SU-0023"})
ANA = Person("SU-0024", "Ana Adams", "ana.adams@example.org", ids={"signup": "SU-0024"})


class Consent(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = MockServer().start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.stop()

    # Alex: pauses appeals on Dec 8, keeps program updates
    def test_alex_before_pause_has_no_appeal_consent(self):
        self.srv.clock("start")
        ok, why = may_contact(ALEX, "fundraising_appeals")
        self.assertFalse(ok, why)
        self.assertTrue(may_contact(ALEX, "program_updates")[0])

    def test_alex_pause_stops_appeals_not_program_updates(self):
        self.srv.clock("appeals_paused")
        ok, why = may_contact(ALEX, "fundraising_appeals")
        self.assertFalse(ok)
        self.assertIn("paused", why)
        self.assertIn("AX-14", why)
        ok, why = may_contact(ALEX, "program_updates")
        self.assertTrue(ok, why)
        self.assertFalse(why.startswith("warning"), why)

    def test_alex_pause_still_holds_in_january(self):
        self.srv.clock("tax_summary_request")
        self.assertFalse(may_contact(ALEX, "fundraising_appeals")[0])
        self.assertTrue(may_contact(ALEX, "program_updates")[0])

    # SU-0023: no volunteer asks until January; other purposes untouched
    def test_su0023_paused_until_january(self):
        self.srv.clock("2026-11-13T09:00:00-06:00")
        ok, why = may_contact(TAMSIN, "volunteer_asks")
        self.assertFalse(ok)
        self.assertIn("Jan 1, 2027", why)
        self.assertTrue(may_contact(TAMSIN, "program_updates")[0])
        self.assertTrue(may_contact(TAMSIN, "event_invites")[0])

    def test_su0023_allowed_again_in_january(self):
        self.srv.clock("2027-01-02T09:00:00-06:00")
        ok, why = may_contact(TAMSIN, "volunteer_asks")
        self.assertTrue(ok, why)
        self.assertIn("pause ended", why)

    # SU-0024: the person's form beats donors.csv's older opt-in
    def test_su0024_words_beat_donor_record(self):
        self.srv.clock("event_day")
        r = check(ANA, "fundraising_appeals")
        self.assertFalse(r["ok"])
        self.assertIn("didn't tick", r["reason"])
        self.assertIn("overrides an older record", r["reason"])
        self.assertTrue(may_contact(ANA, "program_updates")[0])

    def test_su0024_fact_quote_is_shown(self):
        self.srv.clock("event_day")
        ana = Person(ANA.person_ref, ANA.name, ANA.email, ids=ANA.ids, facts=[
            Fact("SU-0024", "contact_pause", "fundraising_appeals", "SU-0024",
                 "please don't send me extra donation emails", "2026-10-11T09:30:00-05:00")])
        ok, why = may_contact(ana, "fundraising_appeals")
        self.assertFalse(ok)
        self.assertIn("please don't send me extra donation emails", why)

    # Do-not-contact: every purpose, even a reply; businesses too (only in the CSV)
    def test_dnc_blocks_every_purpose(self):
        self.srv.clock("event_day")
        avery = Person("D0052", "Avery Young", "avery.young@example.net", ids={"donor": "D0052"})
        for purpose in ("fundraising_appeals", "program_updates", "event_invites", "direct_reply"):
            ok, why = may_contact(avery, purpose)
            self.assertFalse(ok, purpose)
            self.assertIn("do-not-contact", why)

    def test_dnc_business_from_local_list(self):
        self.srv.clock("event_day")
        shop = Person("B0047", "Moss & Honey", "hello@moss-and-honey.example")
        self.assertFalse(may_contact(shop, "program_updates")[0])

    # No record: appeals need an opt-in (D09); other purposes pass with a warning
    def test_no_record_appeals_blocked(self):
        self.srv.clock("event_day")
        vol = Person("V0001", "Ana Anderson", "ana.anderson@example.net", ids={"volunteer": "V0001"})
        r = check(vol, "fundraising_appeals")
        self.assertFalse(r["ok"])
        self.assertEqual(r["rule"], "no_record_appeals")
        self.assertTrue(may_contact(vol, "volunteer_asks")[0])

    def test_no_record_other_purpose_warns(self):
        self.srv.clock("event_day")
        donor = Person("D0001", "Darnell Watson", "darnell.watson@example.org", ids={"donor": "D0001"})
        ok, why = may_contact(donor, "volunteer_asks")
        self.assertTrue(ok)
        self.assertTrue(why.startswith("warning:"), why)

    # The clock decides: D0409 says appeals are fine again on Jan 5
    def test_resume_after_pause_follows_clock(self):
        drew = Person("D0409", "Drew Campbell", "drew.campbell@example.net", ids={"donor": "D0409"})
        self.srv.clock("event_day")
        self.assertFalse(may_contact(drew, "fundraising_appeals")[0])
        self.srv.clock("2027-01-06T09:00:00-06:00")
        self.assertTrue(may_contact(drew, "fundraising_appeals")[0])

    # A fact from the future (after the clock) doesn't count yet
    def test_future_fact_ignored(self):
        self.srv.clock("start")
        v = Person("V0001", "Ana Anderson", "ana.anderson@example.net", ids={"volunteer": "V0001"}, facts=[
            Fact("V0001", "contact_pause", "program_updates", "MSG-X", "please stop the newsletter",
                 "2026-12-20T10:00:00-06:00")])
        self.assertTrue(may_contact(v, "program_updates")[0])
        self.srv.clock("2026-12-21T09:00:00-06:00")
        ok, why = may_contact(v, "program_updates")
        self.assertFalse(ok)
        self.assertIn("please stop the newsletter", why)

    def test_unknown_purpose_refused(self):
        self.srv.clock("start")
        self.assertFalse(may_contact(ALEX, "marketing")[0])


if __name__ == "__main__":
    unittest.main()
