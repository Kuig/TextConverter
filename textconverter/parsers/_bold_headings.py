"""Section titles set as bold body text, read back as headings.

PDF text extraction recognizes headings by font size only, so a title in the
body size and bold comes out as a bold paragraph. ``promote_bold_headings``
turns such paragraphs into ``Heading`` nodes when the document has no heading
structure of its own. ``header_levels`` widens the font-size rule itself to
sizes set only in bold fonts, which pymupdf4llm leaves out.
"""
from __future__ import annotations
import re
from collections import Counter
from ..ast import Document, Heading, ListBlock, Node, Paragraph, Text
from ..renderers._common import plain_text
from ._pdf_geometry import PdfSpan, PdfText

_MAX_CHARS = 100
_MAX_WORDS = 15
# What an unnumbered title needs after it to count: running text, not a short row.
_MIN_PROSE_CHARS = 60
_MAX_LEVEL = 6

_ARABIC = re.compile(r'(\d{1,2}(?:\.\d{1,2}){0,3})\.?\s+(?=[^\W\d_])')
_ROMAN = re.compile(r'[IVX]+\.\s+(?=[^\W\d_])')
# A bold font by its name, for the fonts whose flags do not say it (Type 1 fonts:
# Computer Modern's CMBX, CMB, CMBSY).
_BOLD_FONT = re.compile(r'bold|black|heavy|demi|^(?:[A-Z]{6}\+)?CMB(?:X|SY|\d)', re.IGNORECASE)
_BOLD_FLAG = 16


def header_levels(identified, pdf: PdfText):
    """The ``hdr_info`` for pymupdf4llm: its own header levels, plus the sizes only bold fonts use.

    pymupdf4llm's ``IdentifyHeaders`` (``identified``) reads a size as a
    heading only above 12pt, and a font as bold only from its flags, so the
    12pt bold section titles of a LaTeX paper with a 10pt body come out as
    body text. A size above the body text's whose characters are all bold is
    a heading here too, and the levels follow the sizes, largest first. With no
    such size, ``identified`` is returned as it is.
    """
    chars: Counter[int] = Counter()
    bold: Counter[int] = Counter()
    for page in pdf.pages:
        for line in page.lines:
            for span in line.spans:
                count = len(span.text.strip())
                chars[round(span.size)] += count
                if _is_bold(span):
                    bold[round(span.size)] += count
    if not chars:
        return identified
    body = max(chars, key=lambda size: (chars[size], size))
    extra = {size for size, count in chars.items()
             if size > body and size not in identified.header_id and count and bold[size] == count}
    if not extra:
        return identified
    return _Headers(sorted(set(identified.header_id) | extra, reverse=True)[:_MAX_LEVEL])


class _Headers:
    """Header levels by rounded font size, as pymupdf4llm's ``get_header_id`` gives them."""

    def __init__(self, sizes: list[int]):
        self.header_id = {size: '#' * level + ' ' for level, size in enumerate(sizes, 1)}

    def get_header_id(self, span: dict, page=None) -> str:
        """The Markdown heading prefix of a text span ("" for body text)."""
        return self.header_id.get(round(span['size']), '')


def _is_bold(span: PdfSpan) -> bool:
    return bool(span.flags & _BOLD_FLAG) or bool(_BOLD_FONT.search(span.font))


def promote_bold_headings(doc: Document) -> None:
    """Turn the top-level paragraphs that are bold section titles into headings, in place.

    It runs only when the document has no heading, or one heading before every
    candidate (a title): with more, the document already has its structure. A
    candidate is a short one-line paragraph of bold text only. One that opens
    with a section number (``3.1. Data``, ``2 Methods``, ``IV. Results``) takes
    its level from the number's depth; an unnumbered one must be followed by
    running text, which keeps a bold table header row out, and, unless it is in
    capitals, must not end like a sentence. Levels start at 1, or one below the
    title. The number stays in the heading's text and the bold is removed.
    """
    blocks = doc.children
    candidates = [i for i, block in enumerate(blocks) if _title_text(block) is not None]
    if not candidates:
        return
    headings = [i for i, block in enumerate(blocks) if isinstance(block, Heading)]
    if len(headings) > 1 or (headings and headings[0] > candidates[0]):
        return
    base = blocks[headings[0]].level + 1 if headings else 1
    for i in candidates:
        following = blocks[i + 1] if i + 1 < len(blocks) else None
        depth = _depth(_title_text(blocks[i]), following)
        if depth is not None:
            blocks[i] = _heading(blocks[i], min(base + depth - 1, _MAX_LEVEL))


def _title_text(block: Node) -> str | None:
    """The text of a paragraph that could be a title: short, one line, bold text only."""
    if not isinstance(block, Paragraph) or not block.children:
        return None
    if not all(isinstance(node, Text) and (node.bold or not node.content.strip())
               for node in block.children):
        return None
    text = plain_text(block.children).strip()
    if ('\n' in text or len(text) > _MAX_CHARS or len(text.split()) > _MAX_WORDS
            or not any(c.isalpha() for c in text) or text.endswith((':', ',', ';'))):
        return None
    return text


def _depth(text: str, following: Node | None) -> int | None:
    """The title's depth (1 for a section, 2 for a subsection, ...), or None when it is not one."""
    number = _ARABIC.match(text)
    if number:
        return number.group(1).count('.') + 1
    if _ROMAN.match(text):
        return 1
    if not _is_prose(following):
        return None
    capitals = not any(c.islower() for c in text)
    if not capitals and text.endswith(('.', '!', '?')):
        return None
    return 1


def _is_prose(block: Node | None) -> bool:
    """Whether ``block`` is running text: a list, or a paragraph that is neither short nor a title."""
    if isinstance(block, ListBlock):
        return True
    return (isinstance(block, Paragraph) and _title_text(block) is None
            and len(plain_text(block.children).strip()) >= _MIN_PROSE_CHARS)


def _heading(paragraph: Paragraph, level: int) -> Heading:
    """The paragraph as a heading of ``level``, without bold and without blank text at its ends."""
    children = list(paragraph.children)
    while children and not children[0].content.strip():
        children.pop(0)
    while children and not children[-1].content.strip():
        children.pop()
    for node in children:
        node.bold = False
    return Heading(level=level, children=children)
