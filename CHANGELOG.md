# Changelog

## 0.1.1

### Fixed

- `write()` ignored `align="center"` and `align="right"`.
- Centered or right-aligned text that continued a line was drawn over the text already on it. It is now aligned in the space after that text.
- `write_line()` with `align="center"` or `align="right"` raised `ValueError` when its first word did not fit in the rest of the current line.
- Wrapped lines could run past the right margin by up to the width of one space.

### Documentation

- README shows example images and compares the library with plain Pillow.
- README font examples no longer assume Korean text.

## 0.1.0

- First release.
