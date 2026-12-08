"""Repairs of the page layout in pymupdf4llm's text.

Running heads, footers and page numbers sit in the outermost line at the top or
the bottom of a page. ``page_furniture`` finds them from the PDF's geometry and
``strip_furniture`` removes them from a page's Markdown. ``join_split_paragraphs``
then joins the paragraphs pymupdf4llm ends in the middle of a sentence, across
the figures and the page breaks that interrupt it.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from ..ast import Document, Image, LineBreak, Node, Paragraph, Text, walk
from ..renderers._common import plain_text
from ._pdf_geometry import PdfPage, PdfText, alnum, read_pdf_text
from ._pdf_text import WordBreaks

# The share of the page height, at the top and at the bottom, where furniture sits
# (a Springer LNCS head on A4 paper stands at 11%).
_BAND = 0.15
# How close two lines must be, as a share of the page height, to stand at the same place.
_SAME_PLACE = 0.01
# A page's furniture is looked for in this many non-blank lines at each end of its Markdown.
_END_LINES = 3
_PAGE_NUMBER = re.compile(r'\d{1,4}')


@dataclass(frozen=True)
class _EdgeLine:
    """A line of the outermost row at the top or bottom of a page."""
    page: int
    text: str
    top: float  # as a share of the page height
    size: float


def page_furniture(pdf: str | PdfText) -> dict[int, list[str]]:
    """The furniture texts of each page (by 1-based page number) of a PDF, given by path or as read.

    A line of a page's outermost row, at the top or the bottom within ``_BAND``,
    is furniture when its text, digits aside, stands at an edge of another page
    too; when it is the page number (the page's own, or numbering that keeps
    one offset on two pages); or when it stands at the same place and in the
    same font size as a line that is furniture by those rules (a running head
    that alternates between even and odd pages, the name next to a page number).
    """
    if isinstance(pdf, str):
        pdf = read_pdf_text(pdf)
    lines = [line for page in pdf.pages for line in _edge_lines(page)]

    pages_by_text: dict[str, set[int]] = {}
    for line in lines:
        pages_by_text.setdefault(_shape(line.text), set()).add(line.page)
    offsets: dict[int, set[int]] = {}
    for line in lines:
        if _PAGE_NUMBER.fullmatch(line.text):
            offsets.setdefault(int(line.text) - line.page, set()).add(line.page)

    def numbered(line: _EdgeLine) -> bool:
        if not _PAGE_NUMBER.fullmatch(line.text):
            return False
        offset = int(line.text) - line.page
        return offset == 0 or len(offsets[offset]) > 1

    known = [line for line in lines if len(pages_by_text[_shape(line.text)]) > 1 or numbered(line)]
    furniture: dict[int, list[str]] = {}
    for line in lines:
        if line in known or any(abs(line.top - k.top) <= _SAME_PLACE and line.size == k.size for k in known):
            furniture.setdefault(line.page, []).append(line.text)
    return furniture


def strip_furniture(page_text: str, furniture: list[str]) -> str:
    """A page's Markdown without the lines, near its ends, made only of furniture texts.

    A line goes only when every letter and digit in it belongs to one of
    ``furniture`` (each used once), so a line with any other text stays; table
    rows and images are never touched.
    """
    if not furniture:
        return page_text
    keys = sorted((alnum(text) for text in furniture), key=len, reverse=True)
    lines = page_text.split('\n')
    filled = [i for i, line in enumerate(lines) if line.strip()]
    ends = set(filled[:_END_LINES] + filled[-_END_LINES:])
    return '\n'.join(line for i, line in enumerate(lines) if i not in ends or not _is_furniture(line, keys))


def _edge_lines(page: PdfPage) -> list[_EdgeLine]:
    """The lines of the page's outermost row at the top and at the bottom, when they lie within ``_BAND``."""
    if not page.height:
        return []
    found = [_EdgeLine(page.number, line.text, line.bbox[1] / page.height,
                       max(round(span.size * 2) / 2 for span in line.spans))
             for line in page.lines]
    if not found:
        return []
    first = min(line.top for line in found)
    last = max(line.top for line in found)
    return [line for line in found
            if (line.top <= _BAND and line.top - first <= _SAME_PLACE)
            or (line.top >= 1 - _BAND and last - line.top <= _SAME_PLACE)]


def _shape(text: str) -> str:
    """The text with every run of digits alike, so that ``Page 2`` and ``Page 3`` match."""
    return re.sub(r'\d+', '#', text)


def _is_furniture(line: str, keys: list[str]) -> bool:
    if line.lstrip().startswith(('|', '![')):
        return False
    rest = alnum(line)
    if not rest:
        return False
    for key in keys:
        rest = rest.replace(key, '', 1)
    return not rest


