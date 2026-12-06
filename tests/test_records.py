"""Tests for the frontmatter parser and the profile loader."""

import unittest
from pathlib import Path

from support import CAPABILITY, GOLDEN, PERSON, ROLE, profile_dir  # puts tools/ on sys.path

import records


class FrontmatterTests(unittest.TestCase):
    def parse(self, text):
        data, _ = records.parse_frontmatter(text, "example.md")
        return data

    def test_parses_bilingual_pair(self):
        data = self.parse(PERSON)
        self.assertEqual(data["kind"], "person")
        self.assertEqual(data["name"], {"zh": "张三", "en": "Zhang San"})

    def test_parses_inline_list(self):
        data = self.parse(CAPABILITY)
        self.assertEqual(data["audience_fit"], ["fund:hard-tech"])

    def test_parses_block_list_of_mappings(self):
        data = self.parse(ROLE)
        self.assertEqual(len(data["achievements"]), 1)
        self.assertEqual(data["achievements"][0]["id"], "a1")
        self.assertEqual(data["achievements"][0]["status"], "confirmed")

    def test_parses_block_list_of_scalars(self):
        data = self.parse(
            "---\n"
            "evidence:\n"
            "  - roles/example-tech-2021.md#a1\n"
            "  - projects/payment-gateway.md#o1\n"
            "---\n"
        )
        self.assertEqual(
            data["evidence"],
            ["roles/example-tech-2021.md#a1", "projects/payment-gateway.md#o1"],
        )

    def test_quoted_scalar_is_still_a_string(self):
        data = self.parse("---\ntier: '985'\n---\n")
        self.assertEqual(data["tier"], "985")

    def test_comments_and_blank_lines_are_ignored(self):
        data = self.parse("---\n# leading comment\n\nkind: person\n\n# trailing\n---\n")
        self.assertEqual(data, {"kind": "person"})

    def test_rejects_tabs(self):
        with self.assertRaises(records.RecordError):
            self.parse("---\nkind:\tperson\n---\n")

    def test_rejects_missing_frontmatter(self):
        with self.assertRaises(records.RecordError):
            self.parse("# just a heading\n")

    def test_rejects_unclosed_frontmatter(self):
        with self.assertRaises(records.RecordError):
            self.parse("---\nkind: person\n")

    def test_rejects_block_scalar(self):
        with self.assertRaises(records.RecordError):
            self.parse("---\nnote: |\n  folded\n---\n")

    def test_rejects_duplicate_keys(self):
        with self.assertRaises(records.RecordError):
            self.parse("---\nkind: person\nkind: role\n---\n")

    def test_rejects_runaway_nesting(self):
        with self.assertRaises(records.RecordError):
            self.parse("---\na:\n  b:\n    c:\n      d:\n        e: too deep\n---\n")

    def test_body_is_preserved(self):
        text = "---\nkind: person\n---\n\n自由文本，不解析。\n"
        data, body = records.parse_frontmatter(text, "example.md")
        self.assertEqual(data["kind"], "person")
        self.assertIn("自由文本", body)


class ProfileTests(unittest.TestCase):
    def test_golden_profile_loads_without_errors(self):
        profile = records.load_profile(GOLDEN)
        self.assertEqual(profile.errors, [])
        self.assertEqual(len(profile.records), 12)
        self.assertTrue(profile.synthetic)

    def test_anchors_come_from_items(self):
        profile = records.load_profile(GOLDEN)
        role = profile.by_path("roles/example-tech-2021.md")
        self.assertIn("a1", role.anchors())

    def test_kind_must_match_its_directory(self):
        files = {"person.md": PERSON, "roles/example-tech-2021.md": ROLE.replace("kind: role", "kind: project")}
        with profile_dir(files) as root:
            profile = records.load_profile(root)
        self.assertTrue(profile.errors)
        self.assertIn("kind", profile.errors[0])

    def test_missing_person_record_is_reported(self):
        files = {"roles/example-tech-2021.md": ROLE}
        with profile_dir(files) as root:
            profile = records.load_profile(root)
        self.assertTrue(any("person.md" in error for error in profile.errors))

    def test_synthetic_flag_is_inferred_from_the_path(self):
        with profile_dir({"person.md": PERSON}, under="user") as root:
            profile = records.load_profile(root)
        self.assertFalse(profile.synthetic)


class RankTests(unittest.TestCase):
    def test_text_and_numbers_both_work(self):
        self.assertEqual(records.rank_of({"rank": 3}), 3)
        self.assertEqual(records.rank_of({"rank": "3"}), 3)

    def test_out_of_range_or_noise_is_none(self):
        for value in (0, 21, "high", True, None, "3.5"):
            self.assertIsNone(records.rank_of({"rank": value}), value)


if __name__ == "__main__":
    unittest.main()
