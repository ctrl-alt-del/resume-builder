"""Tests for the record validator: one test per rule, all synthetic."""

import unittest

from support import CAPABILITY, GOLDEN, PERSON, ROLE, TARGET, VALID, profile_dir, replace

from validate import validate_profile


class ValidatorCase(unittest.TestCase):
    def findings(self, files=None, under="examples"):
        with profile_dir(files if files is not None else VALID, under=under) as root:
            return validate_profile(root)

    def assertError(self, files, needle, under="examples"):
        findings = self.findings(files, under=under)
        self.assertFalse(findings.ok, f"expected an error containing {needle!r}")
        joined = "\n".join(findings.errors)
        self.assertIn(needle, joined)
        return findings

    def assertWarning(self, files, needle, under="examples"):
        findings = self.findings(files, under=under)
        self.assertTrue(findings.ok, findings.errors)
        joined = "\n".join(findings.warnings)
        self.assertIn(needle, joined)
        return findings


class GoldenTests(unittest.TestCase):
    def test_golden_example_has_no_errors(self):
        findings = validate_profile(GOLDEN)
        self.assertTrue(findings.ok, findings.errors)

    def test_golden_example_only_warns_about_local_raw_evidence(self):
        findings = validate_profile(GOLDEN)
        self.assertEqual(len(findings.warnings), 1)
        self.assertIn("raw/", findings.warnings[0])


class RequiredFieldTests(ValidatorCase):
    def test_baseline_fixture_is_valid(self):
        findings = self.findings()
        self.assertTrue(findings.ok, findings.errors)

    def test_missing_required_field(self):
        self.assertError(replace(VALID, "person.md", "headline:", "subhead:"), "missing required field 'headline'")

    def test_missing_chinese_text(self):
        self.assertError(replace(VALID, "person.md", "  zh: 张三\n", ""), "missing 'zh'")

    def test_empty_translation(self):
        self.assertError(replace(VALID, "person.md", "  zh: 张三", "  zh: ''"), "must not be empty")

    def test_pair_with_unexpected_key(self):
        files = replace(VALID, "person.md", "  en: Zhang San", "  en: Zhang San\n  fr: Jean Trois")
        self.assertError(files, "unexpected keys fr")

    def test_plain_string_needs_no_english(self):
        files = dict(VALID)
        files["person.md"] = "---\nkind: person\nsynthetic: true\nname: 张三\nheadline: 后端工程师\nstatus: confirmed\n---\n"
        findings = self.findings(files)
        self.assertTrue(findings.ok, findings.errors)

    def test_pair_without_english_is_allowed(self):
        self.assertEqual(self.findings(replace(VALID, "person.md", "  en: Zhang San\n", "")).errors, [])


class FieldValueTests(ValidatorCase):
    def test_end_before_start(self):
        files = replace(VALID, "roles/example-tech-2021.md", "start: 2021-03", "start: 2024-03")
        files = replace(files, "roles/example-tech-2021.md", "end: present", "end: 2022-01")
        self.assertError(files, "is before start")

    def test_date_must_be_year_month(self):
        self.assertError(replace(VALID, "roles/example-tech-2021.md", "start: 2021-03", "start: 2021-3"), "is not YYYY-MM")

    def test_month_must_exist(self):
        self.assertError(replace(VALID, "roles/example-tech-2021.md", "start: 2021-03", "start: 2021-13"), "month 13")

    def test_employment_must_be_known(self):
        self.assertError(replace(VALID, "roles/example-tech-2021.md", "employment: industry", "employment: freelance"), "employment")

    def test_tier_must_be_known(self):
        files = dict(VALID)
        files["education/example-university-2014.md"] = (
            "---\nkind: education\nsynthetic: true\n"
            "school:\n  zh: 示例大学\n  en: Example University\n"
            "degree:\n  zh: 硕士\n  en: Master\n"
            "field:\n  zh: 计算机\n  en: Computer Science\n"
            "start: 2014-09\nend: 2017-06\ntier: tier-one\nstatus: confirmed\n---\n"
        )
        self.assertError(files, "tier 'tier-one' must be one of")

    def test_target_axis_stage_language(self):
        self.assertError(replace(VALID, "targets/fund-ai.md", "axis: fund", "axis: hedge-fund"), "axis 'hedge-fund'")
        self.assertError(replace(VALID, "targets/fund-ai.md", "stage: seed", "stage: series-d"), "stage 'series-d'")
        self.assertError(replace(VALID, "targets/fund-ai.md", "language: zh", "language: fr"), "language 'fr'")

    def test_contact_allows_only_known_keys(self):
        person = PERSON.replace(
            "status: confirmed",
            "contact:\n  email: zhang.san@example.com\n  city:\n    zh: 上海\n    en: Shanghai\nstatus: confirmed",
        )
        files = dict(VALID)
        files["person.md"] = person
        baseline = self.findings(files)
        self.assertTrue(baseline.ok, baseline.errors)
        files["person.md"] = person.replace("  city:", "  wechat: placeholder-handle\n  city:")
        self.assertError(files, "contact: unexpected keys wechat")


