import logging
import os
from collections.abc import Iterable
from pathlib import Path

from PIL import ImageFont

from pillow_document.font_file import (
    FontFacePath,
    get_regular_face,
    is_font_file,
    read_supported_codepoints,
)
from pillow_document.font_finder import FontFinder, system_font_finder

logger = logging.getLogger(__name__)
logger.addHandler(logging.NullHandler())

#: Name of Pillow's built-in font, used when no system font can be found.
BUILTIN_FONT = "<pillow-builtin>"


class FontManager:
    """Resolve font names and font file paths, and create Pillow font objects.

    Parameters
    ----------
    font_directories : iterable of path-like, optional
        Directories searched for installed fonts. Defaults to the font
        directories of the current operating system.
    default_font_candidates : iterable of str, optional
        File names (without extension) tried in order to choose the default
        font. Defaults to the candidates of the current operating system.
    """

    def __init__(
        self,
        font_directories: Iterable[str | os.PathLike[str]] | None = None,
        default_font_candidates: Iterable[str] | None = None,
    ) -> None:
        self._fonts: dict[str, FontFacePath | None] = {BUILTIN_FONT: None}
        self._supported_codepoints: dict[str, frozenset[int]] = {}
        if font_directories is None:
            # The system fonts are scanned once and shared by every FontManager.
            self._font_finder = system_font_finder()
        else:
            self._font_finder = FontFinder(font_directories)
        self.default_font = self._find_default_font(default_font_candidates)

    @property
    def fonts(self) -> list[str]:
        return list(self._fonts.keys())

    def get_font(self, font_name: str) -> FontFacePath | None:
        """Return the font face registered as ``font_name``.

        Returns None for an unregistered name and for BUILTIN_FONT.
        """
        return self._fonts.get(font_name)

    def create_font_object(
        self, font_name: str, size: int
    ) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
        if font_name == BUILTIN_FONT:
            return ImageFont.load_default(size)
        font = self._fonts[font_name]
        return ImageFont.truetype(str(font.path), size, index=font.face_index)

    def ensure_font(self, font: str | os.PathLike[str]) -> str:
        """Register ``font`` if needed and return the name it is registered as.

        ``font`` is a font name (e.g. "Arial") or the path of a .ttf, .otf or
        .ttc file, given as a string or a path-like object. If the font cannot
        be found, the default font is returned with a warning.
        """
        if is_font_file(font):
            return self._ensure_font_file(Path(font))
        name = os.fspath(font)
        if name in self._fonts:
            return name
        system_font = self.get_system_font(name)
        if system_font is not None:
            self._register_font(name, system_font)
            return name
        logger.warning(
            "Font not found: '%s'. Falling back to default font '%s'.",
            name,
            self.default_font,
        )
        return self.default_font

    def _ensure_font_file(self, path: Path) -> str:
        if not path.exists():
            logger.warning(
                "Font file not found: '%s'. Falling back to default font '%s'.",
                path,
                self.default_font,
            )
            return self.default_font
        name = path.stem
        self._register_font(name, get_regular_face(path))
        return name

    def get_system_font(self, font_name: str) -> FontFacePath | None:
        """Find an installed font by file name or font name, ignoring case."""
        return self._font_finder.find(font_name)

    def _find_default_font(self, candidates: Iterable[str] | None) -> str:
        font = self._font_finder.find_default(candidates)
        if font is None:
            logger.warning(
                "No default system font was found. Falling back to Pillow's "
                "built-in font. Pass a font file path to use a specific font."
            )
            return BUILTIN_FONT
        name = font.path.stem
        self._register_font(name, font)
        return name

    def _register_font(self, name: str, font: FontFacePath):
        self._fonts[name] = font
        self._supported_codepoints[name] = read_supported_codepoints(font)

    def get_unsupported_chars(self, font: str, text: str) -> list[str]:
        """Return the characters of ``text`` that ``font`` has no glyph for.

        The built-in font cannot be inspected, so nothing is reported for it.
        """
        supported_codepoints = self._supported_codepoints.get(font)
        if supported_codepoints is None:
            return []
        unsupported_chars = []
        for char in text:
            if char == "\n":
                continue
            codepoint = ord(char)
            if codepoint not in supported_codepoints:
                unsupported_chars.append(char)
        return unsupported_chars
