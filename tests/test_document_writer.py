import pytest
from PIL import Image, ImageOps

from pillow_document.document_writer import DocumentWriter


@pytest.fixture
def writer():
    return DocumentWriter(width=400, height=600, margin=20)


@pytest.fixture
def small_writer():
    """Writer whose page fills up quickly for multi-page tests."""
    return DocumentWriter(width=200, height=60, margin=5)


@pytest.fixture
def sample_image(tmp_path):
    img = Image.new("RGB", (100, 80), color="blue")
    img_path = tmp_path / "sample.png"
    img.save(img_path)
    return img_path


# ---------------------------------------------------------------------------
# margin
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("margin", "expected"),
    [
        (None, (0, 0, 0, 0)),
        (40, (40, 40, 40, 40)),
        ((40,), (40, 40, 40, 40)),
        ((20, 40), (20, 40, 20, 40)),
        ((10, 20, 30, 40), (10, 20, 30, 40)),
    ],
)
def test_margin_shorthand(margin, expected):
    assert DocumentWriter(400, 600, margin=margin).margin == expected


def test_margin_tuple_with_three_values_raises_value_error():
    with pytest.raises(ValueError, match="1, 2 or 4 values"):
        DocumentWriter(400, 600, margin=(10, 20, 30))


def test_margin_of_wrong_type_raises_type_error():
    with pytest.raises(TypeError, match="int or a tuple"):
        DocumentWriter(400, 600, margin="40")


# ---------------------------------------------------------------------------
# write()
# ---------------------------------------------------------------------------


def test_write_advances_cursor_x(writer):
    initial_x = writer.cursor_x
    writer.write("Hello")
    assert writer.cursor_x > initial_x


def test_write_does_not_change_cursor_y_for_single_line(writer):
    initial_y = writer.cursor_y
    writer.write("Hello")
    assert writer.cursor_y == initial_y


def test_write_newline_advances_cursor_y(writer):
    initial_y = writer.cursor_y
    writer.write("Hello\nWorld")
    assert writer.cursor_y > initial_y


def test_write_newline_resets_cursor_x(writer):
    writer.write("Hello\nWorld")
    assert writer.cursor_x > writer.left_margin  # "World" leaves cursor after it


def test_write_min_width_respected(writer):
    initial_x = writer.cursor_x
    writer.write("Hi", min_width=200)
    assert writer.cursor_x >= initial_x + 200


def test_write_consecutive_on_same_line(writer):
    writer.write("Hello ")
    mid_x = writer.cursor_x
    writer.write("World")
    assert writer.cursor_x > mid_x


# ---------------------------------------------------------------------------
# write_line()
# ---------------------------------------------------------------------------


def test_write_line_advances_cursor_y(writer):
    initial_y = writer.cursor_y
    writer.write_line("Hello")
    assert writer.cursor_y > initial_y


def test_write_line_resets_cursor_x(writer):
    writer.write_line("Hello")
    assert writer.cursor_x == writer.left_margin


def test_write_line_multiple_newlines(writer):
    initial_y = writer.cursor_y
    writer.write_line("Line1\nLine2\nLine3")
    # Three rendered lines means cursor advanced by at least 2 line heights
    assert writer.cursor_y >= initial_y + writer._default_font_size * 2


def test_write_line_min_height_respected(writer):
    initial_y = writer.cursor_y
    writer.write_line("Hi", min_height=100)
    assert writer.cursor_y >= initial_y + 100


# ---------------------------------------------------------------------------
# align
# ---------------------------------------------------------------------------


def ink_bbox(writer):
    """Return the (left, top, right, bottom) box of non-white pixels on the
    current page."""
    return ImageOps.invert(writer.current_canvas.convert("L")).getbbox()


@pytest.fixture
def test_font(test_font_path):
    # In this font at size 20, "H" is 11 px and "i" 6 px wide, so "Hi" is 17 px.
    return {"font": str(test_font_path), "font_size": 20}


@pytest.mark.parametrize("method", ["write", "write_line"])
def test_align_center(writer, test_font, method):
    getattr(writer, method)("Hi", align="center", **test_font)
    left, _, right, _ = ink_bbox(writer)
    # The line runs from x=20 to x=380, so its center is x=200.
    assert abs((left + right) / 2 - 200) <= 2


@pytest.mark.parametrize("method", ["write", "write_line"])
def test_align_right(writer, test_font, method):
    getattr(writer, method)("Hi", align="right", **test_font)
    _, _, right, _ = ink_bbox(writer)
    assert 377 <= right <= 380


def test_write_align_right_moves_cursor_to_end_of_text(writer, test_font):
    writer.write("Hi", align="right", **test_font)
    assert writer.cursor_x == 380


def test_align_uses_space_after_text_already_on_the_line(writer, test_font):
    writer.write("Total:", **test_font)
    start_x = writer.cursor_x
    writer.write_line("Hi", align="center", **test_font)
    page = ImageOps.invert(writer.current_canvas.convert("L"))
    left, _, right, _ = page.crop((start_x, 0, 400, 600)).getbbox()
    # "Hi" is centered between the end of "Total:" and the right margin.
    assert abs((left + right) / 2 - (380 - start_x) / 2) <= 2


def test_align_center_when_first_word_moves_to_next_line(writer, test_font):
    writer.write("a" * 25, **test_font)  # 275 px, leaving 85 px on the line
    writer.write_line("aaaaaaaaaa", align="center", **test_font)  # 110 px
    assert writer.cursor_x == writer.left_margin


# ---------------------------------------------------------------------------
# image()
# ---------------------------------------------------------------------------


