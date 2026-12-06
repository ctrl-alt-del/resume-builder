"""Render the service menu: what this person can be hired to do.

The capability graph answers "what can you prove". This page answers
"what will you do for me": one tree, services grouped by the reader they
are for, each card carrying what you get, how it is delivered, and when
to buy it.

Standard library only. No network access (AGENTS.md, Article II.5). The
output goes to an ignored path; it is a derived artifact, not a source.

Usage:
    python3 tools/service_map.py user/<profile>
    python3 tools/service_map.py user/<profile> --audience fund
    python3 tools/service_map.py user/<profile> --png user/<profile>/out/services.png
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import draw
import raster
from draw import INK, MUTED, PAPER, RULE, escape, text_of, wrap
from records import load_profile, rank_of

AXES = ("fund", "startup")
AXIS_LABEL = {"fund": "给基金", "startup": "给创始人"}
AXIS_SUB = {"fund": "投前判断 · 投后诊断", "startup": "融资 · 扩张 · 退出"}
CAT_FILL = {"fund": "#f8ebe6", "startup": "#e9f1e5"}
CAT_STROKE = {"fund": "#ecd3c8", "startup": "#d5e3cd"}
CARD_FILL = "#fdfbf7"
CARD_STROKE = "#e2dbcb"

MARGIN = 48
ROOT_W = 200
CAT_W = 200
CARD_W = 660
GAP_X = 88
GAP_Y = 22
CAT_GAP = 46
HEADER = 132
FOOTER = 70
ROOT_H = 78
CAT_H = 72
PAD = 18
TITLE_SIZE = 16
BODY_SIZE = 13
META_SIZE = 12
FOOTNOTE = "这些服务由简历推断，需要本人确认；记录未确认时，它是主张，不是对过去工作的断言。"


# --------------------------------------------------------------------------- #
# Collecting
# --------------------------------------------------------------------------- #


def _card_text(service, brief=False):
    """The rows of a service card: (style, text) pairs.

    ``brief`` keeps only the name and the promise: the share image answers
    "who is this and what do they do", not "what do I get in detail".
    """
    rows = []
    title = text_of(service.get("name"))
    for line in wrap(title, (CARD_W - 2 * PAD) / TITLE_SIZE):
        rows.append(("title", line))
    outcome = text_of(service.get("outcome"))
    if outcome:
        for line in wrap(outcome, (CARD_W - 2 * PAD) / BODY_SIZE):
            rows.append(("outcome", line))
    if brief:
        return rows
    for item in service.get("deliverables") or []:
        wrapped = wrap("· " + str(item), (CARD_W - 2 * PAD) / BODY_SIZE - 2)
        for index, line in enumerate(wrapped):
            rows.append(("bullet" if index == 0 else "bullet-more", line))
    meta = []
    form = text_of(service.get("form"))
    timing = text_of(service.get("timing"))
    if form:
        meta.append(f"形式：{form}")
    if timing:
        meta.append(f"时机：{timing}")
    if meta:
        for line in wrap(" ｜ ".join(meta), (CARD_W - 2 * PAD) / META_SIZE):
            rows.append(("meta", line))
    return rows


def _row_height(style):
    return {"title": 24, "outcome": 20, "bullet": 19, "bullet-more": 19, "meta": 20}[style]


def _card_height(rows):
    return 2 * PAD + sum(_row_height(style) for style, _ in rows)


def collect(profile, audience=None):
    """Group services by reader, and report evidence references that do not resolve."""
    groups = {}
    missing = []
    order = {}
    for record in profile.records:
        if record.kind != "service":
            continue
        for axis in record.get("audience") or []:
            if axis not in AXES or (audience and axis != audience):
                continue
            groups.setdefault(axis, []).append(record)
            rank = rank_of(record.data)
            order[id(record)] = rank if rank is not None else 10 ** 6
        for reference in record.get("evidence") or []:
            path, _, anchor = str(reference).partition("#")
            target = profile.by_path(path)
            if target is None or anchor not in target.anchors():
                missing.append(f"{record.path}: evidence '{reference}' does not resolve")
    for records in groups.values():
        records.sort(key=lambda record: order[id(record)])
    return groups, missing


# --------------------------------------------------------------------------- #
# Drawing
# --------------------------------------------------------------------------- #


def _text(x, y, value, size=BODY_SIZE, fill=INK, weight="400"):
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" '
        f'font-weight="{weight}" text-anchor="start">{escape(value)}</text>'
    )


def _box(x, y, width, height, fill, stroke, radius=14):
    return (
        f'<rect x="{x:.1f}" y="{y:.1f}" width="{width:.1f}" height="{height:.1f}" '
        f'rx="{radius}" fill="{fill}" stroke="{stroke}" stroke-width="1.2"/>'
    )


def _elbow(x1, y1, x2, y2):
    mid = (x1 + x2) / 2
    return (
        f'<path d="M {x1:.1f} {y1:.1f} H {mid:.1f} V {y2:.1f} H {x2:.1f}" '
        f'fill="none" stroke="{RULE}" stroke-width="1.6"/>'
    )


def _card(service, x, y, brief=False):
    rows = _card_text(service, brief)
    height = _card_height(rows)
    parts = [_box(x, y, CARD_W, height, CARD_FILL, CARD_STROKE)]
    cursor = y + PAD
    for style, line in rows:
        size = {"title": TITLE_SIZE, "outcome": BODY_SIZE, "bullet": BODY_SIZE,
                "bullet-more": BODY_SIZE, "meta": META_SIZE}[style]
        fill = {"title": INK, "outcome": INK, "bullet": MUTED, "bullet-more": MUTED, "meta": MUTED}[style]
        weight = "600" if style == "title" else "400"
        cursor += _row_height(style)
        parts.append(_text(x + PAD, cursor - 5, line, size=size, fill=fill, weight=weight))
    return "\n".join(parts), height


def _identity(profile):
    """The name and headline that make a forwarded image make sense."""
    person = profile.person
    if person is None:
        return "", ""
    return text_of(person.get("name")), text_of(person.get("headline"))


def render_svg(groups, audience=None, brief=False, identity=("", "")):
    if not groups:
        title = "服务菜单"
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="900" height="260" '
            f'font-family="{escape(draw.FONT)}">'
            + _text(MARGIN, 90, title, size=26, weight="700")
            + _text(MARGIN, 130, "这个 profile 还没有 services/ 记录。先写一条服务，再回来。", size=14, fill=MUTED)
            + "</svg>"
        )

    axes = [axis for axis in AXES if axis in groups]
    cat_x = MARGIN + ROOT_W + GAP_X
    card_x = cat_x + CAT_W + GAP_X
    canvas_w = card_x + CARD_W + MARGIN

    # Lay out the cards, one axis block after another.
    blocks = []
    y = HEADER
    for axis in axes:
        cards = []
        card_y = y
        for service in groups[axis]:
            svg, height = _card(service, card_x, card_y, brief)
            cards.append((svg, card_y, height))
            card_y += height + GAP_Y
        block_height = max(card_y - GAP_Y - y, CAT_H)
        blocks.append({"axis": axis, "y": y, "height": block_height, "cards": cards})
        y += block_height + CAT_GAP
    total = y - CAT_GAP

    root_center = (HEADER + total) / 2
    parts = []
    # Root box.
    parts.append(_box(MARGIN, root_center - ROOT_H / 2, ROOT_W, ROOT_H, "#f4efe4", RULE))
    parts.append(
        f'<g text-anchor="middle">'
        f'<text x="{MARGIN + ROOT_W / 2}" y="{root_center - 2}" font-size="17" '
        f'fill="{INK}" font-weight="600">可承接的服务</text>'
        f'<text x="{MARGIN + ROOT_W / 2}" y="{root_center + 20}" font-size="12" fill="{MUTED}">按读者分</text>'
        f"</g>"
    )

    for block in blocks:
        axis = block["axis"]
        cat_center = block["y"] + block["height"] / 2
        cat_y = cat_center - CAT_H / 2
        parts.append(_box(cat_x, cat_y, CAT_W, CAT_H, CAT_FILL[axis], CAT_STROKE[axis]))
        parts.append(
            f'<g text-anchor="middle">'
            f'<text x="{cat_x + CAT_W / 2}" y="{cat_center - 4}" font-size="17" '
            f'fill="{INK}" font-weight="600">{escape(AXIS_LABEL[axis])}</text>'
            f'<text x="{cat_x + CAT_W / 2}" y="{cat_center + 18}" font-size="12" fill="{MUTED}">'
            f"{escape(AXIS_SUB[axis])}</text>"
            f"</g>"
        )
        parts.append(_elbow(MARGIN + ROOT_W, root_center, cat_x, cat_center))
        for svg, card_y, height in block["cards"]:
            parts.append(svg)
            parts.append(_elbow(cat_x + CAT_W, cat_center, card_x, card_y + height / 2))

    name, headline = identity
    if brief and name:
        title = name
        subtitle = headline or "可承接的服务"
    else:
        title = "可承接的服务" if brief else "服务菜单"
        subtitle = (
            "每一个方框都是一件可以被委托的事。"
            if brief
            else "每一个方框都是一件可以被委托的事：交付什么、怎么交付、什么时候买。"
        )
    if audience:
        subtitle += f" 只看 {AXIS_LABEL[audience]}。"
    parts.insert(0, _text(MARGIN, 64, title, size=26, weight="700"))
    parts.insert(1, _text(MARGIN, 92, subtitle, size=13, fill=MUTED))
    parts.insert(
        2,
        _text(MARGIN, total + 34, FOOTNOTE, size=12, fill=MUTED),
    )

    height = total + FOOTER
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{canvas_w}" height="{height}" '
        f'font-family="{escape(draw.FONT)}">'
        + "\n".join(parts)
        + "</svg>"
    )


def render_html(groups, audience=None, brief=False, identity=("", "")):
    return draw.page(
        render_svg(groups, audience, brief, identity),
        title=identity[0] if brief and identity[0] else ("可承接的服务" if brief else "服务菜单"),
        generator="resume-builder tools/service_map.py",
        hint=(
            "浏览器里 <code>⌘P</code> / <code>Ctrl+P</code> 可存为 PDF。"
            "记录未确认时，这份菜单仍是主张 —— 服务是从简历推断的，要本人确认。"
        ),
    )


def build(profile, audience=None, brief=False):
    groups, missing = collect(profile, audience)
    return render_html(groups, audience, brief, _identity(profile)), groups, missing


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #


def main(argv=None):
    parser = argparse.ArgumentParser(description="Render the service menu as one HTML page.")
    parser.add_argument("profile", help="profile directory, e.g. user/<profile>")
    parser.add_argument("--audience", choices=AXES, help="only services for this reader")
    parser.add_argument("--out", help="output path (default: <profile>/out/services.html)")
    parser.add_argument("--png", help="also write a PNG there (keeps a .svg beside it)")
    parser.add_argument(
        "--brief",
        action="store_true",
        help="keep only the name and the promise (the tree, as a share image)",
    )
    args = parser.parse_args(argv)

    profile = load_profile(Path(args.profile))
    if profile.errors:
        for error in profile.errors:
            print(f"error: {error}", file=sys.stderr)
        return 1

    out = Path(args.out) if args.out else profile.root / "out" / "services.html"
    page, groups, missing = build(profile, args.audience, args.brief)
    for warning in missing:
        print(f"warning: {warning}", file=sys.stderr)
    if not groups:
        print("error: no service records in this profile", file=sys.stderr)
        return 1

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding="utf-8")
    total = sum(len(records) for records in groups.values())
    print(f"wrote {out}: {total} services, {len(groups)} reader group(s)")

    if args.png:
        png = Path(args.png)
        svg = png.with_suffix(".svg")
        svg.parent.mkdir(parents=True, exist_ok=True)
        svg.write_text(
            render_svg(groups, args.audience, args.brief, _identity(profile)),
            encoding="utf-8",
        )
        try:
            raster.convert(svg, png)
        except raster.RasterError as error:
            print(f"error: {error}", file=sys.stderr)
            return 1
        print(f"wrote {png} and {svg.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
