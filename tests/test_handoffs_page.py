"""Hand-offs page: crisis card on top, privacy breach right after it, no addresses.  (T33, D23)

    python -m unittest tests.test_handoffs_page -v     (offline; temp state)
"""
import os
import re
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from app import contract
from app.contract import Handoff


class HandoffsPage(unittest.TestCase):
    def setUp(self):
        self._state = contract.STATE
        contract.STATE = Path(tempfile.mkdtemp(prefix="qwell-ho-"))

    def tearDown(self):
        shutil.rmtree(contract.STATE, ignore_errors=True)
        contract.STATE = self._state

    def test_privacy_breach_shows_after_the_crisis_with_the_protocol(self):
        from app.checks.inbox import ordered, screen_inbox
        from app.views import handoffs
        with mock.patch.dict(os.environ, {"QWELL_PAUSE": "1"}):
            screen_inbox()
        items = contract.load("handoffs") + [Handoff(
            "P-ALEX", "privacy", "CEO", "Privacy: a survey/research detail from AX-15 was found in this person's "
            "record and removed on 2026-12-10. 0 approved messages since. Director: decide whether to tell the "
            "person; the agent will not contact them.", "AX-15", "", True)]
        contract.save("handoffs", items)
        self.assertEqual([h.kind for h in ordered()[:2]], ["crisis", "privacy"])
        html = handoffs.render({})
        self.assertLess(html.find("Possible crisis"), html.find("privacy breach"))
        self.assertIn("Privacy breach protocol", html)
        self.assertIn("The agent never contacts them", html)
        self.assertIsNone(re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", html), "no email addresses on the page")


if __name__ == "__main__":
    unittest.main()
