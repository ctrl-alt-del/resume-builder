"""Turn a rendered SVG into a PNG with whatever converter the machine has.

Standard library only, no network. The converters are ordinary programs:
`sips` ships with macOS, `rsvg-convert` / `cairosvg` / `inkscape` are
common elsewhere. When none is present the caller gets one clear error
instead of a half-written file — the HTML page never needs one.

Usage:
    from raster import convert
    convert(Path("out/services.svg"), Path("out/services.png"))
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

CONVERTERS = ("sips", "rsvg-convert", "cairosvg", "inkscape")

MESSAGE = (
    "没有可用的 SVG 转 PNG 工具（试过 "
    + "、".join(CONVERTERS)
    + "）。macOS 自带 sips；Linux 上装 librsvg（rsvg-convert）或 cairosvg 才有 PNG。"
    "  HTML 页面不需要任何转换器。"
)


class RasterError(RuntimeError):
    pass


def available():
    """Converter names present on PATH, in preference order."""
    return tuple(name for name in CONVERTERS if shutil.which(name))


def _command(name, source, target):
    if name == "sips":
        return ["sips", "-s", "format", "png", str(source), "--out", str(target)]
    if name == "rsvg-convert":
        return ["rsvg-convert", "-o", str(target), str(source)]
    if name == "cairosvg":
        return ["cairosvg", str(source), "-o", str(target)]
    if name == "inkscape":
        return ["inkscape", str(source), "--export-type=png", f"--export-filename={target}"]
    raise RasterError(f"unknown converter: {name}")


def convert(source, target):
    """Rasterise `source` (a standalone .svg) into `target` (a .png)."""
    source = Path(source)
    target = Path(target)
    names = available()
    if not names:
        raise RasterError(MESSAGE)
    target.parent.mkdir(parents=True, exist_ok=True)
    problem = None
    for name in names:
        result = subprocess.run(
            _command(name, source, target),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
        if result.returncode == 0 and target.exists() and target.stat().st_size > 0:
            return target
        detail = result.stderr.decode("utf-8", "replace").strip()
        problem = f"{name}: {detail}" if detail else f"{name} failed"
    if target.exists() and target.stat().st_size == 0:
        target.unlink()
    raise RasterError(f"PNG 转换失败（{problem}）")
