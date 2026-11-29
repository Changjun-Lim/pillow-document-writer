from pathlib import Path

import pytest
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen

from pillow_document.font_file import FS_SELECTION_REGULAR

UNITS_PER_EM = 1000
NARROW_CHARS = set("fijlrt!'.,:;|")
WIDE_CHARS = set("MWmw")


def _advance_width(char: str) -> int:
    if char == " ":
        return 300
    if char in NARROW_CHARS:
        return 300
    if char in WIDE_CHARS:
        return 900
    return 550


def build_test_font(path: Path) -> Path:
    """Build a small TrueType font covering printable ASCII.

    Every glyph is a box, and the widths are fixed per character class, so text
    measurements are identical on every operating system.
    """
    chars = [chr(codepoint) for codepoint in range(0x20, 0x7F)]
    glyph_names = {char: f"uni{ord(char):04X}" for char in chars}
    glyph_order = [".notdef", *glyph_names.values()]

    glyphs = {}
    metrics = {}
    for char, glyph_name in [(None, ".notdef"), *glyph_names.items()]:
        width = 550 if char is None else _advance_width(char)
        pen = TTGlyphPen(None)
        if char != " ":
            pen.moveTo((50, 0))
            pen.lineTo((50, 700))
            pen.lineTo((width - 50, 700))
            pen.lineTo((width - 50, 0))
            pen.closePath()
        glyphs[glyph_name] = pen.glyph()
        metrics[glyph_name] = (width, 0 if char == " " else 50)

    builder = FontBuilder(UNITS_PER_EM, isTTF=True)
    builder.setupGlyphOrder(glyph_order)
    builder.setupCharacterMap({ord(char): name for char, name in glyph_names.items()})
    builder.setupGlyf(glyphs)
    builder.setupHorizontalMetrics(metrics)
    builder.setupHorizontalHeader(ascent=800, descent=-200)
    builder.setupNameTable({"familyName": "Test Sans", "styleName": "Regular"})
    builder.setupOS2(
        sTypoAscender=800,
        sTypoDescender=-200,
        usWinAscent=800,
        usWinDescent=200,
        fsSelection=FS_SELECTION_REGULAR,
    )
    builder.setupPost()
    builder.save(str(path))
    return path


@pytest.fixture(scope="session")
def test_font_path(tmp_path_factory) -> Path:
    """Path of a generated test font (family "Test Sans")."""
    return build_test_font(tmp_path_factory.mktemp("fonts") / "TestSans.ttf")
