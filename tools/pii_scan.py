"""PII tripwire over tracked (or staged) files.

Standard library only. Reads files, writes nothing, touches no network.

    python3 tools/pii_scan.py            # every tracked file
    python3 tools/pii_scan.py --staged   # what is about to be committed

It reports *where* a hit is and *what kind* it is — never the matched text itself,
because a scanner that echoes the leak into CI logs has moved the leak, not removed
it (AGENTS.md I.8).

A clean run is a tripwire, not clearance: it catches emails, phone-shaped numbers,
and private keys. It cannot catch a real name, an employer, or a PDF's Author field.

There is no exemption marker. A PII-shaped string does not belong in a tracked file
at all, so the scanner's own tests assemble their vectors at runtime.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?<![\w.])\+?\d[\d\s()\-]{6,}\d(?![\w.])")
PRIVATE_KEY_RE = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")
AWS_KEY_RE = re.compile(r"\b(AKIA|ASIA)[0-9A-Z]{16}\b")
BEARER_RE = re.compile(r"\b(sk|pk|ghp|gho|xox[baprs])[-_][A-Za-z0-9_\-]{16,}")

ALLOWED_EMAIL_DOMAINS = ("example.com", "example.org", "example.net")
ISO_DATE_RE = re.compile(r"\d{4}[-/.]\d{1,2}(?:[-/.]\d{1,2})?")
COUNTRY_CODE_RE = re.compile(r"^\+\d{1,3}[\s-]*")

SKIP_DIRS = ("user/", "out/", "dist/", ".git/")


def email_is_allowed(address):
    domain = address.rsplit("@", 1)[-1].lower()
    return any(domain == allowed or domain.endswith("." + allowed) for allowed in ALLOWED_EMAIL_DOMAINS)


def phone_is_plausible(candidate):
    """Reject ISO dates and all-zero placeholders; require a phone-like digit count."""
    text = candidate.strip()
    if ISO_DATE_RE.fullmatch(text):
        return False
    digits = re.sub(r"\D", "", COUNTRY_CODE_RE.sub("", text))
    if len(digits) < 8:
        return False
    if set(digits) == {"0"}:
        return False
    return True


def scan_text(text):
    """Yield (line_number, kind) for each hit. The match itself is never returned."""
    for number, line in enumerate(text.splitlines(), start=1):
        for match in EMAIL_RE.finditer(line):
            if not email_is_allowed(match.group(0)):
                yield number, "email"
        for match in PHONE_RE.finditer(line):
            if phone_is_plausible(match.group(0)):
                yield number, "phone"
        if PRIVATE_KEY_RE.search(line):
            yield number, "private-key"
        if AWS_KEY_RE.search(line):
            yield number, "cloud-key"
        if BEARER_RE.search(line):
            yield number, "token"


def _tracked_files(staged):
    if staged:
        command = ["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z"]
    else:
        command = ["git", "ls-files", "-z"]
    try:
        result = subprocess.run(command, capture_output=True, check=True)
    except FileNotFoundError:
        raise SystemExit("git is not installed; cannot list files")
    except subprocess.CalledProcessError as error:
        raise SystemExit(f"git command failed: {' '.join(command)} ({error.returncode})")
    names = result.stdout.decode("utf-8", errors="replace").split("\0")
    return [name for name in names if name.strip()]


def _read_text(path):
    try:
        data = Path(path).read_bytes()
    except OSError:
        return None
    if b"\0" in data[:8000]:
        return None
    return data.decode("utf-8", errors="replace")


def scan_paths(paths):
    hits = []
    for name in paths:
        if name.startswith(SKIP_DIRS):
            continue
        text = _read_text(name)
        if text is None:
            continue
        for line, kind in scan_text(text):
            hits.append((name, line, kind))
    return hits


def main(argv=None):
    parser = argparse.ArgumentParser(description="Report PII-shaped strings in tracked files.")
    parser.add_argument("--staged", action="store_true", help="scan only staged files")
    args = parser.parse_args(argv)

    paths = _tracked_files(staged=args.staged)
    hits = scan_paths(paths)
    for name, line, kind in hits:
        print(f"PII: {name}:{line}: {kind}")
    if hits:
        print(f"\n{len(hits)} hit(s). The value is deliberately not printed.", file=sys.stderr)
        print("Remove it, replace it with a placeholder, or move the file under user/.", file=sys.stderr)
        return 1
    scope = "staged files" if args.staged else "tracked files"
    print(f"clean: no PII-shaped strings in {len(paths)} {scope}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
