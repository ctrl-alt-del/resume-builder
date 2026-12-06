"""Text and colour helpers shared by the renderers.

Standard library only. No network access (AGENTS.md, Article II.5).
"""

from __future__ import annotations

import html

FONT = (
    '-apple-system, "PingFang SC", "Hiragino Sans GB", '
    '"Microsoft YaHei", "Noto Sans CJK SC", "Source Han Sans SC", sans-serif'
)

INK = "#1f1d1a"
MUTED = "#6f6a60"
RULE = "#d9d3c4"
PAPER = "#fbfaf7"
CLAIM_COLOR = "#b45309"


def escape(value) -> str:
    return html.escape(str(value), quote=True)


def text_of(value) -> str:
    """A field that may be a plain string or a {zh, en} pair, as one string."""
    if isinstance(value, dict):
        for key in ("zh", "en"):
            if isinstance(value.get(key), str) and value[key].strip():
                return value[key].strip()
        return ""
    if isinstance(value, str):
        return value.strip()
    return ""


def cells(char: str) -> float:
    """Approximate width of one character in em units (CJK is full width)."""
    code = ord(char)
    if code < 128:
        return 0.55
    if 0x3000 <= code <= 0x303F or 0x4E00 <= code <= 0x9FFF:
        return 1.0
    if 0xFF00 <= code <= 0xFFEF:
        return 1.0
    return 0.9


def wrap(text: str, width: float) -> list[str]:
    """Greedy wrap by rendered cells, so CJK labels wrap where they should."""
    lines: list[str] = []
    line = ""
    used = 0.0
    for char in text:
        w = cells(char)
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


def page(svg, title, generator, hint, size="A4 landscape") -> str:
    """Wrap an SVG in the same self-contained HTML shell every renderer uses."""
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="generator" content="{generator}">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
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
    @page {{ size: {size}; margin: 10mm; }}
  }}
</style>
</head>
<body>
<div class="page">
{svg}
</div>
<p class="hint">{hint}</p>
</body>
</html>"""
