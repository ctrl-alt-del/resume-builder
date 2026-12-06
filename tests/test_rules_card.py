"""Tests for the generated rules card: the tables and the copies must agree."""

import tempfile
import unittest
from pathlib import Path

from support import TOOLS  # noqa: F401  (puts tools/ on sys.path)

import rules_card
from validate import REQUIRED, TEXT


class RulesCardTests(unittest.TestCase):
    def test_both_copies_match_the_validator_tables(self):
        self.assertEqual(rules_card.problems(), [])

    def test_card_lists_every_required_field(self):
        card = rules_card.render_card()
        for kind, names in REQUIRED.items():
            for name in names:
                self.assertIn(f"`{name}`", card, f"{kind} requires {name} but the card omits it")

    def test_card_lists_every_text_field(self):
        card = rules_card.render_card()
        for kind, names in TEXT.items():
            for name in names:
                self.assertIn(f"`{name}`", card, f"{kind} text field {name} missing")

    def test_doc_block_exists(self):
        text = rules_card.DOC.read_text(encoding="utf-8")
        self.assertIn(rules_card.BEGIN, text)
        self.assertIn(rules_card.END, text)

    def test_stale_card_is_reported(self):
        with tempfile.TemporaryDirectory() as temporary:
            stale = Path(temporary) / "rules-card.md"
            stale.write_text("out of date\n", encoding="utf-8")
            original = rules_card.CARD
            rules_card.CARD = stale
            try:
                problems = rules_card.problems()
            finally:
                rules_card.CARD = original
            self.assertTrue(any("stale" in problem for problem in problems), problems)

    def test_doc_without_markers_is_an_error(self):
        with self.assertRaises(SystemExit):
            rules_card.render_doc("# no markers here\n")


if __name__ == "__main__":
    unittest.main()
