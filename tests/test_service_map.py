"""Tests for the service-menu renderer."""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from support import PERSON, ROLE, profile_dir

import raster
import records
import service_map

SERVICE = """---
kind: service
status: claimed
synthetic: true
name: 技术尽调预演
audience: [fund]
timing: 投前 4–6 周
outcome: 把最后一刻才炸出来的技术事项，提前变成一张清单。
deliverables:
  - 风险清单：代码与 IP、依赖许可证、架构扩展性
  - 每项对交易节奏与估值的影响
form: 专题评估
evidence:
  - roles/example-tech-2021.md#a1
---
"""


def build(files, audience=None):
    with profile_dir(files) as root:
        profile = records.load_profile(root)
        with contextlib.redirect_stderr(io.StringIO()):
            return service_map.build(profile, audience)


class GoldenServiceMenu(unittest.TestCase):
    def setUp(self):
        self.page, self.groups, self.missing = build(
            {"person.md": PERSON, "roles/example-tech-2021.md": ROLE, "services/diligence.md": SERVICE}
        )

    def test_builds_without_warnings(self):
        self.assertEqual(self.missing, [])

    def test_page_is_svg_in_html(self):
        self.assertIn("<!DOCTYPE html>", self.page)
        self.assertIn("<svg", self.page)

    def test_shows_the_service_name_and_payload(self):
        self.assertIn("技术尽调预演", self.page)
        self.assertIn("风险清单", self.page)
        self.assertIn("专题评估", self.page)

    def test_never_shows_an_evidence_count(self):
        self.assertNotIn("凭据", self.page)

    def test_carries_the_inference_disclaimer(self):
        self.assertIn("需要本人确认", self.page)

    def test_groups_by_reader_and_labels_it(self):
        self.assertEqual(list(self.groups), ["fund"])
        self.assertIn("给基金", self.page)

    def test_person_name_never_rendered(self):
        self.assertNotIn("张三", self.page)

    def test_font_stack_is_attribute_safe(self):
        self.assertIn("&quot;PingFang SC&quot;", self.page)


class Filtering(unittest.TestCase):
    def test_audience_filter_drops_the_other_reader(self):
        startup = SERVICE.replace("audience: [fund]", "audience: [startup]")
        page, groups, _ = build(
            {"person.md": PERSON, "roles/example-tech-2021.md": ROLE,
             "services/diligence.md": SERVICE, "services/growth.md": startup},
            audience="fund",
        )
        self.assertEqual(list(groups), ["fund"])
        self.assertIn("技术尽调预演", page)
        self.assertNotIn("growth", page)

    def test_service_for_both_readers_appears_twice_but_once_per_group(self):
        both = SERVICE.replace("audience: [fund]", "audience: [fund, startup]")
        _, groups, _ = build(
            {"person.md": PERSON, "roles/example-tech-2021.md": ROLE, "services/diligence.md": both}
        )
        self.assertEqual(sorted(groups), ["fund", "startup"])
        self.assertEqual(len(groups["fund"]), 1)
        self.assertEqual(len(groups["startup"]), 1)

    def test_broken_evidence_is_reported_not_raised(self):
        broken = SERVICE.replace("roles/example-tech-2021.md#a1", "roles/example-tech-2021.md#a9")
        _, _, missing = build(
            {"person.md": PERSON, "roles/example-tech-2021.md": ROLE, "services/diligence.md": broken}
        )
        self.assertEqual(len(missing), 1)
        self.assertIn("#a9", missing[0])

    def test_one_page_per_reader_axis(self):
        page, groups, _ = build(
            {"person.md": PERSON, "roles/example-tech-2021.md": ROLE, "services/diligence.md": SERVICE}
        )
        self.assertNotIn("给创始人", page)


class EmptyProfile(unittest.TestCase):
    def test_empty_menu_says_so(self):
        page, groups, _ = build({"person.md": PERSON})
        self.assertEqual(groups, {})
        self.assertIn("还没有 services/ 记录", page)

    def test_main_without_services_exits_1(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "examples" / "profile"
            root.mkdir(parents=True)
            (root / "person.md").write_text(PERSON.replace("synthetic: true", ""), encoding="utf-8")
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(service_map.main([str(root)]), 1)


class BriefShareCard(unittest.TestCase):
    def build_brief(self, files):
        with profile_dir(files) as root:
            profile = records.load_profile(root)
            with contextlib.redirect_stderr(io.StringIO()):
                return service_map.build(profile, brief=True)

    def test_keeps_name_and_promise_only(self):
        page, _, _ = self.build_brief(
            {"person.md": PERSON, "roles/example-tech-2021.md": ROLE, "services/diligence.md": SERVICE}
        )
        self.assertIn("技术尽调预演", page)
        self.assertIn("把最后一刻才炸出来的技术事项", page)
        self.assertNotIn("风险清单", page)
        self.assertNotIn("专题评估", page)
        self.assertNotIn("投前 4–6 周", page)

    def test_is_still_the_tree(self):
        page, _, _ = self.build_brief(
            {"person.md": PERSON, "roles/example-tech-2021.md": ROLE, "services/diligence.md": SERVICE}
        )
        self.assertIn("可承接的服务", page)
        self.assertIn("给基金", page)
        self.assertGreaterEqual(page.count("<path d=\"M "), 2)

    def test_carries_the_person_so_a_forwarded_image_makes_sense(self):
        page, _, _ = self.build_brief(
            {"person.md": PERSON, "roles/example-tech-2021.md": ROLE, "services/diligence.md": SERVICE}
        )
        self.assertIn("张三", page)
        self.assertIn("后端工程师，专注高并发交易系统", page)

    def test_shows_every_service_not_just_three(self):
        files = {"person.md": PERSON, "roles/example-tech-2021.md": ROLE}
        for index in range(1, 5):
            files[f"services/s{index}.md"] = SERVICE.replace("技术尽调预演", f"服务{index}")
        page, groups, _ = self.build_brief(files)
        self.assertEqual(len(groups["fund"]), 4)
        for index in range(1, 5):
            self.assertIn(f"服务{index}", page)

    def test_rank_still_decides_the_order(self):
        files = {
            "person.md": PERSON,
            "roles/example-tech-2021.md": ROLE,
            "services/late.md": SERVICE.replace("技术尽调预演", "第二名").replace(
                "status: claimed", "status: claimed\nrank: 2"
            ),
            "services/first.md": SERVICE.replace("技术尽调预演", "第一名").replace(
                "status: claimed", "status: claimed\nrank: 1"
            ),
        }
        page, _, _ = self.build_brief(files)
        self.assertLess(page.index("第一名"), page.index("第二名"))


if __name__ == "__main__":
    unittest.main()


class PngOutput(unittest.TestCase):
    def setUp(self):
        if not raster.available():
            self.skipTest("no SVG rasteriser on this machine")

    def test_png_and_svg_are_written(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "out" / "services.png"
            with profile_dir(
                {"person.md": PERSON, "roles/example-tech-2021.md": ROLE,
                 "services/diligence.md": SERVICE}
            ) as root:
                with contextlib.redirect_stdout(io.StringIO()):
                    code = service_map.main([str(root), "--png", str(target)])
            self.assertEqual(code, 0)
            self.assertEqual(target.read_bytes()[:8], b"\x89PNG\r\n\x1a\n")
            self.assertTrue(target.with_suffix(".svg").exists())
