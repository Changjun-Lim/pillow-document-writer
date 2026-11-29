"""Read the information stored inside font files.

This is the innermost layer of the package. End users never handle its objects
directly: FontManager and FontFinder build them from the font names and
paths users give. Functions here accept plain paths (``str`` or path-like) and
convert them, so callers do not have to.
"""

import functools
import itertools
import os
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path
from typing import NamedTuple

from fontTools.ttLib import TTCollection, TTFont

__all__ = [
    "FS_SELECTION_BOLD",
    "FS_SELECTION_ITALIC",
    "FS_SELECTION_REGULAR",
    "MAC_STYLE_BOLD",
    "MAC_STYLE_ITALIC",
    "SUPPORTED_EXTENSIONS",
    "FaceInfo",
    "FontFacePath",
    "StrPath",
    "get_regular_face",
    "is_font_file",
    "read_face_infos",
    "read_supported_codepoints",
]

#: A file path given as a string or a path-like object.
StrPath = str | os.PathLike[str]

SUPPORTED_EXTENSIONS = (".ttf", ".otf", ".ttc")
# Only a font collection holds more than one face.
_COLLECTION_EXTENSION = ".ttc"

# Style bits of the OS/2 table's fsSelection field.
FS_SELECTION_ITALIC = 1 << 0
FS_SELECTION_BOLD = 1 << 5
FS_SELECTION_REGULAR = 1 << 6
# Style bits of the head table's macStyle field (used when OS/2 is missing).
MAC_STYLE_BOLD = 1 << 0
MAC_STYLE_ITALIC = 1 << 1

# Name IDs of the name table used to look up a font by name: family, full name
# and typographic family.
_NAME_IDS = (1, 4, 16)
# IDs that identify a record of the name table. See _get_name().
_PLATFORM_ID_WINDOWS = 3  # Platform ID 1 is Macintosh.
_ENCODING_ID_WINDOWS_UNICODE_BMP = 1
_ENCODING_ID_WINDOWS_UNICODE_FULL = 10
_LANGUAGE_ID_WINDOWS_ENGLISH_US = 0x409


class FontFacePath(NamedTuple):
    """Location of a font face (a style such as Regular or Bold).

    A .ttc file holds several faces, so the path alone cannot identify one.
    Being a tuple, it can also be used as a plain ``(path, face_index)`` pair.
    """

    path: Path
    face_index: int = 0  # Position of the face in a .ttc file. 0 for .ttf/.otf.


class FaceInfo(NamedTuple):
    font: FontFacePath
    names: frozenset[str]  # Lower-cased family and full names.
    regular_priority: int  # See _get_regular_priority().


def is_font_file(path: StrPath) -> bool:
    """Return whether ``path`` has a supported font file extension."""
    return Path(path).suffix.lower() in SUPPORTED_EXTENSIONS


def get_regular_face(path: StrPath) -> FontFacePath:
    """Return the regular face of a font file.

    Only a .ttc file holds several faces; for other files it is face 0 and the
    file is not opened. Among the faces with the best priority, the first one
    is chosen.
    """
    path = Path(path)
    if not _is_collection(path):
        return FontFacePath(path)
    with _open_faces(path) as faces:
        priorities = [_get_regular_priority(face) for face in faces]
    return FontFacePath(path, priorities.index(min(priorities)))


def read_face_infos(path: StrPath) -> list[FaceInfo]:
    """Read the names and regular priority of every face in a font file."""
    path = Path(path)
    with _open_faces(path) as faces:
        return [
            FaceInfo(
                FontFacePath(path, face_index),
                _get_face_names(face),
                _get_regular_priority(face),
            )
            for face_index, face in enumerate(faces)
        ]


@functools.cache
def read_supported_codepoints(font: FontFacePath) -> frozenset[int]:
    """Return the Unicode code points the face has a glyph for.

    The result is cached for the lifetime of the process.
    """
    tt_font = TTFont(str(font.path), fontNumber=font.face_index, lazy=True)
    with closing(tt_font):
        subtables = tt_font["cmap"].tables
        return frozenset(itertools.chain.from_iterable(t.cmap for t in subtables))


def _is_collection(path: Path) -> bool:
    return path.suffix.lower() == _COLLECTION_EXTENSION


@contextmanager
def _open_faces(path: Path) -> Iterator[list[TTFont]]:
    """Open every face of a font file without loading its tables up front."""
    if _is_collection(path):
        with closing(TTCollection(str(path), lazy=True)) as collection:
            yield collection.fonts
    else:
        with closing(TTFont(str(path), lazy=True)) as face:
            yield [face]


def _get_regular_priority(face: TTFont) -> int:
    """Return how likely a face is the regular one. Smaller is more regular.

    0: marked as regular, 1: neither bold nor italic, 2: bold or italic.
    """
    if _has_regular_flag(face):
        return 0
    if not _is_bold_or_italic(face):
        return 1
    return 2


def _has_regular_flag(face: TTFont) -> bool:
    return "OS/2" in face and bool(face["OS/2"].fsSelection & FS_SELECTION_REGULAR)


def _is_bold_or_italic(face: TTFont) -> bool:
    if "OS/2" in face:
        return bool(
            face["OS/2"].fsSelection & (FS_SELECTION_BOLD | FS_SELECTION_ITALIC)
        )
    return bool(face["head"].macStyle & (MAC_STYLE_BOLD | MAC_STYLE_ITALIC))


def _get_face_names(face: TTFont) -> frozenset[str]:
    name_table = face["name"]
    names = (_get_name(name_table, name_id) for name_id in _NAME_IDS)
    return frozenset(name.casefold() for name in names if name)


def _get_name(name_table, name_id: int) -> str | None:
    """Return the string of name ID ``name_id`` in a font's name table.

    The name table can store the same name several times, in records that
    differ in platform ID, encoding ID and language ID. The platform ID tells
    which platform's encoding a record uses; it has nothing to do with the OS
    this code runs on, and every OS can read every record.

    Records with platform ID 3 (Windows) are the ones modern fonts keep up to
    date. Records with platform ID 1 (Macintosh) are a legacy and may hold an
    outdated name, so the record with platform ID 3 and language ID 0x409
    (English, United States) is used when it exists.

    It is looked up explicitly because getDebugName() of older fontTools
    (e.g. 4.65) returns the first English record, which is usually the one
    with platform ID 1. getDebugName() is used only as a fallback.
    """
    for encoding_id in (
        _ENCODING_ID_WINDOWS_UNICODE_BMP,
        _ENCODING_ID_WINDOWS_UNICODE_FULL,
    ):
        record = name_table.getName(
            name_id,
            _PLATFORM_ID_WINDOWS,
            encoding_id,
            _LANGUAGE_ID_WINDOWS_ENGLISH_US,
        )
        if record is not None:
            try:
                return record.toUnicode()
            except UnicodeDecodeError:
                pass
    return name_table.getDebugName(name_id)
