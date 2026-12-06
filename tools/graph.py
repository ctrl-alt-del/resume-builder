"""Render the capability graph as a self-contained HTML page.

Reads a profile, draws the bipartite graph the schema already describes:
capabilities on the left, the evidence that proves them on the right. A
capability with no evidence is drawn as an assertion, because that is what it is.

Standard library only. No network access — see AGENTS.md Article II.5. The
output goes to an ignored path; it is a derived artifact, not a source.

Usage:
    python3 tools/graph.py examples/golden
    python3 tools/graph.py user/<profile> --target fund:hard-tech
"""

from __future__ import annotations

import argparse
import html
import sys
from pathlib import Path

from records import load_profile

FONT = (
    '-apple-system, "PingFang SC", "Hiragino Sans GB", '
    '"Microsoft YaHei", "Noto Sans CJK SC", "Source Han Sans SC", sans-serif'
)

# Canvas geometry, in SVG user units.
MARGIN = 48
COLUMN = 400
GAP_X = 120
GAP_Y = 28
HEADER = 132
FOOTER = 76
LABEL_SIZE = 15
SMALL_SIZE = 12
LINE_H = 21

CONFIRMED = ("confirmed", "corrected")
CLAIM_COLOR = "#b45309"
INK = "#1f1d1a"
MUTED = "#6f6a60"
RULE = "#d9d3c4"
PAPER = "#fbfaf7"


# --------------------------------------------------------------------------- #
# Text helpers
# --------------------------------------------------------------------------- #


def _escape(value) -> str:
    return html.escape(str(value), quote=True)


def _text(value) -> str:
    """A field that may be a plain string or a {zh, en} pair, as one string."""
    if isinstance(value, dict):
        for key in ("zh", "en"):
            if isinstance(value.get(key), str) and value[key].strip():
                return value[key].strip()
        return ""
    if isinstance(value, str):
        return value.strip()
    return ""


def _cells(char: str) -> float:
    """Approximate width of one character in em units (CJK is full width)."""
    code = ord(char)
    if code < 128:
        return 0.55
    if 0x3000 <= code <= 0x303F or 0x4E00 <= code <= 0x9FFF:
        return 1.0
    if 0xFF00 <= code <= 0xFFEF:
        return 1.0
    return 0.9


def _wrap(text: str, width: float) -> list[str]:
    """Greedy wrap by rendered cells, so CJK labels wrap where they should."""
    lines: list[str] = []
    line = ""
    used = 0.0
    for char in text:
        w = _cells(char)
        if line and used + w > width:
            lines.append(line)
            line = ""
            used = 0.0
            if char == " ":
                continue
        line += char
        used += w
    if line:
        lines.append(line)
    return lines or [""]


# --------------------------------------------------------------------------- #
# The graph itself
# --------------------------------------------------------------------------- #


class Node:
    def __init__(self, key, kind, title, subtitle="", claim=False, height=None):
        self.key = key
        self.kind = kind  # "capability" | "evidence"
        self.title = title
        self.subtitle = subtitle
        self.claim = claim
        self.lines = _wrap(title, COLUMN / LABEL_SIZE - 2)
        self.height = height or (18 + len(self.lines) * LINE_H + (16 if subtitle else 0))
        self.x = 0
        self.y = 0

    @property
    def center(self):
        return self.y + self.height / 2


def _record_label(record) -> str:
    """A human name for the record an evidence reference points into."""
    for key in ("org", "name", "school"):
        value = _text(record.get(key))
        if value:
            return value
    return record.path.stem


def _item_text(record, anchor) -> str:
    for key in ("achievements", "outcomes"):
        for item in record.get(key) or []:
            if isinstance(item, dict) and str(item.get("id")) == anchor:
                text = _text(item.get("zh")) or _text(item.get("en"))
                if text:
                    return text
    return ""


def _claim(capability) -> bool:
    return capability.get("status") not in CONFIRMED


def _item_status(record, anchor) -> str:
    for key in ("achievements", "outcomes"):
        for item in record.get(key) or []:
            if isinstance(item, dict) and str(item.get("id")) == anchor:
                return str(item.get("status", "claimed"))
    return str(record.get("status", "claimed"))


