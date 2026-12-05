"""Find fonts in font directories, such as those of the operating system."""

import functools
import logging
import os
import sys
from collections.abc import Iterable, Mapping
from operator import attrgetter
from pathlib import Path
from types import MappingProxyType
from typing import Final, Literal

from fontTools.ttLib import TTLibError

from pillow_document.font_file import (
    FaceInfo,
    FontFacePath,
    StrPath,
    get_regular_face,
    is_font_file,
    read_face_infos,
    read_supported_codepoints,
)

logger = logging.getLogger(__name__)
logger.addHandler(logging.NullHandler())

#: Platforms with their own font locations. Every platform other than macOS
#: and Windows (Linux, BSD, ...) is treated as a freedesktop.org system.
Platform = Literal["darwin", "win32", "other"]

#: File names (without extension, case-insensitive) of fonts that ship with each
#: platform, tried in order to choose the default font.
DEFAULT_FONT_CANDIDATES: Final[Mapping[Platform, tuple[str, ...]]] = MappingProxyType(
    {
        "darwin": ("Helvetica", "Arial", "Geneva"),
        "win32": ("arial", "segoeui", "calibri"),
        "other": (
            "DejaVuSans",
            "LiberationSans-Regular",
            "NotoSans-Regular",
            "FreeSans",
        ),
    }
)

# Errors raised for missing, unreadable or malformed font files.
_FONT_READ_ERRORS = (TTLibError, OSError, KeyError, ValueError)


def current_platform() -> Platform:
    """Return the platform whose font locations apply to this process."""
    if sys.platform == "darwin":
        return "darwin"
    if sys.platform == "win32":
        return "win32"
    return "other"


def get_default_font_candidates(platform: Platform | None = None) -> tuple[str, ...]:
    """Return the default font candidates of ``platform`` (default: current)."""
    return DEFAULT_FONT_CANDIDATES[platform or current_platform()]


def get_system_font_directories(platform: Platform | None = None) -> tuple[Path, ...]:
    """Return the font directories of ``platform`` (default: current).

    Environment variables such as WINDIR and XDG_DATA_HOME are read on each call.
    """
    home = Path.home()
    match platform or current_platform():
        case "darwin":
            return (
                Path("/Library/Fonts"),
                Path("/System/Library/Fonts"),
                home / "Library" / "Fonts",
            )
        case "win32":
            windir = _env_path("WINDIR", Path(r"C:\Windows"))
            local_app_data = _env_path("LOCALAPPDATA", home / "AppData" / "Local")
            return (
                windir / "Fonts",
                local_app_data / "Microsoft" / "Windows" / "Fonts",
            )
        case _:
            # XDG Base Directory Specification, plus the legacy ~/.fonts.
            # The specification separates XDG_DATA_DIRS with ":" on every OS.
            data_dirs = os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share"
            data_home = _env_path("XDG_DATA_HOME", home / ".local" / "share")
            return (
                *(
                    Path(data_dir) / "fonts"
                    for data_dir in data_dirs.split(":")
                    if data_dir
                ),
                data_home / "fonts",
                home / ".fonts",
            )


def _env_path(name: str, default: Path) -> Path:
    """Return the path in environment variable ``name``, or ``default`` if unset."""
    value = os.environ.get(name)
    return Path(value) if value else default


class FontFinder:
    """Find fonts among the font files under a set of directories.

    The directories are scanned on first use and the result is kept until
    refresh() is called. Font files are opened only when a font cannot be
    found by its file name.

    Parameters
    ----------
    directories : iterable of path-like
        Directories searched recursively for font files.
    """

    def __init__(self, directories: Iterable[StrPath]) -> None:
        self._directories = tuple(Path(directory) for directory in directories)

    def __repr__(self) -> str:
        return f"{type(self).__name__}({list(self._directories)!r})"

    @property
    def directories(self) -> tuple[Path, ...]:
        return self._directories

    @functools.cached_property
    def font_files(self) -> tuple[Path, ...]:
        """Font files under the directories in a stable order. None is opened."""
        font_files = []
        for directory in self._directories:
            for root, dir_names, file_names in os.walk(directory):
                dir_names.sort()
                for file_name in sorted(file_names):
                    path = Path(root) / file_name
                    if is_font_file(path):
                        font_files.append(path)
        return tuple(font_files)

    def find(self, font_name: str) -> FontFacePath | None:
        """Find a font, ignoring case. Return None if not found.

        ``font_name`` is matched first against file names without extension
        (e.g. "arial"), then against family and full names (e.g. "Arial",
        "Arial Bold"). Unreadable font files are skipped.
        """
        key = font_name.casefold()
        face = self._find_by_file_stem(key)
        return face if face is not None else self._by_name.get(key)

    def find_default(
        self, candidates: Iterable[str] | None = None
    ) -> FontFacePath | None:
        """Return the first readable font of ``candidates``, or None.

        ``candidates`` are file names without extension, tried in order. They
        default to DEFAULT_FONT_CANDIDATES of the current platform.
        """
        if candidates is None:
            candidates = get_default_font_candidates()
        faces = (self._find_by_file_stem(name.casefold()) for name in candidates)
        return next((face for face in faces if face is not None), None)

    def refresh(self) -> None:
        """Forget the scan, so that the next lookup sees the current files."""
        for name in ("font_files", "_by_file_stem", "_by_name"):
            self.__dict__.pop(name, None)

    @functools.cached_property
    def _by_file_stem(self) -> dict[str, Path]:
        """Map lower-cased file names without extension to font files."""
        index: dict[str, Path] = {}
        for path in self.font_files:
            index.setdefault(path.stem.casefold(), path)
        return index

    @functools.cached_property
    def _by_name(self) -> dict[str, FontFacePath]:
        """Map lower-cased family and full names to their most regular face.

        Every font file is opened, so this is built only when a font cannot be
        found by its file name.
        """
        # The sort is stable, so among faces of the same priority the one in
        # the earlier file wins.
        face_infos = sorted(
            (info for path in self.font_files for info in _read_face_infos(path)),
            key=attrgetter("regular_priority"),
        )
        index: dict[str, FontFacePath] = {}
        for info in face_infos:
            for name in info.names:
                index.setdefault(name, info.font)
        return index

    def _find_by_file_stem(self, key: str) -> FontFacePath | None:
        path = self._by_file_stem.get(key)
        return None if path is None else _read_regular_face(path)


@functools.cache
def system_font_finder() -> FontFinder:
    """Return the finder of this system's font directories, shared process-wide."""
    return FontFinder(get_system_font_directories())


def _read_regular_face(path: Path) -> FontFacePath | None:
    """Return the regular face of a font file, or None if it cannot be read.

    Reading the character map checks that the face is usable. It is cached, so
    the file is not read again when the font is registered.
    """
    try:
        face = get_regular_face(path)
        read_supported_codepoints(face)
    except _FONT_READ_ERRORS as error:
        logger.debug("Skipping unreadable font file '%s': %s", path, error)
        return None
    return face


def _read_face_infos(path: Path) -> list[FaceInfo]:
    """Return the faces of a font file, or [] if it cannot be read."""
    try:
        return read_face_infos(path)
    except _FONT_READ_ERRORS as error:
        logger.debug("Skipping unreadable font file '%s': %s", path, error)
        return []
