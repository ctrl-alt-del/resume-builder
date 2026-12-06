"""Render the record rules from the validator's own tables.

The validator is the source of truth for what a record may contain. This
script turns those tables into the two places a human or a model reads them:

    .agents/skills/resume-craft/references/rules-card.md
    docs/schema-v0.md  (between <!-- rules:begin --> and <!-- rules:end -->)

Standard library only, no network.

    python3 tools/rules_card.py --check    # exit 1 when either copy is stale
    python3 tools/rules_card.py --write    # regenerate both
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from records import EMPLOYMENTS, STATUSES  # noqa: E402
from validate import (  # noqa: E402
    AXES,
    EXTRA_KEYS,
    LANGUAGES,
    REQUIRED,
    STAGES,
    TEXT,
    TIERS,
)

ROOT = Path(__file__).resolve().parents[1]
CARD = ROOT / ".agents" / "skills" / "resume-craft" / "references" / "rules-card.md"
DOC = ROOT / "docs" / "schema-v0.md"
BEGIN = "<!-- rules:begin -->"
END = "<!-- rules:end -->"

LOCATIONS = {
    "person": "`person.md`",
    "role": "`roles/<slug>.md`",
    "education": "`education/<slug>.md`",
    "project": "`projects/<slug>.md`",
    "capability": "`capabilities/<slug>.md`",
    "target": "`targets/<slug>.md`",
}


def _table(header, rows):
    lines = ["| " + " | ".join(header) + " |", "| " + " | ".join("---" for _ in header) + " |"]
    lines.extend("| " + " | ".join(row) + " |" for row in rows)
    return "\n".join(lines)


def _enums():
    rows = [
        ("status", " · ".join(f"`{value}`" for value in STATUSES) + "（默认 `claimed`）"),
        ("employment", " · ".join(f"`{value}`" for value in EMPLOYMENTS)),
        ("axis", " · ".join(f"`{value}`" for value in AXES)),
        ("stage", " · ".join(f"`{value}`" for value in STAGES)),
        ("language", " · ".join(f"`{value}`" for value in LANGUAGES)),
        ("tier（可选）", " · ".join(f"`{value}`" for value in TIERS)),
    ]
    return "### 允许的取值\n\n" + _table(("字段", "允许的值"), rows)


def _kinds():
    rows = []
    for kind in ("person", "role", "education", "project", "capability", "target"):
        extra = sorted(set(EXTRA_KEYS[kind]) - set(TEXT[kind]) - set(REQUIRED[kind]))
        rows.append(
            (
                f"`{kind}`",
                LOCATIONS[kind],
                "、".join(f"`{name}`" for name in REQUIRED[kind]),
                "、".join(f"`{name}`" for name in TEXT[kind]),
                "、".join(f"`{name}`" for name in extra) or "—",
            )
        )
    return (
        "### 每种记录\n\n"
        + _table(("kind", "位置", "必填", "文本，可只写中文或写成 `{zh, en}` 对", "其他字段"), rows)
        + "\n\n所有记录都可以有 `kind`、`synthetic`、`status`、`note`、`source`。"
    )


def _constants():
    return (
        "### 两条硬规则\n\n"
        "1. **未确认的内容不会渲染。** `claimed` 是默认值；只有 `confirmed` 或 `corrected` 出现在简历上。\n"
        "2. **已确认的能力必须有 `evidence`。** 没有证据的能力只能是 `claimed`，图谱把它画成虚线。\n\n"
        "### 格式\n\n"
        "- 文件名是小写 ASCII kebab-case（`roles/example-tech-2021.md`）；中文内容写进记录内部。\n"
        "- `evidence` 形如 `<路径>#<id>`，路径相对 profile 根目录；`id` 是小写 slug，同一文件内唯一。\n"
        "- 日期是 `YYYY-MM`；`end: present` 只用于 role / project / education 的结束时间。\n"
        "- `examples/` 下每条记录必须 `synthetic: true`；`user/` 下禁止。\n"
        "- `audience_fit` 形如 `<fund|startup>:<slug>`；写错只是警告，不阻断。\n"
    )


def render_sections():
    return "\n\n".join([_enums(), _kinds(), _constants()]).strip() + "\n"


def render_card():
    return (
        "# 记录规则\n\n"
        "> 生成文件，不要手改。`make rules` 从 `tools/validate.py` 的表格重新生成，"
        "`make check` 验证它没有过期。规则的唯一来源是代码，这份文件是它给模型看的形状。\n\n"
        + render_sections()
    )


def render_doc_block():
    return (
        BEGIN
        + "\n本表由 `tools/validate.py` 生成，`make check` 验证它没有过期。规则的唯一来源是代码。\n\n"
        + render_sections()
        + END
        + "\n"
    )


def render_doc(text):
    """Return the schema document with its rules block replaced."""
    start = text.find(BEGIN)
    end = text.find(END)
    if start == -1 or end == -1 or end < start:
        raise SystemExit(f"{DOC.relative_to(ROOT)} has no {BEGIN} / {END} block")
    return text[:start] + render_doc_block() + text[end + len(END) + 1 :]


def _name(path):
    """A path for a message: relative to the repo when it lives inside it."""
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def problems():
    found = []
    expected = render_card()
    actual = CARD.read_text(encoding="utf-8") if CARD.exists() else None
    if actual != expected:
        found.append(f"{_name(CARD)} is stale")
    doc = DOC.read_text(encoding="utf-8") if DOC.exists() else ""
    try:
        if render_doc(doc) != doc:
            found.append(f"{_name(DOC)} rules block is stale")
    except SystemExit as error:
        found.append(str(error))
    return found


def write():
    CARD.parent.mkdir(parents=True, exist_ok=True)
    CARD.write_text(render_card(), encoding="utf-8")
    DOC.write_text(render_doc(DOC.read_text(encoding="utf-8")), encoding="utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Render record rules from the validator tables.")
    parser.add_argument("--write", action="store_true", help="regenerate the rules card and the doc block")
    parser.add_argument("--check", action="store_true", help="fail when either copy is stale (the default)")
    args = parser.parse_args(argv)

    if args.write:
        write()
        print(f"wrote {CARD.relative_to(ROOT)} and the rules block in {DOC.relative_to(ROOT)}")
        return 0

    found = problems()
    for problem in found:
        print(f"error: {problem}", file=sys.stderr)
    if found:
        print("hint: run `make rules`", file=sys.stderr)
        return 1
    print("ok: rules card and doc block match tools/validate.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
