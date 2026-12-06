"""Tests for the capability-graph renderer."""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from support import GOLDEN, PERSON, CAPABILITY, profile_dir

import graph
import records


def golden():
    return records.load_profile(GOLDEN)


def page_for(files, target=None):
    with profile_dir(files) as root:
        return graph.build(records.load_profile(root), target)


def profile_with(capability):
    return {"person.md": PERSON, "capabilities/high-concurrency.md": capability}


class GoldenGraph(unittest.TestCase):
    def setUp(self):
        self.profile = golden()
        self.page, self.capabilities, self.evidence, self.edges, self.missing = graph.build(self.profile)

    def test_builds_without_errors(self):
        self.assertEqual(self.profile.errors, [])
        self.assertEqual(self.missing, [])
        self.assertEqual(len(self.capabilities), 3)
        self.assertEqual(len(self.edges), 4)

    def test_page_is_svg_in_html(self):
        self.assertIn("<!DOCTYPE html>", self.page)
        self.assertIn("<svg", self.page)
        for name in ("高并发系统设计", "支付系统", "技术尽调判断"):
            self.assertIn(name, self.page)

    def test_person_is_never_rendered(self):
        person = self.profile.person
        self.assertIsNotNone(person)
        self.assertIn("张三", str(person.get("name")))
        self.assertNotIn("张三", self.page)

    def test_claim_capability_is_dashed_and_labelled(self):
        self.assertIn("断言", self.page)
        self.assertEqual(self.page.count('stroke-dasharray="6 5"'), 1)

    def test_unconfirmed_evidence_draws_a_dashed_edge(self):
        # payment-systems has two claimed evidence items; diligence one.
        paths = self.page.split("<path")[1:]
        dashed = [path for path in paths if 'stroke-dasharray="5 5"' in path.split("/>")[0]]
        self.assertEqual(len(dashed), 3)

    def test_confirmed_edge_stays_solid(self):
        # high-concurrency points at a confirmed achievement: exactly one path
        # in the whole page has no dash.
        paths = [chunk for chunk in self.page.split("<path") if "C " in chunk]
        solid = [chunk for chunk in paths if "stroke-dasharray" not in chunk]
        self.assertEqual(len(solid), 1)

    def test_target_filter_keeps_only_matching_capabilities(self):
        page, capabilities, evidence, edges, missing = graph.build(self.profile, "fund:hard-tech")
        self.assertEqual(missing, [])
        self.assertEqual(len(capabilities), 2)
        self.assertIn("高并发系统设计", page)
        self.assertIn("技术尽调判断", page)
        self.assertNotIn("支付系统", page)


class BrokenRecords(unittest.TestCase):
    def test_orphan_capability_is_drawn_as_claim(self):
        files = profile_with(CAPABILITY.replace("evidence:\n  - roles/example-tech-2021.md#a1\n", ""))
        page, capabilities, evidence, edges, missing = page_for(files)
        self.assertEqual(missing, [])
        self.assertEqual(len(edges), 0)
        self.assertEqual(len(capabilities), 1)
        self.assertIn("断言", page)

    def test_missing_evidence_is_reported_but_rendered(self):
        files = profile_with(CAPABILITY.replace("roles/example-tech-2021.md#a1", "roles/nope.md#a1"))
        page, capabilities, evidence, edges, missing = page_for(files)
        self.assertEqual(len(capabilities), 1)
        self.assertEqual(edges, [])
        self.assertEqual(len(missing), 1)
        self.assertIn("roles/nope.md#a1", missing[0])

    def test_text_is_escaped(self):
        files = profile_with(CAPABILITY.replace("高并发系统设计", "<b>& 高并发"))
        page, *_ = page_for(files)
        self.assertIn("&lt;b&gt;&amp; 高并发", page)
        self.assertNotIn("<b>", page)


class CommandLine(unittest.TestCase):
    def test_writes_the_requested_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "map.html"
            with contextlib.redirect_stdout(io.StringIO()):
                code = graph.main([str(GOLDEN), "--out", str(out)])
            self.assertEqual(code, 0)
            self.assertTrue(out.exists())
            self.assertTrue(out.read_text(encoding="utf-8").startswith("<!DOCTYPE html>"))

    def test_refuses_a_profile_with_parse_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "profile"
            (root / "capabilities").mkdir(parents=True)
            (root / "capabilities" / "bad.md").write_text(
                "---\nkind: capability\n\tname: nope\n---\n", encoding="utf-8"
            )
            with contextlib.redirect_stderr(io.StringIO()) as err:
                code = graph.main([str(root), "--out", str(Path(tmp) / "map.html")])
            self.assertEqual(code, 1)
            self.assertIn("graph:", err.getvalue())

    def test_refuses_a_profile_without_capabilities(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "profile"
            root.mkdir()
            (root / "person.md").write_text(PERSON, encoding="utf-8")
            with contextlib.redirect_stderr(io.StringIO()) as err:
                code = graph.main([str(root), "--out", str(Path(tmp) / "map.html")])
            self.assertEqual(code, 1)
            self.assertIn("no capability records", err.getvalue())


if __name__ == "__main__":
    unittest.main()