def test_image_line_break_true_advances_cursor_y(writer, sample_image):
    initial_y = writer.cursor_y
    writer.image(sample_image, line_break=True)
    assert writer.cursor_y > initial_y


def test_image_line_break_true_resets_cursor_x(writer, sample_image):
    writer.image(sample_image, line_break=True)
    assert writer.cursor_x == writer.left_margin


def test_image_line_break_false_advances_cursor_x(writer, sample_image):
    initial_x = writer.cursor_x
    writer.image(sample_image, line_break=False)
    assert writer.cursor_x > initial_x


def test_image_line_break_false_does_not_advance_cursor_y(writer, sample_image):
    initial_y = writer.cursor_y
    writer.image(sample_image, line_break=False)
    assert writer.cursor_y == initial_y


def test_image_resize_width_only(writer, sample_image, tmp_path):
    writer.image(sample_image, width=50, line_break=True)
    # No error; cursor moved down by (50 * original_h / original_w) + margins
    assert writer.cursor_y > writer.margin[0]


def test_image_resize_height_only(writer, sample_image):
    writer.image(sample_image, height=40, line_break=True)
    assert writer.cursor_y > writer.margin[0]


def test_image_resize_both(writer, sample_image):
    writer.image(sample_image, width=60, height=30, line_break=True)
    assert writer.cursor_y > writer.margin[0]


def test_image_nonexistent_file_does_not_raise(writer, tmp_path):
    missing = tmp_path / "missing.png"
    writer.image(missing)  # should log a warning and return


def test_image_aspect_ratio_height_only(tmp_path):
    """Resizing by height only must preserve aspect ratio (Bug #2 fix)."""
    img = Image.new("RGB", (200, 100), color="red")
    img_path = tmp_path / "wide.png"
    img.save(img_path)

    writer = DocumentWriter(width=600, height=800, margin=10)
    writer.image(img_path, height=50, line_break=True)
    # cursor_y advanced by height=50 (plus margins), not by 50*50=2500
    assert writer.cursor_y <= 800


# ---------------------------------------------------------------------------
# save()
# ---------------------------------------------------------------------------


def test_save_single_page(writer, tmp_path):
    writer.write_line("Hello")
    out = tmp_path / "output.png"
    writer.save(out)
    assert out.exists()
    # No suffixed variants for a single page
    assert not (tmp_path / "output_1.png").exists()


def test_save_multi_page(small_writer, tmp_path):
    for _ in range(20):
        small_writer.write_line("Fill the page with text")
    assert small_writer.page > 1, "Expected at least 2 pages"

    out = tmp_path / "output.png"
    small_writer.save(out)
    assert (tmp_path / "output_1.png").exists()
    assert (tmp_path / "output_2.png").exists()
    assert not out.exists()


# ---------------------------------------------------------------------------
# Multi-page behavior
# ---------------------------------------------------------------------------


def test_new_page_created_when_text_overflows(small_writer):
    initial_page = small_writer.page
    for _ in range(20):
        small_writer.write_line("Text")
    assert small_writer.page > initial_page


def test_cursor_resets_on_new_page(small_writer):
    for _ in range(20):
        small_writer.write_line("Text")
    assert small_writer.cursor_y <= small_writer.page_height - small_writer.margin[2]
    assert small_writer.cursor_x == small_writer.left_margin


def test_image_triggers_new_page_when_too_tall(tmp_path):
    """An image taller than the remaining space must push to the next page."""
    writer = DocumentWriter(width=300, height=150, margin=10)
    # Fill ~half the page first
    writer.write_line("First line")
    writer.write_line("Second line")
    page_before = writer.page

    # Image that won't fit in remaining space
    tall_img = Image.new("RGB", (50, 200), color="green")
    img_path = tmp_path / "tall.png"
    tall_img.save(img_path)

    writer.image(img_path, line_break=True)
    assert writer.page > page_before


def _transparent_rgba(path):
    Image.new("RGBA", (40, 40), (255, 0, 0, 0)).save(path)


def _transparent_palette(path):
    image = Image.new("P", (40, 40), 0)
    image.putpalette([255, 0, 0])
    image.save(path, transparency=0)


@pytest.mark.parametrize("make_image", [_transparent_rgba, _transparent_palette])
@pytest.mark.parametrize("size", [{}, {"width": 20}])
def test_image_keeps_transparency(tmp_path, make_image, size):
    image_path = tmp_path / "transparent.png"
    make_image(image_path)
    writer = DocumentWriter(width=100, height=100, margin=0)

    writer.image(image_path, **size)

    assert writer.current_canvas.getpixel((5, 5)) == (255, 255, 255)


def test_image_semi_transparent_pixels_are_blended(tmp_path):
    image_path = tmp_path / "semi.png"
    Image.new("RGBA", (40, 40), (0, 0, 0, 128)).save(image_path)
    writer = DocumentWriter(width=100, height=100, margin=0)

    writer.image(image_path)

    assert writer.current_canvas.getpixel((5, 5)) == (127, 127, 127)


@pytest.mark.parametrize("size", [{}, {"width": 50}, {"height": 40}])
def test_image_file_is_closed_after_paste(writer, tmp_path, size):
    """The image file must not stay open, so it can be deleted (even on Windows).

    Pillow keeps a multi-frame image such as an animated GIF open until the
    image is closed, so a GIF is used here.
    """
    image_path = tmp_path / "animated.gif"
    frames = [Image.new("RGB", (100, 80), color) for color in ("red", "blue")]
    frames[0].save(image_path, save_all=True, append_images=frames[1:])

    writer.image(image_path, **size)

    image_path.unlink()
    assert not image_path.exists()
