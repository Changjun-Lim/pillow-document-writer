import shutil
from pathlib import Path

import pytest
from fontTools.ttLib import TTCollection, TTFont

from pillow_document.document_writer import DocumentWriter
from pillow_document.font_file import (
    FS_SELECTION_BOLD,
    FS_SELECTION_ITALIC,
    FS_SELECTION_REGULAR,
    MAC_STYLE_BOLD,
    get_regular_face,
)
from pillow_document.font_finder import (
    DEFAULT_FONT_CANDIDATES,
    FontFinder,
    current_platform,
    get_default_font_candidates,
    get_system_font_directories,
)
from pillow_document.font_manager import BUILTIN_FONT, FontManager


@pytest.fixture
def font_file(test_font_path):
    """Path of a real font file usable as a stand-in for a system font."""
    return test_font_path


def make_face(
    source, family="Test Family", style="Regular", fs_selection=0, weight=400
):
    """Copy a font and give it the given names and OS/2 style flags."""
    face = TTFont(source)
    name_table = face["name"]
    name_table.removeNames(nameID=16)
    name_table.removeNames(nameID=17)
    name_table.setName(family, 1, 3, 1, 0x409)
    name_table.setName(style, 2, 3, 1, 0x409)
    name_table.setName(f"{family} {style}", 4, 3, 1, 0x409)
    face["OS/2"].fsSelection = fs_selection
    face["OS/2"].usWeightClass = weight
    return face


def save_collection(path, faces):
    collection = TTCollection()
    collection.fonts = faces
    collection.save(str(path))
    return path


@pytest.fixture
def ttc_file(tmp_path, font_file):
    """A .ttc file whose regular face is the second one (face index 1)."""
    return save_collection(
        tmp_path / "TestCollection.ttc",
        [
            make_face(
                font_file, style="Bold", fs_selection=FS_SELECTION_BOLD, weight=700
            ),
            make_face(font_file, style="Regular", fs_selection=FS_SELECTION_REGULAR),
        ],
    )


@pytest.fixture
def font_dir(tmp_path, font_file):
    """A fake system font directory holding one font in a subdirectory."""
    sub_dir = tmp_path / "truetype"
    sub_dir.mkdir()
    shutil.copy(font_file, sub_dir / "TestSans.ttf")
    return tmp_path


def test_get_system_font_finds_font_by_file_stem(font_dir):
    manager = FontManager(font_directories=[font_dir])

    font = manager.get_system_font("testsans")

    assert font.path == font_dir / "truetype" / "TestSans.ttf"
    assert font.face_index == 0


def test_get_system_font_returns_none_when_not_found(font_dir):
    manager = FontManager(font_directories=[font_dir])

    assert manager.get_system_font("NoSuchFont") is None


def test_get_system_font_finds_font_by_family_name(tmp_path, font_file):
    path = tmp_path / "tf1.ttf"  # File name unrelated to the font name
    make_face(font_file, family="Test Family").save(str(path))
    manager = FontManager(font_directories=[tmp_path])

    assert manager.get_system_font("test family") == (path, 0)
    assert manager.ensure_font("Test Family") == "Test Family"


def test_get_system_font_finds_face_in_ttc_by_name(ttc_file):
    manager = FontManager(font_directories=[ttc_file.parent])

    assert manager.get_system_font("Test Family") == (ttc_file, 1)
    assert manager.get_system_font("Test Family Bold") == (ttc_file, 0)


def test_get_system_font_skips_unreadable_font_files(tmp_path, font_file):
    (tmp_path / "broken.ttf").write_bytes(b"not a font")
    path = tmp_path / "tf1.ttf"
    make_face(font_file, family="Test Family").save(str(path))
    manager = FontManager(font_directories=[tmp_path])

    assert manager.get_system_font("Test Family") == (path, 0)


def test_ensure_font_accepts_upper_case_extension(tmp_path, font_file):
    upper_case_path = tmp_path / "TESTSANS.TTF"
    shutil.copy(font_file, upper_case_path)
    manager = FontManager(font_directories=[])

    name = manager.ensure_font(str(upper_case_path))

    assert manager.get_font(name).path == upper_case_path


