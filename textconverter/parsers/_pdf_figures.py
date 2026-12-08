"""Figure captions of a PDF page, given to their images in pymupdf4llm's Markdown.

pymupdf4llm writes a page's images where its layout pass meets them, often at
the end of the page, and a caption as a paragraph of its own. ``place_figures``
finds each image's caption from the geometry (the ``Fig. N`` block right under
it, or right above it when there is none under it), moves the image lines
just before the caption, one paragraph each, and writes the caption as
``Figure: ...``, which ``markdown_parser.attach_captions`` gives to the last
of them. Sub-captions between the images and the caption (``(a) ...``) are
added to the caption.

pymupdf4llm names an image ``<file>-<page>-<i>.png`` after its place in a list
of the page's pictures and vector drawings sorted by their bottom edge. Only
the pictures' boxes are known here, so a page is changed only when its image
lines are exactly those pictures, each file of the size its box gives.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass

from ._pdf_geometry import Box, PdfLine, PdfPage, alnum
from ._pdf_text import compose_accents

# The resolution pymupdf4llm renders a page's pictures at (its ``dpi`` default).
_IMAGE_DPI = 150
# How far, in pixels, a written image may differ from its box at that resolution.
_PIXEL_SLACK = 3
# How far, in points, boxes may overlap and still stand one above the other.
_SLACK = 2.0
_CAPTION = re.compile(r'(?:Fig\.|Figure|FIG\.|FIGURE)\s*(\d+)\s*[.:]')
_MARKDOWN_CAPTION = re.compile(r'\s*(?:\*\*|__)?\s*(?:Fig\.|Figure|FIG\.|FIGURE)\s*(\d+)\s*[.:]?\s*(?:\*\*|__)?\s*')
_SUBCAPTION = re.compile(r'\([a-z]\)\s')
_IMAGE_BLOCK = re.compile(r'!\[[^\]\n]*\]\(([^)\s]+)\)')
_IMAGE_NUMBER = re.compile(r'-\d+-(\d+)\.\w+$')
_SEPARATOR = re.compile(r'(\n[ \t]*\n\s*)')


@dataclass
class _Block:
    """A text block of the page: its lines and the box around them."""
    lines: list[PdfLine]

    @property
    def text(self) -> str:
        return ' '.join(line.text for line in self.lines)

    @property
    def top(self) -> float:
        return min(line.bbox[1] for line in self.lines)

    @property
    def bottom(self) -> float:
        return max(line.bbox[3] for line in self.lines)


def place_figures(text: str, page: PdfPage, pictures: list[Box], accents: frozenset[str]) -> str:
    """The page's Markdown with each captioned image before its caption, the caption as ``Figure: ...``.

    Args:
        text: The page's Markdown, its image lines as pymupdf4llm wrote them.
        page: The page's text and geometry.
        pictures: The boxes of the page's pictures (pymupdf4llm's ``chunk['images']``).
        accents: The accent pairs to compose in the PDF's text, as in the Markdown.
    """
    parts = _SEPARATOR.split(text)
    images = _image_blocks(parts, pictures)
    if not images:
        return text
    blocks = _blocks(page)
    figures: dict[int, list[int]] = {}
    subcaptions: dict[int, list[_Block]] = {}
    for number, (_, box) in sorted(images.items()):
        found = _caption(box, blocks)
        if found is not None:
            caption, between = found
            figures.setdefault(id(caption), []).append(number)
            known = subcaptions.setdefault(id(caption), [])
            known.extend(block for block in between if block not in known)
    captions = {id(block): block for block in blocks}
    for key, numbers in figures.items():
        _move(parts, captions[key], [images[n][0] for n in numbers], subcaptions[key], accents)
    return ''.join(parts)


def _image_blocks(parts: list[str], pictures: list[Box]) -> dict[int, tuple[int, Box]]:
    """Each image's number: its block's index in ``parts`` and its box; empty when they cannot be told apart."""
    found: dict[int, int] = {}
    for i in range(0, len(parts), 2):
        match = _IMAGE_BLOCK.fullmatch(parts[i].strip())
        number = _IMAGE_NUMBER.search(match.group(1)) if match else None
        if match and not number:
            return {}
        if number:
            found[int(number.group(1))] = i
    boxes = sorted(pictures, key=lambda box: (box[3], box[0]))
    if sorted(found) != list(range(len(boxes))):
        return {}
    for number, i in found.items():
        if not _written_from(_IMAGE_BLOCK.fullmatch(parts[i].strip()).group(1), boxes[number]):
            return {}
    return {number: (i, boxes[number]) for number, i in found.items()}


def _written_from(path: str, box: Box) -> bool:
    """Whether the image file has the size pymupdf4llm renders ``box`` at."""
    from PIL import Image as PILImage

    if not os.path.isfile(path):
        return False
    try:
        with PILImage.open(path) as image:
            width, height = image.size
    except OSError:
        return False
    scale = _IMAGE_DPI / 72
    return (abs(width - (box[2] - box[0]) * scale) <= _PIXEL_SLACK
            and abs(height - (box[3] - box[1]) * scale) <= _PIXEL_SLACK)


def _blocks(page: PdfPage) -> list[_Block]:
    blocks: list[_Block] = []
    for line in page.lines:
        if blocks and blocks[-1].lines[-1].block == line.block:
            blocks[-1].lines.append(line)
        else:
            blocks.append(_Block([line]))
    return blocks


def _caption(box: Box, blocks: list[_Block]) -> tuple[_Block, list[_Block]] | None:
    """The caption block of the image at ``box`` and the sub-caption blocks between them, or None.

    The caption is the nearest ``Fig. N`` block under the image with nothing
    but sub-captions in between, else the nearest one above it with nothing in
    between.
    """
    beside = [block for block in blocks if any(_overlaps(line.bbox, box) for line in block.lines)]
    captions = [block for block in beside if _CAPTION.match(block.text)]
    below = sorted((block for block in captions if block.top >= box[3] - _SLACK), key=lambda block: block.top)
    if below:
        caption = below[0]
        between = [block for block in beside if block is not caption
                   and block.top >= box[3] - _SLACK and block.bottom <= caption.top + _SLACK]
        if all(_SUBCAPTION.match(block.text) for block in between):
            return caption, between
    above = sorted((block for block in captions if block.bottom <= box[1] + _SLACK), key=lambda block: -block.bottom)
    if above:
        caption = above[0]
        if not [block for block in beside if block is not caption
                and block.top >= caption.bottom - _SLACK and block.bottom <= box[1] + _SLACK]:
            return caption, []
    return None


def _overlaps(line: Box, box: Box) -> bool:
    """Whether the two boxes share some horizontal extent."""
    return min(line[2], box[2]) > max(line[0], box[0])


def _move(parts: list[str], caption: _Block, images: list[int], subcaptions: list[_Block],
          accents: frozenset[str]) -> None:
    """Rewrite ``parts`` in place: the images before the caption, the sub-captions in it."""
    number = _CAPTION.match(caption.text).group(1)
    found = [i for i in range(0, len(parts), 2)
             if (match := _MARKDOWN_CAPTION.match(parts[i])) and match.group(1) == number]
    if len(found) != 1:
        return
    target = found[0]
    keys = sorted((alnum(compose_accents(block.text, accents)) for block in subcaptions), key=len, reverse=True)
    extra = []
    for i in range(0, len(parts), 2):
        if i != target and keys and _SUBCAPTION.match(parts[i].strip()) and _made_of(alnum(parts[i]), keys):
            extra.append(' '.join(parts[i].split()))
            parts[i] = ''
    lines = [parts[i].strip() for i in images]
    for i in images:
        parts[i] = ''
    body = parts[target]
    rest = body[_MARKDOWN_CAPTION.match(body).end():].strip()
    caption_text = ' '.join([rest] + extra)
    parts[target] = '\n\n'.join(lines) + '\n\nFigure: ' + caption_text + ('\n' if body.endswith('\n') else '')


def _made_of(text: str, keys: list[str]) -> bool:
    """Whether ``text`` is made only of the texts in ``keys``, each used once."""
    for key in keys:
        text = text.replace(key, '', 1)
    return not text
