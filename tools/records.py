"""Read profile records: a deliberately small Markdown-frontmatter reader.

Standard library only. No network access — see AGENTS.md Article II.5.

The supported YAML subset is documented in docs/schema-v0.md. Anything outside it is
an error rather than a guess, because a silently misread record is worse than an
unreadable one.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

KINDS = ("person", "role", "education", "project", "capability", "service", "target")
STATUSES = ("claimed", "confirmed", "corrected", "dropped")
EMPLOYMENTS = ("industry", "academia")

# Directory name -> kind of the records inside it.
RECORD_DIRS = {
    "roles": "role",
    "education": "education",
    "projects": "project",
    "capabilities": "capability",
    "services": "service",
    "targets": "target",
}

SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
KEY_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_-]*):(?: (.*))?$")
DATE_RE = re.compile(r"^(\d{4})-(\d{2})$")

TODO_MARKER = "TODO(profile)"

RANK_MIN = 1
RANK_MAX = 20


class RecordError(Exception):
    """A record that cannot be read. Carries the file and line for reporting."""

    def __init__(self, path, line, message):
        self.path = Path(path) if path is not None else None
        self.line = line
        self.message = message
        where = f"{self.path}:{line}" if line else str(self.path)
        super().__init__(f"{where}: {message}")


@dataclass
class Record:
    """One record file, parsed."""

    path: Path  # relative to the profile root
    kind: str
    data: dict
    body: str = ""

    def get(self, key, default=None):
        return self.data.get(key, default)

    def anchors(self) -> set[str]:
        """Ids of the items inside this record: achievement/outcome ids."""
        found = set()
        for key in ("achievements", "outcomes"):
            for item in self.get(key) or []:
                if isinstance(item, dict) and item.get("id"):
                    found.add(str(item["id"]))
        return found


@dataclass
class Profile:
    """A profile directory, loaded."""

    root: Path
    records: list[Record] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def person(self):
        for record in self.records:
            if record.kind == "person":
                return record
        return None

    def by_path(self, relative):
        for record in self.records:
            if str(record.path) == relative:
                return record
        return None

    @property
    def synthetic(self):
        """True when this profile lives under examples/."""
        return any(part == "examples" for part in self.root.parts)


# --------------------------------------------------------------------------- #
# Frontmatter parsing
# --------------------------------------------------------------------------- #


def split_frontmatter(text, path="<string>"):
    """Return (frontmatter_lines, body). A missing block is not an error here."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return [], text
    for index in range(1, len(lines)):
        if lines[index].strip() == "---":
            return lines[1:index], "\n".join(lines[index + 1 :])
    raise RecordError(path, 1, "frontmatter opened with --- but never closed")


def _tokenize(raw_lines, path, offset=0):
    tokens = []
    for index, raw in enumerate(raw_lines):
        lineno = index + offset + 2  # +1 for the opening ---, +1 for 1-based lines
        if "\t" in raw:
            raise RecordError(path, lineno, "tab characters are not supported; indent with spaces")
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        tokens.append((indent, stripped, lineno))
    return tokens


def _split_top(value):
    """Split an inline list body on top-level commas, respecting quotes."""
    parts, buffer, quote = [], [], None
    for char in value:
        if quote:
            buffer.append(char)
            if char == quote:
                quote = None
        elif char in "\"'":
            quote = char
            buffer.append(char)
        elif char == ",":
            parts.append("".join(buffer))
            buffer = []
        else:
            buffer.append(char)
    parts.append("".join(buffer))
    return [part.strip() for part in parts if part.strip()]


def _parse_scalar(value, path, lineno):
    text = value.strip()
    if text == "":
        return None
    if text[0] in "\"'":
        if len(text) < 2 or text[-1] != text[0]:
            raise RecordError(path, lineno, "unterminated quoted string")
        return text[1:-1]
    if text.startswith("["):
        if not text.endswith("]"):
            raise RecordError(path, lineno, "unterminated inline list")
        inner = text[1:-1].strip()
        return [] if not inner else [_parse_scalar(part, path, lineno) for part in _split_top(inner)]
    if text.startswith(("|", ">")):
        raise RecordError(path, lineno, "block scalars are not supported; keep the value on one line")
    if text.startswith(("&", "*", "!")):
        raise RecordError(path, lineno, "anchors, aliases and tags are not supported")
    if text in ("true", "True"):
        return True
    if text in ("false", "False"):
        return False
    if text in ("null", "~"):
        return None
    return text


def _parse_mapping(tokens, index, indent, path):
    if indent > 4:
        raise RecordError(path, tokens[index][2], "nesting deeper than three levels is not supported")
    mapping = {}
    while index < len(tokens):
        current_indent, text, lineno = tokens[index]
        if current_indent < indent:
            break
        if current_indent > indent:
            raise RecordError(path, lineno, f"unexpected indentation (expected {indent} spaces)")
        if text.startswith("- "):
            raise RecordError(path, lineno, "list item outside a list")
        match = KEY_RE.match(text)
        if not match:
            raise RecordError(path, lineno, "expected 'key: value'")
        key = match.group(1)
        raw_value = (match.group(2) or "").strip()
        if key in mapping:
            raise RecordError(path, lineno, f"duplicate key '{key}'")
        if raw_value == "":
            if index + 1 < len(tokens) and tokens[index + 1][0] > indent:
                child_indent = tokens[index + 1][0]
                if child_indent != indent + 2:
                    raise RecordError(
                        path, tokens[index + 1][2], "nested blocks must be indented by exactly two spaces"
                    )
                if tokens[index + 1][1].startswith("- "):
                    mapping[key], index = _parse_sequence(tokens, index + 1, child_indent, path)
                else:
                    mapping[key], index = _parse_mapping(tokens, index + 1, child_indent, path)
                continue
            mapping[key] = None
            index += 1
            continue
        mapping[key] = _parse_scalar(raw_value, path, lineno)
        index += 1
    return mapping, index