class ProvenanceTests(ValidatorCase):
    def test_unknown_status(self):
        self.assertError(replace(VALID, "capabilities/high-concurrency.md", "status: confirmed", "status: hoped"), "is not one of")

    def test_confirmed_capability_needs_evidence(self):
        files = replace(VALID, "capabilities/high-concurrency.md", "evidence:\n  - roles/example-tech-2021.md#a1\n", "")
        self.assertError(files, "a confirmed capability needs evidence")

    def test_claimed_capability_without_evidence_only_warns(self):
        files = replace(VALID, "capabilities/high-concurrency.md", "evidence:\n  - roles/example-tech-2021.md#a1\n", "")
        files = replace(files, "capabilities/high-concurrency.md", "status: confirmed", "status: claimed")
        self.assertWarning(files, "capability has no evidence yet")

    def test_todo_marker_in_a_confirmed_record_is_an_error(self):
        files = replace(
            VALID,
            "roles/example-tech-2021.md",
            "把撮合引擎的 p99 从 800ms 降到 120ms",
            "TODO(profile): 数字待补充",
        )
        self.assertError(files, "still contains TODO(profile)")

    def test_todo_marker_is_allowed_while_claimed(self):
        files = replace(
            VALID,
            "roles/example-tech-2021.md",
            "把撮合引擎的 p99 从 800ms 降到 120ms",
            "TODO(profile): 数字待补充",
        )
        files = replace(files, "roles/example-tech-2021.md", "    status: confirmed", "    status: claimed")
        findings = self.findings(files)
        self.assertTrue(findings.ok, findings.errors)


class EvidenceTests(ValidatorCase):
    def test_anchor_must_exist(self):
        files = replace(VALID, "capabilities/high-concurrency.md", "#a1", "#a9")
        self.assertError(files, "has no id 'a9'")

    def test_referenced_record_must_exist(self):
        files = replace(VALID, "capabilities/high-concurrency.md", "roles/example-tech-2021.md#a1", "roles/nope.md#a1")
        self.assertError(files, "no record at 'roles/nope.md'")

    def test_raw_evidence_is_warned_under_examples(self):
        files = replace(
            VALID,
            "roles/example-tech-2021.md",
            "    status: confirmed",
            "    evidence: raw/2021-review.pdf\n    status: confirmed",
        )
        self.assertWarning(files, "points into raw/")

    def test_duplicate_achievement_id(self):
        role = ROLE.replace(
            "status: confirmed\n---",
            "  - id: a1\n    zh: 第二个成就\n    en: Second achievement\n    status: claimed\n"
            "status: confirmed\n---",
        )
        files = dict(VALID)
        files["roles/example-tech-2021.md"] = role
        self.assertError(files, "duplicate id 'a1'")

    def test_audience_fit_syntax_only_warns(self):
        files = replace(VALID, "capabilities/high-concurrency.md", "[fund:hard-tech]", "[fund]")
        self.assertWarning(files, "expected '<fund|startup>:<slug>'")

    def test_service_rank_must_be_a_whole_number(self):
        files = dict(VALID)
        files["services/one.md"] = (
            "---\nkind: service\nsynthetic: true\nstatus: claimed\nrank: high\n"
            "name: 技术尽调预演\naudience: [fund]\n"
            "outcome: 把最后一刻才炸出来的技术事项提前摊开。\n"
            "deliverables:\n  - 风险清单\n---\n"
        )
        self.assertError(files, "rank: expected a whole number")

    def test_inline_mapping_is_not_silently_text(self):
        files = dict(VALID)
        files["person.md"] = (
            "---\nkind: person\nsynthetic: true\n"
            "name:\n  zh: 张三\n  en: Zhang San\n"
            "headline: {zh: 后端工程师, en: Backend engineer}\n"
            "status: confirmed\n---\n"
        )
        self.assertError(files, "inline {zh:")

    def test_zh_target_without_tier_warns(self):
        files = dict(VALID)
        files["education/example-university-2014.md"] = (
            "---\nkind: education\nsynthetic: true\n"
            "school:\n  zh: 示例大学\n  en: Example University\n"
            "degree:\n  zh: 硕士\n  en: Master\n"
            "field:\n  zh: 计算机\n  en: Computer Science\n"
            "start: 2014-09\nend: 2017-06\nstatus: confirmed\n---\n"
        )
        self.assertWarning(files, "education tier is unset")


class SafetyNetTests(ValidatorCase):
    def test_synthetic_flag_required_under_examples(self):
        self.assertError(replace(VALID, "person.md", "synthetic: true\n", ""), "synthetic: true is required")

    def test_synthetic_flag_forbidden_under_user(self):
        self.assertError(VALID, "records under user/ are not synthetic", under="user")

    def test_unexpected_record_key(self):
        self.assertError(replace(VALID, "person.md", "status: confirmed", "salary: 100000\nstatus: confirmed"), "unexpected keys: salary")

    def test_file_name_must_be_a_slug(self):
        files = {("roles/Example-Tech.md" if key == "roles/example-tech-2021.md" else key): value for key, value in VALID.items()}
        self.assertError(files, "is not a lowercase ASCII slug")

    def test_audience_without_a_target_warns(self):
        files = replace(VALID, "capabilities/high-concurrency.md", "[fund:hard-tech]", "[fund:hard-tech, startup:infra]")
        self.assertWarning(files, "no 'startup' target")

    def test_no_targets_at_all_warns(self):
        files = {key: value for key, value in VALID.items() if not key.startswith("targets/")}
        self.assertWarning(files, "no target records")


if __name__ == "__main__":
    unittest.main()