# What ends a sentence or a clause, before any closing quotes or brackets.
_SENTENCE_END = re.compile(r'[.!?:;]["\'”’»)\]]*$')
# A citation mark opening a paragraph: "[3], [4]. Consequently".
_CITATION_START = re.compile(r'\[\d')
# A figure or table caption left as text (with no image to give it to).
_CAPTION_START = re.compile(r'(?:\*\*|__)?(?:Fig\.|Figure|FIG\.|FIGURE|Table|TABLE)\s*\d+\s*[.:]')
# The word a paragraph ends with (a hyphen left after it), and the one the next starts with.
_LAST_WORD = re.compile(r'([^\W\d_]+)-?\s*$')
_FIRST_WORD = re.compile(r'\s*([^\W\d_]+)')


def join_split_paragraphs(doc: Document, breaks: WordBreaks | None = None) -> None:
    """Join the top-level paragraphs that pymupdf4llm ends in the middle of a sentence, in place.

    A paragraph whose text ends without punctuation goes on in the next one
    when that starts in lowercase, with a citation mark (``[3]``) or with
    ``,;)``; one that ends with a comma goes on in the next whatever it starts
    with. Figures (paragraphs of images) and captions left as text in between
    are skipped and follow the joined paragraph: a page break or a figure can
    fall in the middle of a sentence. A paragraph of bold text only (a title)
    or with an image is never joined. A word that ``breaks`` knows to be broken
    with a hyphen at the end of a block is joined again, without a space.
    """
    out: list[Node] = []
    for block in doc.children:
        target = _open_paragraph(out)
        if isinstance(block, Paragraph) and target is not None and _continues(target, block):
            _join(target, block, breaks)
            continue
        out.append(block)
    doc.children[:] = out


def _open_paragraph(blocks: list[Node]) -> Paragraph | None:
    """The last of ``blocks`` that is not a figure or a caption, when it is a paragraph."""
    i = len(blocks) - 1
    while i >= 0 and _floats(blocks[i]):
        i -= 1
    return blocks[i] if i >= 0 and isinstance(blocks[i], Paragraph) else None


def _floats(block: Node) -> bool:
    """A paragraph that a page layout places apart from the text: images only, or a figure or table caption."""
    if not isinstance(block, Paragraph) or not block.children:
        return False
    if any(isinstance(node, Image) for node in block.children):
        return all(isinstance(node, (Image, LineBreak)) or (isinstance(node, Text) and not node.content.strip())
                   for node in block.children)
    return bool(_CAPTION_START.match(plain_text(block.children).lstrip()))


def _join(first: Paragraph, second: Paragraph, breaks: WordBreaks | None) -> None:
    """Append ``second`` to ``first``, with a space, or none within a word broken at a block's end."""
    last, start = first.children[-1], second.children[0]
    end_word = _LAST_WORD.search(plain_text(first.children))
    start_word = _FIRST_WORD.match(plain_text(second.children))
    glue = (breaks.glue(end_word.group(1), start_word.group(1))
            if breaks and end_word and start_word and isinstance(last, Text) and isinstance(start, Text) else None)
    if glue is None:
        if not _edge_space(last, start):
            first.children.append(Text(content=" "))
    else:
        last.content = last.content.rstrip().removesuffix('-')
        start.content = start.content.lstrip()
        if glue:
            first.children.append(Text(content=glue))
    first.children.extend(second.children)


def _continues(first: Paragraph, second: Paragraph) -> bool:
    """Whether ``second`` goes on with the sentence ``first`` leaves open."""
    if (not first.children or not second.children or _apart(first) or _apart(second)
            or _floats(second)):
        return False
    end, start = plain_text(first.children).rstrip(), plain_text(second.children).lstrip()
    if not end or not start or _SENTENCE_END.search(end):
        return False
    return end.endswith(',') or start[0].islower() or start[0] in ',;)' or bool(_CITATION_START.match(start))


def _apart(paragraph: Paragraph) -> bool:
    """A paragraph that stands on its own: bold text only (a title) or one with an image."""
    if any(isinstance(node, Image) for node in walk(paragraph)):
        return True
    if not all(isinstance(node, Text) for node in paragraph.children):
        return False
    texts = [node for node in paragraph.children if node.content.strip()]
    return bool(texts) and all(node.bold for node in texts)


def _edge_space(last: Node, first: Node) -> bool:
    """Whether a space already separates the two paragraphs' texts."""
    return ((isinstance(last, Text) and last.content[-1:].isspace())
            or (isinstance(first, Text) and first.content[:1].isspace()))