@pytest.fixture
def my_font_file(tmp_path, font_file):
    """A font file "MyFont.ttf" whose family name is "My Font"."""
    path = tmp_path / "MyFont.ttf"
    make_face(font_file, family="My Font").save(str(path))
    return path


@pytest.mark.parametrize("font_name", ["My Font", "my font", "My Font Regular"])
def test_font_file_can_be_used_by_its_font_name_afterwards(my_font_file, font_name):
    manager = FontManager(font_directories=[])
    name = manager.ensure_font(my_font_file)

    assert manager.ensure_font(font_name) == name
    assert manager.get_font(name).path == my_font_file


def test_font_file_cannot_be_used_by_its_file_name(my_font_file, caplog):
    manager = FontManager(font_directories=[])
    manager.ensure_font(my_font_file)

    assert manager.ensure_font("MyFont") == manager.default_font
    assert "Font not found: 'MyFont'" in caplog.text


def test_font_name_of_font_file_is_unknown_before_the_file_is_given(my_font_file):
    manager = FontManager(font_directories=[])

    assert manager.ensure_font("My Font") == manager.default_font


def test_font_name_refers_to_font_file_given_most_recently(tmp_path, font_file):
    first = tmp_path / "first.ttf"
    second = tmp_path / "second.ttf"
    for path in (first, second):
        make_face(font_file, family="My Font").save(str(path))
    manager = FontManager(font_directories=[])

    for path in (first, second, first):
        manager.ensure_font(path)

    assert manager.get_font(manager.ensure_font("My Font")).path == first


@pytest.fixture
def writer_with_default_testsans(monkeypatch, font_dir):
    """A writer whose default font is the installed font "TestSans"."""
    monkeypatch.setattr(
        "pillow_document.font_manager.system_font_finder",
        lambda: FontFinder([font_dir]),
    )
    monkeypatch.setattr(
        "pillow_document.font_finder.get_default_font_candidates",
        lambda: ("TestSans",),
    )
    writer = DocumentWriter(width=200, height=200)
    assert writer.font_manager.default_font == "TestSans"
    return writer


def test_font_file_named_like_default_font_is_drawn_with_that_file(
    tmp_path_factory, font_file, writer_with_default_testsans
):
    """Like a user's "arial.ttf" while the installed Arial is the default font."""
    writer = writer_with_default_testsans
    other_path = tmp_path_factory.mktemp("other") / "TestSans.ttf"
    make_face(font_file, family="Other Family").save(str(other_path))
    writer.write("Hello", font_size=12)  # Caches the default font at size 12

    writer.write("Hello", font=other_path, font_size=12)

    other = writer.font_manager.ensure_font(other_path)
    assert writer._get_or_create_font_object(other, 12).path == str(other_path)


def test_font_file_named_like_default_font_does_not_change_default_font(
    tmp_path_factory, font_dir, font_file, writer_with_default_testsans
):
    writer = writer_with_default_testsans
    other_path = tmp_path_factory.mktemp("other") / "TestSans.ttf"
    make_face(font_file, family="Other Family").save(str(other_path))

    writer.write("Hello", font=other_path)
    writer.write("Hello", font_size=30)

    installed_path = font_dir / "truetype" / "TestSans.ttf"
    assert writer.font_manager.get_font("TestSans").path == installed_path
    font_object = writer._get_or_create_font_object(writer._default_font, 30)
    assert font_object.path == str(installed_path)


def test_font_file_takes_precedence_over_installed_font_of_same_font_name(
    tmp_path_factory, font_dir, font_file, writer_with_default_testsans
):
    writer = writer_with_default_testsans
    fm = writer.font_manager
    installed_path = font_dir / "truetype" / "TestSans.ttf"
    attached_path = tmp_path_factory.mktemp("attached") / "Attached.ttf"
    make_face(font_file, family="Test Sans").save(str(attached_path))
    writer.write("Hello", font="Test Sans", font_size=12)
    assert fm.get_font(fm.ensure_font("Test Sans")).path == installed_path

    writer.write("Hello", font=attached_path, font_size=12)

    name = fm.ensure_font("Test Sans")
    assert fm.get_font(name).path == attached_path
    assert writer._get_or_create_font_object(name, 12).path == str(attached_path)
    # The default font is unchanged.
    default_object = writer._get_or_create_font_object(writer._default_font, 12)
    assert default_object.path == str(installed_path)