def collect(profile, target=None):
    """Return (capabilities, evidence, edges, missing) for a loaded profile."""
    capabilities = []
    evidence = {}
    edges = []
    missing = []

    for record in profile.records:
        if record.kind != "capability":
            continue
        if record.get("status") == "dropped":
            continue
        if target:
            fits = record.get("audience_fit") or []
            if target not in [str(item) for item in fits]:
                continue
        capabilities.append(record)

    nodes = [
        Node(str(record.path), "capability", _text(record.get("name")), claim=_claim(record))
        for record in capabilities
    ]
    by_path = {node.key: node for node in nodes}

    for record in capabilities:
        refs = record.get("evidence") or []
        for reference in refs:
            reference = str(reference)
            path, _, anchor = reference.partition("#")
            source = profile.by_path(path)
            if source is None:
                missing.append(f"{record.path}: evidence '{reference}' does not exist")
                continue
            if anchor and anchor not in source.anchors():
                missing.append(f"{record.path}: evidence '{reference}' has no such id")
                continue
            key = reference
            if key not in evidence:
                title = _item_text(source, anchor) or _record_label(source)
                subtitle = f"{_record_label(source)}{' · ' + anchor if anchor else ''}"
                evidence[key] = Node(key, "evidence", title, subtitle)
            claimed = _claim(record) or _item_status(source, anchor) not in CONFIRMED
            edges.append((by_path[str(record.path)], evidence[key], claimed))

    return nodes, list(evidence.values()), edges, missing


# --------------------------------------------------------------------------- #
# SVG rendering
# --------------------------------------------------------------------------- #


def _text_element(x, y, text, size=LABEL_SIZE, fill=INK, weight="400", anchor="start"):
    return (
        f'<text x="{x:.0f}" y="{y:.0f}" font-size="{size}" fill="{fill}" '
        f'font-weight="{weight}" text-anchor="{anchor}">{_escape(text)}</text>'
    )


def _capability_node(node: Node) -> str:
    dash = f' stroke-dasharray="6 5"' if node.claim else ""
    stroke = CLAIM_COLOR if node.claim else RULE
    fill = "#fdf6ec" if node.claim else "#ffffff"
    parts = [
        f'<rect x="{node.x:.0f}" y="{node.y:.0f}" width="{COLUMN}" height="{node.height:.0f}" '
        f'rx="10" fill="{fill}" stroke="{stroke}" stroke-width="1.2"{dash}/>'
    ]
    y = node.y + 24
    for index, line in enumerate(node.lines):
        parts.append(_text_element(node.x + 18, y, line, weight="600" if index == 0 else "400"))
        y += LINE_H
    if node.claim:
        parts.append(_text_element(node.x + COLUMN - 16, node.y + 24, "断言", size=SMALL_SIZE, fill=CLAIM_COLOR, anchor="end", weight="600"))
    return "\n".join(parts)


def _evidence_node(node: Node) -> str:
    parts = [
        f'<rect x="{node.x:.0f}" y="{node.y:.0f}" width="{COLUMN}" height="{node.height:.0f}" '
        f'rx="8" fill="#f1ede3" stroke="{RULE}" stroke-width="1"/>'
    ]
    y = node.y + 22
    for line in node.lines:
        parts.append(_text_element(node.x + 16, y, line))
        y += LINE_H
    if node.subtitle:
        parts.append(_text_element(node.x + 16, y + 2, node.subtitle, size=SMALL_SIZE, fill=MUTED))
    return "\n".join(parts)


def _edge(capability: Node, source: Node, claimed: bool) -> str:
    x1 = capability.x + COLUMN
    y1 = capability.center
    x2 = source.x
    y2 = source.center
    mid = (x1 + x2) / 2
    color = "#c9bfa9"
    dash = ' stroke-dasharray="5 5"' if claimed else ""
    return (
        f'<path d="M {x1:.0f} {y1:.0f} C {mid:.0f} {y1:.0f}, {mid:.0f} {y2:.0f}, {x2:.0f} {y2:.0f}" '
        f'fill="none" stroke="{color}" stroke-width="1.4"{dash}/>'
    )


def _stack_height(nodes):
    return sum(node.height for node in nodes) + GAP_Y * max(0, len(nodes) - 1)


def _layout(left, right):
    """Stack two columns, vertically centred against each other."""
    for column, x in ((left, MARGIN), (right, MARGIN + COLUMN + GAP_X)):
        for node in column:
            node.x = x
    height = max(_stack_height(left), _stack_height(right), 40)
    top = HEADER
    for column in (left, right):
        y = top + (height - _stack_height(column)) / 2
        for node in column:
            node.y = y
            y += node.height + GAP_Y
    return height


