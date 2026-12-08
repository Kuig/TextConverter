"""The text of a PDF with its geometry, read once for the repairs of pymupdf4llm's Markdown.

``read_pdf_text`` gives every line with its box, its block and its spans (font,
size, flags), and the spacing accents the PDF draws over a letter (LaTeX writes
``\\'a`` as an acute accent placed over an ``a``, and the text layer keeps two
characters, ``´a``).
"""
from __future__ import annotations

from dataclasses import dataclass

# Spacing accents and the combining mark each stands for.
COMBINING = {
    '´': '́', '`': '̀', '¨': '̈', 'ˆ': '̂', '˜': '̃',
    'ˇ': '̌', '˘': '̆', '˙': '̇', '˚': '̊', '¯': '̄',
    '˝': '̋', '¸': '̧', '˛': '̨',
}
# How far, in points, an accent's centre may stand outside its letter's box.
_ACCENT_SLACK = 0.5

Box = tuple[float, float, float, float]


@dataclass(frozen=True)
class PdfSpan:
    """A run of text in one font, as the PDF draws it; bit 0 of ``flags`` marks a superscript."""
    text: str
    font: str
    size: float
    flags: int
    bbox: Box


@dataclass(frozen=True)
class PdfLine:
    """A line of text, spaces collapsed, with the number of its block on the page."""
    text: str
    bbox: Box
    block: int
    spans: tuple[PdfSpan, ...]


@dataclass(frozen=True)
class PdfPage:
    """A page's lines in the PDF's order; ``number`` counts from 1."""
    number: int
    width: float
    height: float
    lines: tuple[PdfLine, ...]


@dataclass(frozen=True)
class PdfText:
    """A PDF's pages and the accent pairs (``´a``, in text order) it draws as one letter."""
    pages: tuple[PdfPage, ...]
    stacked_accents: frozenset[str]

    def page(self, number: int) -> PdfPage | None:
        """The page numbered ``number`` (from 1), or None."""
        return self.pages[number - 1] if 0 < number <= len(self.pages) else None


def read_pdf_text(pdf_path: str) -> PdfText:
    """Read every text line of the PDF at ``pdf_path``, with its geometry."""
    import pymupdf

    pages: list[PdfPage] = []
    accents: set[str] = set()
    with pymupdf.open(pdf_path) as pdf:
        for page in pdf:
            lines: list[PdfLine] = []
            for number, block in enumerate(page.get_text('rawdict')['blocks']):
                for line in block.get('lines', []):
                    spans = tuple(PdfSpan(''.join(c['c'] for c in span['chars']), span['font'], span['size'],
                                          span['flags'], tuple(span['bbox'])) for span in line['spans'])
                    text = ' '.join(''.join(span.text for span in spans).split())
                    if text:
                        lines.append(PdfLine(text, tuple(line['bbox']), number, spans))
                    accents.update(_stacked_accents([c for span in line['spans'] for c in span['chars']]))
            pages.append(PdfPage(page.number + 1, page.rect.width, page.rect.height, tuple(lines)))
    return PdfText(tuple(pages), frozenset(accents))


def alnum(text: str) -> str:
    """The letters and digits of a text, lowercased: what is left of it once Markdown and spacing differ."""
    return ''.join(ch for ch in text if ch.isalnum()).lower()


def _stacked_accents(chars: list[dict]) -> set[str]:
    """The accent pairs of a line whose accent stands over (or under) the letter next to it."""
    found = set()
    for i, char in enumerate(chars):
        if char['c'] not in COMBINING:
            continue
        centre = (char['bbox'][0] + char['bbox'][2]) / 2
        for j in (i - 1, i + 1):
            if 0 <= j < len(chars) and chars[j]['c'].isalpha():
                x0, x2 = chars[j]['bbox'][0], chars[j]['bbox'][2]
                if x0 - _ACCENT_SLACK <= centre <= x2 + _ACCENT_SLACK:
                    found.add(char['c'] + chars[j]['c'] if j > i else chars[j]['c'] + char['c'])
    return found