def test_windows_font_directories_follow_environment(monkeypatch, tmp_path):
    monkeypatch.setenv("WINDIR", str(tmp_path / "Win"))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "Local"))

    assert get_system_font_directories("win32") == (
        tmp_path / "Win" / "Fonts",
        tmp_path / "Local" / "Microsoft" / "Windows" / "Fonts",
    )


def test_freedesktop_font_directories_follow_xdg_environment(monkeypatch):
    monkeypatch.setenv("XDG_DATA_DIRS", "/opt/share::/usr/share")
    monkeypatch.setenv("XDG_DATA_HOME", "/home/user/data")

    assert get_system_font_directories("other") == (
        Path("/opt/share/fonts"),
        Path("/usr/share/fonts"),
        Path("/home/user/data/fonts"),
        Path.home() / ".fonts",
    )


def test_freedesktop_font_directories_default_without_xdg_environment(
    monkeypatch,
):
    monkeypatch.delenv("XDG_DATA_DIRS", raising=False)
    monkeypatch.setenv("XDG_DATA_HOME", "")  # Empty is treated as unset.

    assert get_system_font_directories("other") == (
        Path("/usr/local/share/fonts"),
        Path("/usr/share/fonts"),
        Path.home() / ".local" / "share" / "fonts",
        Path.home() / ".fonts",
    )


@pytest.mark.parametrize(
    ("sys_platform", "expected"),
    [
        ("win32", "win32"),
        ("darwin", "darwin"),
        ("linux", "other"),
        ("freebsd14", "other"),
    ],
)
def test_current_platform(monkeypatch, sys_platform, expected):
    monkeypatch.setattr("sys.platform", sys_platform)

    assert current_platform() == expected


def test_default_font_candidates_cannot_be_modified():
    with pytest.raises(TypeError):
        DEFAULT_FONT_CANDIDATES["win32"] = ("comic",)


def test_ensure_font_registers_system_font(font_dir):
    manager = FontManager(font_directories=[font_dir])

    assert manager.ensure_font("TestSans") == "TestSans"
    assert "TestSans" in manager.fonts


def test_ensure_font_selects_regular_face_of_ttc(ttc_file):
    manager = FontManager(font_directories=[])

    name = manager.ensure_font(str(ttc_file))

    assert manager.get_font(name).face_index == 1
    assert manager.get_unsupported_chars(name, "Hello") == []
    assert manager.create_font_object(name, 12).getlength("Hello") > 0


def test_regular_face_without_regular_flag_is_first_upright_face(tmp_path, font_file):
    path = save_collection(
        tmp_path / "NoRegularFlag.ttc",
        [
            make_face(font_file, style="Italic", fs_selection=FS_SELECTION_ITALIC),
            make_face(font_file, style="Bold", fs_selection=FS_SELECTION_BOLD),
            make_face(font_file, style="Book"),
            make_face(font_file, style="Light"),
        ],
    )

    assert get_regular_face(path).face_index == 2


def test_regular_face_falls_back_to_mac_style_without_os2_table(tmp_path, font_file):
    bold = make_face(font_file, style="Bold")
    bold["head"].macStyle = MAC_STYLE_BOLD
    regular = make_face(font_file, style="Regular")
    regular["head"].macStyle = 0
    for face in (bold, regular):
        del face["OS/2"]
    path = save_collection(tmp_path / "NoOS2.ttc", [bold, regular])

    assert get_regular_face(path).face_index == 1


@pytest.mark.parametrize(
    ("platform", "file_name"),
    [("win32", "arial.ttf"), ("darwin", "Helvetica.ttc"), ("other", "DejaVuSans.ttf")],
)
def test_default_font_is_os_default_font(tmp_path, font_file, platform, file_name):
    if file_name.endswith(".ttc"):
        save_collection(tmp_path / file_name, [make_face(font_file)])
    else:
        shutil.copy(font_file, tmp_path / file_name)

    manager = FontManager(
        font_directories=[tmp_path],
        default_font_candidates=get_default_font_candidates(platform),
    )

    assert manager.default_font == file_name.rsplit(".", 1)[0]
    assert manager.get_font(manager.default_font).path == tmp_path / file_name


