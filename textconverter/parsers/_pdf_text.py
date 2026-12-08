"""Repairs of the text in pymupdf4llm's Markdown, decided from the PDF's own text and geometry.

Each works on a page's Markdown before it is parsed, and changes only what the
PDF shows to be wrong: ``compose_accents`` joins the accents the PDF draws over
a letter, ``restore_hyphens`` puts back the hyphen of a compound word broken at
a line end, which pymupdf4llm removes as if the word had been hyphenated there,
``keep_centered_lines`` keeps the lines of a centered block such as an author
list, and ``mark_superscripts`` writes pymupdf4llm's ``[1]`` superscripts as
``<sup>1</sup>``.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from ._pdf_geometry import COMBINING, PdfPage, PdfText, alnum

_WORD = re.compile(r'[^\W\d_]+')
_LINE_END_HYPHEN = re.compile(r'([^\W\d_]+)-$')
# A word broken at a line end, with the hyphen and the line break.
_BROKEN_WORD = re.compile(r'\S*-\n\S*')
# The shortest part of a compound word that is read as a word of its own.
_MIN_PART = 3
# How far a centered line's middle may stand from the text's axis, as a share of the page width.
_CENTERED = 0.02
# A line shorter than this share of the text width is clearly not a full line.
_SHORT = 0.9
# Markdown lines that are not lines of running text.
_NOT_PROSE = ('#', '|', '!', '>', '```', '- ', '* ')
_SUPERSCRIPT = 1
# How many letters and digits before a superscript tell where it stands, and the fewest that do.
_CONTEXT = 8
_MIN_CONTEXT = 2
# pymupdf4llm's superscript: a short text in brackets, maybe in emphasis, not a link.
_BRACKETED = re.compile(r'([ \t]*)([*_~]*)\[([^\[\]\n]{1,10})\](?!\()')


def compose_accents(text: str, pairs: frozenset[str]) -> str:
    """The text with each accent pair the PDF draws as one letter (``´a``) made that letter (``á``)."""
    for pair in sorted(pairs):
        accent, letter = (pair[0], pair[1]) if pair[0] in COMBINING else (pair[1], pair[0])
        composed = unicodedata.normalize('NFC', letter + COMBINING[accent])
        if len(composed) == 1:
            text = text.replace(pair, composed)
    return text


def hyphen_compounds(pdf: PdfText) -> dict[str, str]:
    """The compound words broken at a line end, as pymupdf4llm joins them (``frequencydomain``) and as written.

    A word broken after a hyphen is a compound when both its parts are words
    the document uses on their own (at least ``_MIN_PART`` letters) and the
    joined word is not one it uses; otherwise the hyphen was a hyphenation.
    """
    words = _document_words(pdf)
    pairs = [(line, following) for page in pdf.pages
             for line, following in zip(page.lines, page.lines[1:]) if following.block == line.block]
    compounds: dict[str, str] = {}
    for line, following in pairs:
        end, start = _LINE_END_HYPHEN.search(line.text), _WORD.match(following.text)
        if end and start and _is_compound(end.group(1), start.group(0), words):
            compounds[end.group(1) + start.group(0)] = f"{end.group(1)}-{start.group(0)}"
    return compounds


@dataclass(frozen=True)
class WordBreaks:
    """The words a PDF breaks with a hyphen on the last line of a block: at a page or column end, before a figure.

    pymupdf4llm drops that hyphen with no next line to join, so the word's two
    halves end one paragraph and start another.
    """
    ends: frozenset[str]
    words: frozenset[str]

    @classmethod
    def of(cls, pdf: PdfText) -> WordBreaks:
        """The words ``pdf`` breaks at the end of a block."""
        ends = set()
        for page in pdf.pages:
            for i, line in enumerate(page.lines):
                last = i + 1 == len(page.lines) or page.lines[i + 1].block != line.block
                match = _LINE_END_HYPHEN.search(line.text)
                if last and match:
                    ends.add(match.group(1))
        return cls(frozenset(ends), frozenset(_document_words(pdf)))

    def glue(self, first: str, second: str) -> str | None:
        """What joins ``first``, ending a paragraph, to ``second``: ``""``, ``"-"``, or None when it is not broken."""
        if first not in self.ends:
            return None
        return '-' if _is_compound(first, second, self.words) else ''


def _document_words(pdf: PdfText) -> set[str]:
    """The words of the PDF, lowercased, without the halves of the words it breaks at a line end."""
    text = '\n'.join(line.text for page in pdf.pages for line in page.lines)
    return set(_WORD.findall(_BROKEN_WORD.sub(' ', text).lower()))


def _is_compound(first: str, second: str, words: set[str] | frozenset[str]) -> bool:
    return (min(len(first), len(second)) >= _MIN_PART and first.lower() in words
            and second.lower() in words and (first + second).lower() not in words)


def restore_hyphens(text: str, compounds: dict[str, str]) -> str:
    """The text with each joined compound word of ``compounds`` written with its hyphen."""
    for joined, written in compounds.items():
        text = re.sub(rf'(?<![^\W_]){re.escape(joined)}(?![^\W_])', written, text)
    return text


def keep_centered_lines(text: str, page: PdfPage, accents: frozenset[str]) -> str:
    """The page's Markdown with the line breaks of its centered blocks kept as hard breaks.

    A paragraph whose every line is a line of the page centered on the axis of
    its text, one of them clearly shorter than the text width, is a title
    block, an author list or an address: its lines are not wrapped prose. A
    justified paragraph never qualifies, since its last line is flush left.
    """
    lines = [line for line in page.lines if line.bbox[2] > line.bbox[0]]
    if not lines:
        return text
    left, right = min(line.bbox[0] for line in lines), max(line.bbox[2] for line in lines)
    centered: dict[str, bool] = {}
    short: dict[str, bool] = {}
    for line in lines:
        key = alnum(compose_accents(line.text, accents))
        middle, width = (line.bbox[0] + line.bbox[2]) / 2, line.bbox[2] - line.bbox[0]
        centered[key] = abs(middle - (left + right) / 2) <= _CENTERED * page.width
        short[key] = width < _SHORT * (right - left)
    blocks = text.split('\n\n')
    for i, block in enumerate(blocks):
        rows = block.strip('\n').split('\n')
        keys = [alnum(row) for row in rows]
        if (len(rows) > 1 and not any(row.lstrip().startswith(_NOT_PROSE) for row in rows)
                and all(centered.get(key) for key in keys) and any(short[key] for key in keys)):
            blocks[i] = block.replace(block.strip('\n'), '  \n'.join(row.rstrip() for row in rows))
    return '\n\n'.join(blocks)


def page_superscripts(page: PdfPage) -> list[tuple[str, str, bool]]:
    """The page's superscripts: text, the letters and digits before it on its line, a space before it."""
    found = []
    for line in page.lines:
        before = ''
        for span in line.spans:
            if span.flags & _SUPERSCRIPT and span.text.strip():
                context = alnum(before)[-_CONTEXT:]
                if len(context) >= _MIN_CONTEXT:
                    found.append((span.text.strip(), context, before[-1:].isspace()))
            before += span.text
    return found


def mark_superscripts(text: str, superscripts: list[tuple[str, str, bool]]) -> str:
    """The page's Markdown with pymupdf4llm's ``[x]`` superscripts written ``<sup>x</sup>``.

    A bracketed text is a superscript only when the page has one with that
    text after the same letters and digits, so a citation ``[1]`` stays.
    """
    if not superscripts:
        return text

    def replace(match: re.Match) -> str:
        space, emphasis, inner = match.group(1), match.group(2), match.group(3)
        before = alnum(match.string[max(0, match.start() - 4 * _CONTEXT):match.start()])
        for sup, context, spaced in superscripts:
            if inner.strip() == sup and before.endswith(context):
                return (space if spaced or emphasis else '') + f"{emphasis}<sup>{inner.strip()}</sup>"
        return match.group(0)

    return _BRACKETED.sub(replace, text).replace('</sup><sup>', '')

