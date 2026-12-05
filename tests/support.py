"""Shared fixtures and helpers for the test suite.

Every string here is synthetic (AGENTS.md I.5). Profiles are built in a temporary
directory whose path contains ``examples/`` so the validator's synthetic-data rule
applies exactly as it does to the real fixture.
"""

from __future__ import annotations

import contextlib
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

GOLDEN = ROOT / "examples" / "golden"

PERSON = """---
kind: person
synthetic: true
name:
  zh: 张三
  en: Zhang San
headline:
  zh: 后端工程师，专注高并发交易系统
  en: Backend engineer focused on high-concurrency trading systems
status: confirmed
---
"""

ROLE = """---
kind: role
synthetic: true
org:
  zh: 示例科技
  en: Example Technology
title:
  zh: 高级后端工程师
  en: Senior Backend Engineer
employment: industry
start: 2021-03
end: present
achievements:
  - id: a1
    zh: 把撮合引擎的 p99 从 800ms 降到 120ms
    en: Reduced matching-engine p99 from 800ms to 120ms
    status: confirmed
status: confirmed
---
"""

CAPABILITY = """---
kind: capability
synthetic: true
name:
  zh: 高并发系统设计
  en: High-concurrency system design
evidence:
  - roles/example-tech-2021.md#a1
audience_fit: [fund:hard-tech]
status: confirmed
---
"""

TARGET = """---
kind: target
synthetic: true
name:
  zh: AI 赛道人民币基金
  en: RMB fund, AI sector
axis: fund
sector: ai
stage: seed
language: zh
status: confirmed
---
"""

VALID = {
    "person.md": PERSON,
    "roles/example-tech-2021.md": ROLE,
    "capabilities/high-concurrency.md": CAPABILITY,
    "targets/fund-ai.md": TARGET,
}


@contextlib.contextmanager
def profile_dir(files, under="examples"):
    """Create a throwaway profile from ``{relative path: text}``.

    ``under`` is the first path component: ``examples`` makes the synthetic rule
    apply, ``user`` makes it forbidden.
    """
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary) / under / "profile"
        root.mkdir(parents=True)
        for relative, text in files.items():
            path = root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        yield root


def replace(files, relative, old, new):
    """Return a copy of ``files`` with one substring replaced."""
    updated = dict(files)
    if old not in updated[relative]:
        raise AssertionError(f"{relative} does not contain {old!r}")
    updated[relative] = updated[relative].replace(old, new)
    return updated