def test_default_font_follows_candidate_order(tmp_path, font_file):
    shutil.copy(font_file, tmp_path / "calibri.ttf")
    shutil.copy(font_file, tmp_path / "segoeui.ttf")

    manager = FontManager(
        font_directories=[tmp_path],
        default_font_candidates=get_default_font_candidates("win32"),
    )

    assert manager.default_font == "segoeui"


@pytest.mark.parametrize("broken_file", ["arial.ttc", "arial.ttf"])
def test_default_font_skips_unreadable_candidate(tmp_path, font_file, broken_file):
    (tmp_path / broken_file).write_bytes(b"not a font")
    shutil.copy(font_file, tmp_path / "segoeui.ttf")

    manager = FontManager(
        font_directories=[tmp_path], default_font_candidates=["arial", "segoeui"]
    )

    assert manager.default_font == "segoeui"


def test_find_skips_unreadable_file_matched_by_file_stem(tmp_path):
    (tmp_path / "arial.ttc").write_bytes(b"not a font")

    assert FontFinder([tmp_path]).find("arial") is None


def test_refresh_finds_fonts_installed_after_scan(tmp_path, font_file):
    finder = FontFinder([tmp_path])
    assert finder.find("TestSans") is None

    shutil.copy(font_file, tmp_path / "TestSans.ttf")
    assert finder.find("TestSans") is None  # The earlier scan is kept.

    finder.refresh()
    assert finder.find("TestSans") == (tmp_path / "TestSans.ttf", 0)


def test_default_font_falls_back_to_builtin_font(tmp_path, caplog):
    manager = FontManager(font_directories=[tmp_path])

    assert manager.default_font == BUILTIN_FONT
    assert "No default system font was found" in caplog.text
    assert manager.get_unsupported_chars(BUILTIN_FONT, "Hello") == []
    assert manager.create_font_object(BUILTIN_FONT, 20).getlength("Hello") > 0


def test_unknown_font_falls_back_to_builtin_font(tmp_path):
    manager = FontManager(font_directories=[tmp_path])

    assert manager.ensure_font("NoSuchFont") == BUILTIN_FONT


def test_document_writer_works_without_system_fonts(monkeypatch, tmp_path):
    monkeypatch.setattr(
        "pillow_document.font_manager.system_font_finder",
        lambda: FontFinder([tmp_path]),
    )
    writer = DocumentWriter(width=200, height=200)

    writer.write_line("Hello")
    writer.save(tmp_path / "out.png")

    assert writer.font_manager.default_font == BUILTIN_FONT
    assert (tmp_path / "out.png").exists()


@pytest.mark.parametrize("as_type", [str, Path])
def test_ensure_font_accepts_font_file_as_str_or_path(font_file, as_type):
    manager = FontManager(font_directories=[])

    name = manager.ensure_font(as_type(font_file))

    assert manager.get_font(name).path == font_file
    assert manager.ensure_font(as_type(font_file)) == name


def test_ensure_font_accepts_font_name_given_as_path(font_dir):
    manager = FontManager(font_directories=[font_dir])

    assert manager.ensure_font(Path("TestSans")) == "TestSans"


@pytest.mark.parametrize(
    ("kind", "found"),
    [("name", True), ("path", True), ("unknown", False)],
)
def test_page_number_font_accepts_name_or_path(monkeypatch, font_dir, kind, found):
    monkeypatch.setattr(
        "pillow_document.font_manager.system_font_finder",
        lambda: FontFinder([font_dir]),
    )
    font_path = font_dir / "truetype" / "TestSans.ttf"
    font = {"name": "Test Sans", "path": font_path, "unknown": "NoSuchFont"}[kind]
    writer = DocumentWriter(width=200, height=200)

    writer.set_page_number(font=font)
    writer.write_line("Hello")
    writer.save(font_dir / "out.png")

    resolved = writer._page_number_config["font"]
    if found:
        assert writer.font_manager.get_font(resolved).path == font_path
    else:
        assert resolved == writer.font_manager.default_font
    assert (font_dir / "out.png").exists()
