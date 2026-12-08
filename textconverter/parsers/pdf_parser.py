from __future__ import annotations
import os
from ..ast import Document, Image, Paragraph, walk
from ..formats import PDF_MODES, check_choice
from ..logger import log_action, log_warning
from ._bold_headings import header_levels, promote_bold_headings
from ._pdf_figures import place_figures
from ._pdf_geometry import PdfText, read_pdf_text
from ._pdf_layout import join_split_paragraphs, page_furniture, strip_furniture
from ._pdf_text import (
    WordBreaks, compose_accents, hyphen_compounds, keep_centered_lines, mark_superscripts, page_superscripts,
    restore_hyphens,
)
from .markdown_parser import parse_markdown

# GLM-OCR's reference pipeline renders pages at 200 DPI; more mostly costs time.
RASTER_DPI = 200


def _import_pymupdf4llm():
    """Import pymupdf4llm without its layout-package hint.

    The hint is printed to stdout on import, and in MCP mode stdout carries the
    protocol stream.
    """
    try:
        import pymupdf
        if hasattr(pymupdf, "no_recommend_layout"):
            pymupdf.no_recommend_layout()
        import pymupdf4llm
    except ImportError:
        raise ImportError("pymupdf4llm is required to parse PDF files. Install it with `pip install pymupdf4llm`.")
    return pymupdf4llm


def parse_pdf(
    file_path: str,
    *,
    pdf_mode: str = "text",
    code_parsing: bool = False,
    output_dir: str | None = None,
    image_dir_name: str | None = None,
    write_images: bool = True,
    pages_dir: str | None = None,
) -> Document:
    """Parse a PDF into an AST Document.

    Args:
        file_path: PDF file path.
        pdf_mode: ``"text"`` reads the text layer with pymupdf4llm; ``"raster"``
            renders every page to an image, for the image passes to read, for
            scans or PDFs whose text layer is unusable.
        code_parsing: Enable heuristic code-block detection (``text`` mode only).
        output_dir: Base directory for extracted images (current directory if None).
        image_dir_name: Image subdirectory name inside ``output_dir``.
        write_images: Extract embedded images (``text`` mode only).
        pages_dir: Folder for the page images of ``raster`` mode (``output_dir`` if None).

    Raises:
        ValueError: If ``pdf_mode`` is not one of ``formats.PDF_MODES``.
    """
    check_choice("pdf_mode", pdf_mode, PDF_MODES)
    if pdf_mode == "raster":
        return _parse_raster(file_path, pages_dir or output_dir or os.getcwd())

    pymupdf4llm = _import_pymupdf4llm()

    # Extract markdown, saving images into the target directory
    kwargs = {'write_images': write_images}
    created_dir = None
    if write_images and output_dir:
        target_dir = output_dir
        if image_dir_name:
            target_dir = os.path.join(output_dir, image_dir_name)
            os.makedirs(target_dir, exist_ok=True)
            created_dir = target_dir
        kwargs['image_path'] = target_dir
    pdf_text = read_pdf_text(file_path)
    kwargs['hdr_info'] = header_levels(pymupdf4llm.IdentifyHeaders(file_path), pdf_text)
    chunks = pymupdf4llm.to_markdown(file_path, page_chunks=True, **kwargs)
    md_text = _join_pages(_page_markdown(chunks, pdf_text))

    # Clean up created_dir if it was created but remains empty (no images in PDF)
    if created_dir and os.path.exists(created_dir):
        try:
            if not os.listdir(created_dir):
                os.rmdir(created_dir)
        except OSError as exc:
            log_warning(f"Could not remove empty image directory {created_dir}: {exc}")

    if not write_images:
        import re
        md_text = re.sub(r'\*\*==>\s*picture.*?<==\*\*\n?', '', md_text)

    # Re-parse through our own Markdown parser to keep the AST consistent
    doc = parse_markdown(md_text, code_parsing=code_parsing, indented_code=False)
    join_split_paragraphs(doc, WordBreaks.of(pdf_text))
    promote_bold_headings(doc)

    # Strip the directory prefix from image paths so references stay relative to the document
    for node in walk(doc):
        if isinstance(node, Image):
            basename = os.path.basename(node.src)
            node.src = f"{image_dir_name}/{basename}" if image_dir_name else basename
    return doc


def _page_markdown(chunks: list[dict], pdf_text: PdfText) -> list[str]:
    """The Markdown of each of pymupdf4llm's page chunks, repaired from what the PDF shows.

    A page loses its own running heads, footers and page numbers, then its
    text takes the accents and compound hyphens of the PDF, its figures their
    captions, its centered blocks their lines and its superscripts.
    """
    furniture = page_furniture(pdf_text)
    compounds = hyphen_compounds(pdf_text)
    pages = []
    for chunk in chunks:
        number = chunk['metadata'].get('page')
        text = strip_furniture(chunk['text'], furniture.get(number, []))
        text = restore_hyphens(compose_accents(text, pdf_text.stacked_accents), compounds)
        page = pdf_text.page(number) if isinstance(number, int) else None
        if page is not None:
            pictures = [tuple(image['bbox']) for image in chunk.get('images') or []]
            text = place_figures(text, page, pictures, pdf_text.stacked_accents)
            text = keep_centered_lines(text, page, pdf_text.stacked_accents)
            text = mark_superscripts(text, page_superscripts(page))
        pages.append(text)
    return pages


def _join_pages(pages: list[str]) -> str:
    """The pages' Markdown as one text.

    A page ends a block: a blank line follows each, even one ending with an
    image line, which would otherwise take in the first line of the next page.
    """
    return ''.join(text.rstrip('\n') + '\n\n' for text in pages if text.strip())


def _parse_raster(file_path: str, pages_dir: str) -> Document:
    """Render each page to an image file: a Document of one image per page, in order."""
    import pymupdf

    doc = Document()
    with pymupdf.open(file_path) as pdf:
        log_action(f"Rendering {pdf.page_count} pages at {RASTER_DPI} DPI...")
        for number, page in enumerate(pdf, 1):
            path = os.path.abspath(os.path.join(pages_dir, f"page_{number:04d}.png"))
            page.get_pixmap(dpi=RASTER_DPI).save(path)
            doc.children.append(Paragraph(children=[Image(src=path, alt=os.path.basename(path))]))
    return doc