def render_svg(capabilities, evidence, edges, target=None) -> str:
    height = _layout(capabilities, evidence)
    width = MARGIN * 2 + COLUMN * 2 + GAP_X
    claims = sum(1 for node in capabilities if node.claim)

    subtitle_parts = [f"{len(capabilities)} 项能力", f"{len(edges)} 条证据"]
    if claims:
        subtitle_parts.append(f"{claims} 项断言")
    dashed = sum(1 for _, _, claimed in edges if claimed)
    if dashed and not claims:
        subtitle_parts.append(f"{dashed} 条证据未确认")
    if target:
        subtitle_parts.append(f"目标 {target}")

    body = [_capability_node(node) for node in capabilities]
    body += [_evidence_node(node) for node in evidence]
    body += [_edge(capability, source, claimed) for capability, source, claimed in edges]

    legend_y = HEADER + height + 26
    legend = [
        f'<line x1="{MARGIN}" y1="{legend_y}" x2="{MARGIN + 34}" y2="{legend_y}" stroke="#c9bfa9" stroke-width="1.4"/>',
        _text_element(MARGIN + 44, legend_y + 4, "有证据"),
        f'<line x1="{MARGIN + 124}" y1="{legend_y}" x2="{MARGIN + 158}" y2="{legend_y}" stroke="{CLAIM_COLOR}" stroke-width="1.4" stroke-dasharray="5 5"/>',
        _text_element(MARGIN + 168, legend_y + 4, "断言（没有证据，或尚未确认）"),
    ]

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{legend_y + 24}"
     viewBox="0 0 {width} {legend_y + 24}" role="img" aria-label="能力图谱">
  <rect width="100%" height="100%" fill="{PAPER}"/>
  {_text_element(MARGIN, 62, "能力图谱", size=26, weight="700")}
  {_text_element(MARGIN, 92, " · ".join(subtitle_parts), size=SMALL_SIZE, fill=MUTED)}
  <line x1="{MARGIN}" y1="{HEADER - 16}" x2="{width - MARGIN}" y2="{HEADER - 16}" stroke="{RULE}" stroke-width="1"/>
  {''.join(body)}
  {''.join(legend)}
</svg>"""


def render_html(svg: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="generator" content="resume-builder tools/graph.py">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>能力图谱</title>
<style>
  :root {{ color-scheme: light; }}
  html, body {{ margin: 0; padding: 0; background: #efece4; }}
  body {{ font-family: {FONT}; color: {INK}; }}
  .page {{ margin: 28px auto; width: max-content; max-width: 100%; background: {PAPER};
          box-shadow: 0 12px 32px rgba(0,0,0,.10); border-radius: 14px; overflow: hidden; }}
  svg {{ display: block; max-width: 100%; height: auto; }}
  .hint {{ margin: 0 auto 40px; width: max-content; max-width: 92vw; color: {MUTED};
          font-size: 13px; line-height: 1.7; }}
  code {{ background: #e7e1d3; padding: 1px 5px; border-radius: 4px; }}
  @media print {{
    html, body {{ background: #fff; }}
    .page {{ margin: 0; box-shadow: none; border-radius: 0; }}
    .hint {{ display: none; }}
    @page {{ size: A4 landscape; margin: 10mm; }}
  }}
</style>
</head>
<body>
<div class="page">
{svg}
</div>
<p class="hint">浏览器里 <code>⌘P</code> / <code>Ctrl+P</code> 可存为 PDF。虚线是断言：还没有证据，或证据尚未确认，它不该出现在投出去的简历里。</p>
</body>
</html>"""


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #


def build(profile, target=None):
    capabilities, evidence, edges, missing = collect(profile, target)
    return render_html(render_svg(capabilities, evidence, edges, target)), capabilities, evidence, edges, missing


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Render the capability graph to HTML.")
    parser.add_argument("profile", help="profile root, e.g. examples/golden")
    parser.add_argument("--out", help="output HTML path (default: <profile>/out/map.html)")
    parser.add_argument("--target", help="only capabilities that fit this reader, e.g. fund:hard-tech")
    args = parser.parse_args(argv)

    root = Path(args.profile)
    if not root.exists():
        print(f"graph: no such profile: {root}", file=sys.stderr)
        return 1
    profile = load_profile(root)
    if profile.errors:
        for message in profile.errors:
            print(f"graph: {message}", file=sys.stderr)
        return 1

    page, capabilities, evidence, edges, missing = build(profile, args.target)
    if not capabilities:
        print("graph: this profile has no capability records", file=sys.stderr)
        return 1

    out = Path(args.out) if args.out else root / "out" / "map.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding="utf-8")

    claims = sum(1 for node in capabilities if node.claim)
    dashed = sum(1 for _, _, claimed in edges if claimed)
    extra = ""
    if claims:
        extra += f", {claims} claimed"
    if dashed:
        extra += f", {dashed} unconfirmed evidence"
    print(f"wrote {out}: {len(capabilities)} capabilities, {len(evidence)} evidence, {len(edges)} edges{extra}")
    for message in missing:
        print(f"warning: {message}", file=sys.stderr)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
