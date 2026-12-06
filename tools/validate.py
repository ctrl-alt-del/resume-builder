"""Validate profile records against schema v0.

Standard library only. Reads files, writes nothing, touches no network.

    python3 tools/validate.py examples/golden

Exit code 0 when the records are valid (warnings allowed), 1 when they are not.
Every message names the file and, where the parser can tell, the line.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from records import (  # noqa: E402
    DATE_RE,
    EMPLOYMENTS,
    RANK_MAX,
    RANK_MIN,
    SLUG_RE,
    STATUSES,
    TODO_MARKER,
    RecordError,
    load_profile,
    rank_of,
)

AXES = ("fund", "startup")
STAGES = ("angel", "seed", "pre-a", "a", "b", "c", "na")
LANGUAGES = ("zh", "en")
TIERS = ("c9", "985", "211", "double-first-class", "overseas", "other")

REQUIRED = {
    "person": ("name", "headline"),
    "role": ("org", "title", "start", "end", "employment"),
    "education": ("school", "degree", "field", "start", "end"),
    "project": ("name", "role", "start", "end"),
    "capability": ("name",),
    "service": ("name", "audience", "outcome", "deliverables"),
    "target": ("name", "axis", "stage", "language"),
}

# Fields that may be written as a plain string or as a {zh, en} pair. The
# Chinese half is the record; the English half is optional until an English
# target exists (see docs/schema-v0.md).
TEXT = {
    "person": ("name", "headline"),
    "role": ("org", "title"),
    "education": ("school", "degree", "field"),
    "project": ("name", "role"),
    "capability": ("name",),
    "service": ("name", "outcome", "timing", "form"),
    "target": ("name",),
}

COMMON_KEYS = {"kind", "synthetic", "status", "note", "source"}
EXTRA_KEYS = {
    "person": {"locale", "contact"},
    "role": {"employment", "start", "end", "achievements"},
    "education": {"tier", "start", "end", "gpa"},
    "project": {"start", "end", "outcomes"},
    "capability": {"evidence", "audience_fit"},
    "service": {"audience", "deliverables", "timing", "form", "evidence", "rank"},
    "target": {"axis", "sector", "stage", "language"},
}
ITEM_KEYS = {"id", "zh", "en", "evidence", "metric", "status", "note"}
CONTACT_KEYS = {"email", "phone", "city"}


class Findings:
    def __init__(self):
        self.errors = []
        self.warnings = []

    def error(self, path, message):
        self.errors.append(f"{path}: {message}")

    def warn(self, path, message):
        self.warnings.append(f"{path}: {message}")

    @property
    def ok(self):
        return not self.errors


def _is_pair(value):
    return isinstance(value, dict) and set(value) == {"zh", "en"}


def _nonempty(value):
    return isinstance(value, str) and value.strip() != ""


def _todo_fields(value, prefix=""):
    """Paths of fields inside a mapping that still carry the TODO marker."""
    found = []
    if isinstance(value, dict):
        for key, child in value.items():
            found.extend(_todo_fields(child, f"{prefix}{key}."))
    elif isinstance(value, str) and TODO_MARKER in value:
        found.append(prefix.rstrip("."))
    return found


def _check_date(findings, path, field_name, value, allow_present):
    if not isinstance(value, str):
        findings.error(path, f"{field_name}: expected a YYYY-MM string")
        return None
    if value == "present":
        if not allow_present:
            findings.error(path, f"{field_name}: 'present' is not allowed here")
        return None
    match = DATE_RE.match(value)
    if not match:
        findings.error(path, f"{field_name}: '{value}' is not YYYY-MM")
        return None
    month = int(match.group(2))
    if not 1 <= month <= 12:
        findings.error(path, f"{field_name}: '{value}' has month {month}")
        return None
    return match.group(1) + match.group(2)  # sortable


def _check_status(findings, path, data, where="record"):
    status = data.get("status", "claimed")
    if status not in STATUSES:
        findings.error(path, f"{where} status '{status}' is not one of {', '.join(STATUSES)}")
        return "claimed"
    return status


def _check_text(findings, path, field_name, value):
    """A field that may be a plain string or a {zh, en} pair."""
    if isinstance(value, str):
        if not value.strip():
            findings.error(path, f"{field_name}: must not be empty")
        elif "{zh:" in value or "{en:" in value:
            findings.error(
                path,
                f"{field_name}: inline {{zh: ..., en: ...}} maps are not supported; "
                "write a zh line and an en line under the key",
            )
        return
    if not isinstance(value, dict):
        findings.error(path, f"{field_name}: expected text or a zh/en pair")
        return
    extra = set(value) - {"zh", "en"}
    if extra:
        findings.error(path, f"{field_name}: unexpected keys {', '.join(sorted(extra))}")
    if "zh" not in value:
        findings.error(path, f"{field_name}: missing 'zh'")
    elif not _nonempty(value["zh"]):
        findings.error(path, f"{field_name}.zh: must not be empty")
    if "en" in value and not _nonempty(value["en"]):
        findings.error(path, f"{field_name}.en: must not be empty")


def _check_evidence(findings, profile, path, reference, allow_raw):
    if not isinstance(reference, str) or not reference.strip():
        findings.error(path, "evidence: expected a '<path>#<id>' or '<path>' string")
        return
    target, _, anchor = reference.partition("#")
    target = target.strip()
    if target.startswith("raw/"):
        if not (profile.root / target).exists():
            message = f"evidence '{reference}' points into raw/, which is local-only"
            if allow_raw:
                findings.warn(path, message + " (missing here is expected)")
            else:
                findings.error(path, message + " but the file is missing")
        return
    record = profile.by_path(target)
    if record is None:
        findings.error(path, f"evidence '{reference}': no record at '{target}'")
        return
    if not anchor:
        if not allow_raw:
            findings.error(path, f"evidence '{reference}': a '#id' anchor is required")
        return
    if anchor not in record.anchors():
        known = ", ".join(sorted(record.anchors())) or "none"
        findings.error(path, f"evidence '{reference}': '{target}' has no id '{anchor}' (has: {known})")


def _check_items(findings, profile, path, key, items):
    if items is None:
        return 0
    if not isinstance(items, list):
        findings.error(path, f"{key}: expected a list")
        return 0
    if not items:
        findings.warn(path, f"{key}: empty list")
    seen = set()
    for index, item in enumerate(items, start=1):
        where = f"{key}[{index}]"
        if not isinstance(item, dict):
            findings.error(path, f"{where}: expected 'id', 'zh', 'en' fields")
            continue
        extra = set(item) - ITEM_KEYS
        if extra:
            findings.error(path, f"{where}: unexpected keys {', '.join(sorted(extra))}")
        item_id = item.get("id")
        if not item_id or not SLUG_RE.match(str(item_id)):
            findings.error(path, f"{where}: id must be a lowercase slug")
        elif str(item_id) in seen:
            findings.error(path, f"{where}: duplicate id '{item_id}'")
        else:
            seen.add(str(item_id))
        if not _nonempty(item.get("zh")):
            findings.error(path, f"{where}.zh: must not be empty")
        if "en" in item and not _nonempty(item.get("en")):
            findings.error(path, f"{where}.en: must not be empty")
        status = _check_status(findings, path, item, where=where)
        if status in ("confirmed", "corrected"):
            for field_name in _todo_fields({k: v for k, v in item.items() if k not in ("evidence",)}):
                findings.error(path, f"{where}.{field_name}: still contains {TODO_MARKER} but is {status}")
        if "evidence" in item:
            _check_evidence(findings, profile, path, item["evidence"], allow_raw=profile.synthetic)
    return len(items)


def _check_synthetic(findings, profile, path, data):
    declared = data.get("synthetic", False)
    if not isinstance(declared, bool) and declared is not None:
        findings.error(path, "synthetic: expected true or false")
        return
    if profile.synthetic and declared is not True:
        findings.error(path, "synthetic: true is required for records under examples/")
    if not profile.synthetic and declared:
        findings.error(path, "synthetic: records under user/ are not synthetic")


def _check_keys(findings, path, data, kind):
    allowed = COMMON_KEYS | EXTRA_KEYS[kind] | set(REQUIRED[kind]) | set(TEXT[kind])
    extra = set(data) - allowed
    if extra:
        findings.error(path, f"unexpected keys: {', '.join(sorted(extra))}")


def _check_record(findings, profile, record):
    path, kind, data = record.path, record.kind, record.data
    _check_keys(findings, path, data, kind)
    _check_synthetic(findings, profile, path, data)
    status = _check_status(findings, path, data)

    for name in REQUIRED[kind]:
        if name not in data or data[name] in (None, "", [], {}):
            findings.error(path, f"missing required field '{name}'")

    for name in TEXT[kind]:
        if name in data:
            _check_text(findings, path, name, data[name])

    allow_present = kind in ("role", "project", "education")
    start = _check_date(findings, path, "start", data["start"], allow_present) if "start" in data else None
    end = _check_date(findings, path, "end", data["end"], allow_present) if "end" in data else None
    if start and end and end < start:
        findings.error(path, f"end '{data['end']}' is before start '{data['start']}'")

    if status in ("confirmed", "corrected"):
        own = {k: v for k, v in data.items() if k not in ("achievements", "outcomes", "evidence")}
        for field_name in _todo_fields(own):
            findings.error(path, f"{field_name}: still contains {TODO_MARKER} but the record is {status}")

    if kind == "role":
        employment = data.get("employment")
        if employment not in EMPLOYMENTS:
            findings.error(path, f"employment '{employment}' must be one of {', '.join(EMPLOYMENTS)}")
        if not _check_items(findings, profile, path, "achievements", data.get("achievements")):
            findings.warn(path, "no achievements: a role without them cannot support a capability")

    if kind == "project":
        _check_items(findings, profile, path, "outcomes", data.get("outcomes"))

    if kind == "education":
        tier = data.get("tier")
        if tier is not None and tier not in TIERS:
            findings.error(path, f"tier '{tier}' must be one of {', '.join(TIERS)}")

    if kind == "capability":
        evidence = data.get("evidence")
        if evidence is not None and not isinstance(evidence, list):
            findings.error(path, "evidence: expected a list of '<path>#<id>' references")
            evidence = []
        for reference in evidence or []:
            _check_evidence(findings, profile, path, reference, allow_raw=False)
        if not evidence:
            if status in ("confirmed", "corrected"):
                findings.error(path, "a confirmed capability needs evidence")
            else:
                findings.warn(path, "capability has no evidence yet; the map will draw it as a claim")
        fit = data.get("audience_fit")
        if fit is not None:
            if not isinstance(fit, list):
                findings.error(path, "audience_fit: expected an inline list such as [fund:hard-tech]")
                fit = []
            for token in fit:
                axis, _, value = str(token).partition(":")
                if axis not in AXES or not SLUG_RE.match(value or ""):
                    findings.warn(path, f"audience_fit '{token}': expected '<fund|startup>:<slug>' (recorded as written)")

    if kind == "service":
        audience = data.get("audience")
        if not isinstance(audience, list) or not audience:
            findings.error(path, "audience: expected a list such as [fund, startup]")
        else:
            for axis in audience:
                if axis not in AXES:
                    findings.error(path, f"audience '{axis}' must be one of {', '.join(AXES)}")
            if len(set(audience)) != len(audience):
                findings.error(path, "audience: duplicate entries")
        deliverables = data.get("deliverables")
        if not isinstance(deliverables, list) or not deliverables:
            findings.error(path, "deliverables: expected a list of non-empty strings")
        else:
            for item in deliverables:
                if not isinstance(item, str) or not item.strip():
                    findings.error(path, "deliverables: every item must be a non-empty string")
        evidence = data.get("evidence")
        if evidence is not None and not isinstance(evidence, list):
            findings.error(path, "evidence: expected a list of '<path>#<id>' references")
            evidence = []
        for reference in evidence or []:
            _check_evidence(findings, profile, path, reference, allow_raw=False)
        if data.get("rank") is not None and rank_of(data) is None:
            findings.error(
                path,
                f"rank: expected a whole number from {RANK_MIN} to {RANK_MAX} (1 shows first)",
            )

    if kind == "target":
        axis = data.get("axis")
        if axis not in AXES:
            findings.error(path, f"axis '{axis}' must be one of {', '.join(AXES)}")
        stage = data.get("stage")
        if stage not in STAGES:
            findings.error(path, f"stage '{stage}' must be one of {', '.join(STAGES)}")
        language = data.get("language")
        if language not in LANGUAGES:
            findings.error(path, f"language '{language}' must be one of {', '.join(LANGUAGES)}")
        sector = data.get("sector")
        if sector is not None and not SLUG_RE.match(str(sector)):
            findings.error(path, f"sector '{sector}' must be a lowercase slug")

    if kind == "person":
        contact = data.get("contact")
        if contact is not None:
            if not isinstance(contact, dict):
                findings.error(path, "contact: expected a mapping")
            else:
                extra = set(contact) - CONTACT_KEYS
                if extra:
                    findings.error(path, f"contact: unexpected keys {', '.join(sorted(extra))}")
                if "city" in contact:
                    _check_text(findings, path, "contact.city", contact["city"])
                for field_name in ("email", "phone"):
                    value = contact.get(field_name)
                    if value is not None and not _nonempty(value):
                        findings.error(path, f"contact.{field_name}: must not be empty when present")


def _check_filenames(findings, profile):
    for record in profile.records:
        stem = record.path.stem
        if record.path.parent == Path("."):
            continue
        if not SLUG_RE.match(stem):
            findings.error(record.path, f"file name '{stem}' is not a lowercase ASCII slug")


def _check_targets(findings, profile):
    """A capability aimed at an audience nothing targets is aimed at nobody."""
    targets = [record for record in profile.records if record.kind == "target"]
    if not targets:
        findings.warn("profile", "no target records: the resume has no audience yet")
        return
    axes = {target.get("axis") for target in targets}
    seen = set()
    for record in profile.records:
        if record.kind != "capability":
            continue
        for token in record.get("audience_fit") or []:
            axis, _, _ = str(token).partition(":")
            if axis and axis not in axes and axis not in seen:
                seen.add(axis)
                findings.warn(
                    "profile",
                    f"capabilities fit axis '{axis}' but there is no '{axis}' target; that work has no resume to land in",
                )


def _check_tiers(findings, profile):
    """A zh-language reader slots you by school first; say which tier."""
    targets = [record for record in profile.records if record.kind == "target"]
    if not any(target.get("language") == "zh" for target in targets):
        return
    missing = [record for record in profile.records if record.kind == "education" and not record.get("tier")]
    if missing:
        findings.warn(
            "profile",
            f"education tier is unset for {len(missing)} record(s) and a zh target is in play; Chinese readers screen on school first",
        )


def validate_profile(root):
    profile = load_profile(root)
    findings = Findings()
    for error in profile.errors:
        findings.errors.append(error)
    for record in profile.records:
        _check_record(findings, profile, record)
    _check_filenames(findings, profile)
    _check_targets(findings, profile)
    _check_tiers(findings, profile)
    return findings


def main(argv=None):
    parser = argparse.ArgumentParser(description="Validate profile records (schema v0).")
    parser.add_argument("roots", nargs="*", default=["examples/golden"], help="profile directories")
    args = parser.parse_args(argv)

    failed = False
    for root in args.roots:
        findings = validate_profile(root)
        for warning in findings.warnings:
            print(f"warning: {warning}")
        for error in findings.errors:
            print(f"error: {error}", file=sys.stderr)
        if findings.ok:
            print(f"ok: {root}")
        else:
            print(f"invalid: {root} ({len(findings.errors)} error(s))")
            failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
