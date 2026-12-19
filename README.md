# pillow-document-writer

[![PyPI](https://img.shields.io/pypi/v/pillow-document-writer)](https://pypi.org/project/pillow-document-writer/)
[![Python](https://img.shields.io/pypi/pyversions/pillow-document-writer)](https://pypi.org/project/pillow-document-writer/)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](https://github.com/Changjun-Lim/pillow-document-writer/blob/main/LICENSE)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)

Python wrapper for Pillow (PIL) to create text-heavy images like a word processor. Write multi-line documents on an image canvas with automatic word-wrapping, page breaks, images and page numbers.

<p>
  <img src="https://raw.githubusercontent.com/Changjun-Lim/pillow-document-writer/main/.github/images/visual_article.png" alt="An article with a centered title, a photo and a wrapped paragraph" height="360">
  <img src="https://raw.githubusercontent.com/Changjun-Lim/pillow-document-writer/main/.github/images/tale_1.png" alt="Page 1 of a story, continued on page 2" height="360">
  <img src="https://raw.githubusercontent.com/Changjun-Lim/pillow-document-writer/main/.github/images/tale_2.png" alt="Page 2 of the story with a page number" height="360">
</p>

These images are made by the scripts in [`examples/`](https://github.com/Changjun-Lim/pillow-document-writer/tree/main/examples).

- Lightweight: depends only on Pillow and fontTools, and bundles no font files.
- Uses the fonts already installed on the operating system.

## Installation

```bash
pip install pillow-document-writer
```

Requires Python 3.10 or later.

## Quick start

```python
from pillow_document import DocumentWriter

writer = DocumentWriter(width=600, height=800, margin=40)

writer.write_line("The Fox and the Grapes", font_size=32, align="center")
writer.write_line("")
writer.write("A Fox one day spied a beautiful bunch of ripe grapes ...", font_size=18)

writer.set_page_number(format="- {page} -")
writer.save("output.png")
```

## Why not plain Pillow?

Pillow's `ImageDraw.text()` draws text where it is told to and nothing more. Given a paragraph, it draws one long line past the edge of the image:

| `ImageDraw.text()` | `DocumentWriter.write()` |
|---|---|
| <img src="https://raw.githubusercontent.com/Changjun-Lim/pillow-document-writer/main/.github/images/plain_pillow.png" alt="A paragraph drawn on one line that runs off the image" width="320"> | <img src="https://raw.githubusercontent.com/Changjun-Lim/pillow-document-writer/main/.github/images/document_writer.png" alt="The same paragraph wrapped inside the margins" width="320"> |

To lay out a document with Pillow alone, you handle the layout yourself:

| With plain Pillow | With pillow-document-writer |
|---|---|
| Wrap lines by pixel width (`textwrap` counts characters, not pixels) | Automatic, at word boundaries |
| Track the y position of every line and start a new image when a page is full | Automatic page breaks |
| Find the font file path, which differs per OS (`arial.ttf`, `Arial.ttf`, `/usr/share/fonts/...`) | `font="Arial"` |
| Measure text to center or right-align it | `align="center"` |
| Resize images while keeping the aspect ratio, and mask transparent pixels | `writer.image(path, width=400)` |
| Draw page numbers and save each page under its own name | `set_page_number()` and `save()` |

The Quick start example above written with Pillow alone looks like this. Even so, a word longer than a line still runs past the margin, and the code works only where `arial.ttf` can be found:

```python
from PIL import Image, ImageDraw, ImageFont

story = "A Fox one day spied a beautiful bunch of ripe grapes ..."
WIDTH, HEIGHT, MARGIN = 600, 800, 40
title_font = ImageFont.truetype("arial.ttf", 32)  # the file name differs per OS
body_font = ImageFont.truetype("arial.ttf", 18)


def wrap(text, font, max_width):
    lines = []
    for paragraph in text.split("\n"):
        line = ""
        for word in paragraph.split(" "):
            candidate = f"{line} {word}" if line else word
            if font.getlength(candidate) <= max_width:
                line = candidate
            else:
                lines.append(line)
                line = word  # a word wider than the line still overflows
        lines.append(line)
    return lines


pages = [Image.new("RGB", (WIDTH, HEIGHT), "white")]
draw = ImageDraw.Draw(pages[-1])
y = MARGIN

title = "The Fox and the Grapes"
x = (WIDTH - draw.textlength(title, font=title_font)) // 2
draw.text((x, y), title, "black", title_font)
y += int(32 * 1.2) + int(12 * 1.2)  # the title and an empty line

for line in wrap(story, body_font, WIDTH - 2 * MARGIN):
    if y + int(18 * 1.2) > HEIGHT - MARGIN:
        pages.append(Image.new("RGB", (WIDTH, HEIGHT), "white"))
        draw = ImageDraw.Draw(pages[-1])
        y = MARGIN
    draw.text((MARGIN, y), line, "black", body_font)
    y += int(18 * 1.2)

for number, page in enumerate(pages, start=1):
    draw = ImageDraw.Draw(page)
    label = f"- {number} -"
    x = (WIDTH - draw.textlength(label, font=body_font)) // 2
    draw.text((x, HEIGHT - MARGIN), label, "black", body_font)
    page.save(f"output_{number}.png")
```

## Usage

### Page

```python
DocumentWriter(
    width=600,               # page size in pixels
    height=800,
    margin=40,               # see "Margins" below
    background_color="white",
    auto_page_break=True,    # start a new page when content overflows
    line_spacing=1.2,        # line height = font size × line_spacing
)
```

Margins accept the same shorthand as CSS:

| Value | Meaning |
|---|---|
| `40` or `(40,)` | 40 on every side |
| `(20, 40)` | 20 top and bottom, 40 left and right |
| `(10, 20, 30, 40)` | top, right, bottom, left |

### Text

| Method | Behavior |
|---|---|
| `write(text, ...)` | Writes text at the cursor and keeps the cursor on the same line, so the next `write()` continues it. |
| `write_line(text, ...)` | Writes text and moves the cursor to the start of the next line. |

Both methods wrap long text at word boundaries (words longer than a line are split by character), handle `\n`, and accept these options:

| Option | Default | Description |
|---|---|---|
| `font` | default font | Font name or font file path (see [Fonts](#fonts)) |
| `font_size` | `12` | Font size in pixels |
| `color` | `"black"` | Any color Pillow accepts, e.g. `"#445c5b"` |
| `align` | `"left"` | `"left"`, `"center"` or `"right"`. Text that continues a line is aligned in the space after the text already on it. |
| `line_spacing` | page setting | Line spacing for this call |
| `min_width` | `0` | (`write` only) Minimum horizontal space the text takes |
| `min_height` | `0` | (`write_line` only) Minimum vertical space the text takes |

### Images and shapes

```python
writer.image("photo.jpg", width=400, margin=20)  # keeps the aspect ratio if only one side is given
writer.rectangle(200, 2)                          # a horizontal rule
writer.new_page()                                 # force a page break
```

### Page numbers and saving

```python
writer.set_page_number(position="bottom-center", format="{page}")
writer.save("output.png")
```

- `position` combines `top`/`bottom` with `left`/`center`/`right`, e.g. `"top-right"`.
- A single page is saved as `output.png`. Several pages are saved as `output_1.png`, `output_2.png`, ...

## Fonts

### Default font

No font is bundled. The default font is the first one found among fonts that ship with the operating system:

| OS | Default font candidates |
|---|---|
| macOS | Helvetica → Arial → Geneva |
| Windows | Arial → Segoe UI → Calibri |
| Linux | DejaVu Sans → Liberation Sans → Noto Sans → FreeSans |

If none of them is installed (for example in a minimal Docker image), a warning is logged and Pillow's built-in font is used instead.

### Choosing a font

```python
writer.write("Hello", font="Times New Roman")        # font name
writer.write("Hello", font="arial")                  # file name without extension
writer.write("Hello", font="fonts/Roboto-Regular.ttf")  # font file path
writer.set_default_font("Georgia")                      # default for later calls
```

- Font names and file names are matched case-insensitively against the installed fonts.
- Once a font file has been used by its path, it can also be used by its font name, the name stored in the file (not its file name):

  ```python
  writer.write("Hello", font="fonts/Roboto-Regular.ttf")
  writer.write("Hello", font="Roboto")  # the font name of that file
  ```

  Such a font file takes precedence over an installed font of the same font name. The default font is not affected.
- Supported formats are `.ttf`, `.otf` and `.ttc`. For a `.ttc` file, which holds several styles, the regular style is used. A specific style can be chosen by its full name, e.g. `"Arial Bold"`.
- If a font cannot be found, a warning is logged and the default font is used.
- Characters the chosen font has no glyph for are logged as warnings. The default fonts cover Latin text, so for other scripts such as Chinese, Japanese, Korean, Arabic or Devanagari, choose a font that covers them, e.g. one from the [Noto](https://fonts.google.com/noto) family.

Installed fonts are looked up by file name first. Looking up by font name opens every installed font file, so the first such lookup in a process can take a few seconds. The result is cached for the rest of the process.

### Reproducible output

The output depends on the font file and the Pillow installation. Because the default font differs between operating systems, the same code can produce different images on different machines. To get the same output everywhere, pass the path of a font file you ship with your project:

```python
writer.set_default_font("fonts/Roboto-Regular.ttf")
```

## Examples

```bash
uv run python examples/tale.py
uv run python examples/visual_article.py
```

The images are saved to `output/` in the project root, which git ignores.

## Development

### With uv (recommended)

Requires [uv](https://docs.astral.sh/uv/).

```bash
uv sync               # create .venv and install the package with the dev group
uv run pytest         # run tests
uv run ruff check .   # lint
uv run ruff format .  # format
uv build              # build wheel and sdist into dist/
```

### With pip

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
python -m pip install --upgrade pip
pip install -e . --group dev       # editable install with the dev group (pip 25.1+)
pytest
```

The dev dependencies are declared in `[dependency-groups]` of `pyproject.toml`, which `pip install --group` supports from pip 25.1. With an older pip, install them directly instead: `pip install -e . pytest ruff`.

Tests that measure text use a small font generated by `tests/conftest.py` with fontTools, so their results are the same on every OS. No font file is stored in the repository.

## Author

Changjun Lim ([@Changjun-Lim](https://github.com/Changjun-Lim))

## License

[MIT](https://github.com/Changjun-Lim/pillow-document-writer/blob/main/LICENSE)
