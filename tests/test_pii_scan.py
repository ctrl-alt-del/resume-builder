"""Tests for the PII tripwire. The scanner must never echo a match.

This file holds no complete email, phone, key or token string: every vector the
scanner should catch is assembled at runtime from fragments, so testing the
tripwire does not put a PII-shaped literal into a tracked file. Reserved
placeholders (`example.com`, all-zero numbers, `555-01xx`) stay readable.
"""

import tempfile
import unittest
from pathlib import Path

from support import GOLDEN  # puts tools/ on sys.path

from pii_scan import phone_is_plausible, scan_paths, scan_text


def vector(*parts):
    """Join fragments at runtime; the source never holds the assembled string."""
    return "".join(parts)


EMAIL = vector("some", "one", "@", "corp-internal", ".cn")
LOOKALIKE = vector("a", "@", "example.com", ".evil.io")
PHONE = vector("+86 ", "138 ", "0000 ", "0000")
PLAUSIBLE = vector("138 ", "0000 ", "0000")
KEY_HEADER = vector("-----BEGIN ", "OPENSSH PRIVATE KEY", "-----")
CLOUD_KEY = vector("AKIA", "IOSFODNN7EXAMPLE")
TOKEN = vector("token: ", "ghp", "_0123456789abcdefghij", "ABCDEF")


def hits(text):
    return list(scan_text(text))


class EmailTests(unittest.TestCase):
    def test_plain_email_is_reported(self):
        self.assertEqual(hits(EMAIL + "\n"), [(1, "email")])

    def test_reserved_domains_are_allowed(self):
        self.assertEqual(hits("zhang.san@example.com and li.si@example.org\n"), [])

    def test_subdomain_of_a_reserved_domain_is_allowed(self):
        self.assertEqual(hits("a@mail.example.com\n"), [])

    def test_lookalike_domain_is_not_allowed(self):
        self.assertEqual(hits(LOOKALIKE + "\n"), [(1, "email")])


class PhoneTests(unittest.TestCase):
    def test_phone_is_reported(self):
        self.assertEqual(hits("手机 " + PHONE + "\n"), [(1, "phone")])

    def test_all_zero_placeholder_is_allowed(self):
        self.assertEqual(hits("电话 +86 000 0000 0000\n"), [])

    def test_reserved_555_number_is_allowed(self):
        self.assertEqual(hits("call 555-0100\n"), [])

    def test_iso_date_is_not_a_phone(self):
        self.assertEqual(hits("start: 2021-03-01\n"), [])
        self.assertEqual(hits("start: 2021-03\n"), [])

    def test_plausibility_helper(self):
        self.assertFalse(phone_is_plausible("2021-03-01"))
        self.assertFalse(phone_is_plausible("0000 0000"))
        self.assertFalse(phone_is_plausible("12345"))
        self.assertTrue(phone_is_plausible(PLAUSIBLE))


class SecretTests(unittest.TestCase):
    def test_private_key_header(self):
        self.assertEqual(hits(KEY_HEADER + "\n"), [(1, "private-key")])

    def test_cloud_key(self):
        self.assertEqual(hits(CLOUD_KEY + "\n"), [(1, "cloud-key")])

    def test_token(self):
        self.assertEqual(hits(TOKEN + "\n"), [(1, "token")])


class ScanTests(unittest.TestCase):
    def test_matched_value_is_never_returned(self):
        for _, kind in hits(EMAIL + "\n"):
            self.assertNotIn("@", kind)

    def test_scan_paths_reports_location_and_kind_only(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "note.md"
            path.write_text("line one\nreach me at " + EMAIL + "\n", encoding="utf-8")
            result = scan_paths([str(path)])
        self.assertEqual(result, [(str(path), 2, "email")])

    def test_scan_paths_skips_binary_files(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "blob.bin"
            path.write_bytes(b"\x00\x01" + EMAIL.encode("utf-8"))
            result = scan_paths([str(path)])
        self.assertEqual(result, [])

    def test_scan_paths_skips_local_only_directories(self):
        self.assertEqual(scan_paths(["user/profile/raw/note.md"]), [])

    def test_this_file_is_clean(self):
        self.assertEqual(scan_paths([__file__]), [])

    def test_golden_example_is_clean(self):
        paths = [str(path) for path in GOLDEN.rglob("*") if path.is_file()]
        self.assertEqual(scan_paths(paths), [])


if __name__ == "__main__":
    unittest.main()