def _parse_sequence(tokens, index, indent, path):
    items = []
    while index < len(tokens):
        current_indent, text, lineno = tokens[index]
        if current_indent != indent or not text.startswith("- "):
            break
        body = text[2:].strip()
        match = KEY_RE.match(body)
        if match and body[0] not in "\"'":
            item = {}
            key = match.group(1)
            value = (match.group(2) or "").strip()
            if value:
                item[key] = _parse_scalar(value, path, lineno)
                index += 1
            else:
                if index + 1 < len(tokens) and tokens[index + 1][0] > indent + 2:
                    raise RecordError(path, tokens[index + 1][2], "nesting inside a list item is not supported")
                item[key] = None
                index += 1
            while index < len(tokens) and tokens[index][0] == indent + 2:
                child_indent, child_text, child_line = tokens[index]
                child_match = KEY_RE.match(child_text)
                if not child_match:
                    raise RecordError(path, child_line, "expected 'key: value' inside a list item")
                child_key = child_match.group(1)
                if child_key in item:
                    raise RecordError(path, child_line, f"duplicate key '{child_key}' in list item")
                child_value = (child_match.group(2) or "").strip()
                item[child_key] = _parse_scalar(child_value, path, child_line) if child_value else None
                index += 1
            items.append(item)
            continue
        items.append(_parse_scalar(body, path, lineno))
        index += 1
    return items, index


def parse_frontmatter(text, path="<string>"):
    """Parse the frontmatter block of a document into a dict."""
    raw_lines, body = split_frontmatter(text, path)
    if not raw_lines:
        raise RecordError(path, 1, "no frontmatter block")
    tokens = _tokenize(raw_lines, path)
    if not tokens:
        raise RecordError(path, 1, "empty frontmatter block")
    if tokens[0][0] != 0:
        raise RecordError(path, tokens[0][2], "frontmatter must start at column 0")
    data, index = _parse_mapping(tokens, 0, 0, path)
    if index != len(tokens):
        raise RecordError(path, tokens[index][2], "could not parse this line")
    return data, body


# --------------------------------------------------------------------------- #
# Profile loading
# --------------------------------------------------------------------------- #


def _relative_files(root, pattern):
    return sorted(path for path in root.glob(pattern) if path.is_file())


def load_profile(root):
    """Load a profile directory. Parse failures are collected, never raised."""
    root = Path(root)
    profile = Profile(root=root)
    if not root.is_dir():
        profile.errors.append(f"{root}: not a directory")
        return profile

    targets = [(root / "person.md", "person")]
    for directory, kind in RECORD_DIRS.items():
        for path in _relative_files(root, f"{directory}/*.md"):
            targets.append((path, kind))

    seen = set()
    for absolute, expected_kind in targets:
        relative = absolute.relative_to(root)
        try:
            data, body = parse_frontmatter(absolute.read_text(encoding="utf-8"), path=relative)
        except FileNotFoundError:
            continue  # person.md is optional on disk; the check below reports the absence
        except OSError as error:
            profile.errors.append(f"{relative}: cannot read ({error.strerror or error})")
            continue
        except RecordError as error:
            profile.errors.append(str(error))
            continue
        except UnicodeDecodeError:
            profile.errors.append(f"{relative}: not valid UTF-8")
            continue

        kind = data.get("kind")
        if kind != expected_kind:
            profile.errors.append(
                f"{relative}: kind is '{kind or 'missing'}', expected '{expected_kind}' for this location"
            )
            continue
        record = Record(path=relative, kind=kind, data=data, body=body)
        if str(relative) in seen:
            profile.errors.append(f"{relative}: loaded twice")
            continue
        seen.add(str(relative))
        profile.records.append(record)

    if not any(record.kind == "person" for record in profile.records):
        profile.errors.append(f"{root}: missing person.md")
    return profile


def load_profiles(roots):
    return [load_profile(root) for root in roots]



def rank_of(data):
    """The editorial order of a record, or None.

    The frontmatter subset keeps every scalar as text, so "3" and 3 are
    both accepted; anything else (or a number outside the range) is None.
    """
    value = data.get("rank")
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        number = value
    elif isinstance(value, str) and value.strip().isdigit():
        number = int(value.strip())
    else:
        return None
    if RANK_MIN <= number <= RANK_MAX:
        return number
    return None


def main(argv=None):
    """Print a short summary — useful when debugging a record by hand."""
    import argparse
    import sys

    parser = argparse.ArgumentParser(description="Print parsed records for a profile.")
    parser.add_argument("root", help="profile directory")
    args = parser.parse_args(argv)

    profile = load_profile(args.root)
    for error in profile.errors:
        print(f"error: {error}", file=sys.stderr)
    for record in profile.records:
        anchors = ", ".join(sorted(record.anchors())) or "-"
        print(f"{record.path}  kind={record.kind} status={record.get('status', 'claimed')} anchors=[{anchors}]")
    return 1 if profile.errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
