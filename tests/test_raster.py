"""Tests for the SVG-to-PNG helper."""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from support import TOOLS  # noqa: F401  (puts tools/ on sys.path)

import raster

SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="120" height="60">'
    '<rect x="0" y="0" width="120" height="60" fill="#f8ebe6"/>'
    '<text x="8" y="36" font-family="PingFang SC" font-size="16" fill="#1f1d1a">服务</text>'
    "</svg>"
)


class ConverterDiscovery(unittest.TestCase):
    def test_lists_only_what_is_on_path(self):
        def which(name):
            return name if name == "sips" else None

        with mock.patch.object(raster.shutil, "which", side_effect=which):
            self.assertEqual(raster.available(), ("sips",))

    def test_no_converter_is_one_clear_error(self):
        with mock.patch.object(raster.shutil, "which", return_value=None):
            with self.assertRaises(raster.RasterError) as caught:
                raster.convert("page.svg", "page.png")
        message = str(caught.exception)
        self.assertIn("sips", message)
        self.assertIn("HTML", message)


class ConvertWithTheMachine(unittest.TestCase):
    def setUp(self):
        if not raster.available():
            self.skipTest("no SVG rasteriser on this machine")

    def test_writes_a_real_png(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "page.svg"
            target = Path(folder) / "page.png"
            source.write_text(SVG, encoding="utf-8")
            self.assertEqual(raster.convert(source, target), target)
            self.assertEqual(target.read_bytes()[:8], b"\x89PNG\r\n\x1a\n")

    def test_failure_leaves_no_half_written_file(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "page.svg"
            target = Path(folder) / "page.png"
            source.write_text(SVG, encoding="utf-8")
            target.write_bytes(b"")
            with mock.patch.object(raster, "available", return_value=("sips",)):
                with mock.patch.object(raster.subprocess, "run") as run:
                    run.return_value.returncode = 1
                    run.return_value.stderr = b"boom"
                    with self.assertRaises(raster.RasterError):
                        raster.convert(source, target)
            self.assertFalse(target.exists())
