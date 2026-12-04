# Library API

The functions live in `textconverter.api` and, with `ConvertOptions` and `TextSource`, are also exported by the `textconverter` package. The CLI, the MCP tools and the GUI are thin wrappers around them.

```python
from textconverter import ConvertOptions, TextSource, convert, convert_text, save_to_file

md = convert("DocsInput/document.pdf", "markdown")
html = convert_text("# Title", "markdown", "html", ConvertOptions(template="dark"))
save_to_file("https://example.com", "DocsOutput/example.md", ConvertOptions(extract_html=True))
save_to_file(TextSource("<p>Pasted</p>", "html", "https://example.com/page"), "DocsOutput/page.docx")
```

## `ConvertOptions`

```python
@dataclass
class ConvertOptions:
    template: str = "plain"
    image_handling: str = "auto"
    image_output: str = "auto"
    code_parsing: bool = False
    extract_html: bool = False
    discard_links: bool = False
    site_cleanup: bool | None = None
    pdf_mode: str = "text"
    spare_gpu: bool | None = None
```
How a document is converted. Values are checked on creation: an unknown `template`, `image_handling`, `image_output` or `pdf_mode` raises `ValueError` before any download or AI call. The accepted values are listed in `textconverter.formats`.

- `template`: HTML template: `"plain"`, `"light"` (also `"light-theme"`, `"pretty"`) or `"dark"` (also `"dark-theme"`). Used for HTML output.
- `image_handling`: What happens to the images in the document: `"auto"` (default, depends on the source and the output), `"discard"`, `"keep"`, `"split"`, `"transcribe"`, `"describe"`, `"replace"` or `"append"` (see the README's [Image Handling](../README.md#image-handling)).
- `image_output`: How the images left in the document are written: `"auto"` (default, the output format's own), `"embed"` or `"link"`. A format that offers one way only uses it, with a warning when another is asked for.
- `code_parsing`: Enable heuristic code-block detection (Markdown, Word and PowerPoint sources, and PDF sources in text mode). In Word and PowerPoint it looks at paragraphs of unformatted text, also in quotes and text boxes, and merges the adjacent ones it recognizes; text in a monospaced font or a code style is read as code without it.
- `extract_html`: Strip boilerplate and isolate main content when parsing HTML.
- `discard_links`: Replace every hyperlink with its visible text (any source format).
- `site_cleanup`: Override for site-specific HTML cleanup during `extract_html`. `None` uses the `html.site_cleanup` config default; `False` disables it for this call.
- `pdf_mode`: How PDF input is read. `"text"` (default) uses the text layer; `"raster"` renders every page at 200 DPI to an image, which `image_handling` then treats like any other (by default each page is classified and its text transcribed), for scans or PDFs whose text layer is unusable. `"discard"` raises `ValueError` there and on an image source, whose images are the document.
- `spare_gpu`: Leave the GPU to the models already on it, such as a model calling TextConverter (see `ai.spare_gpu` in [configuration.md](configuration.md#ai)). `None` uses the config value; `True` or `False` overrides it for this call.

## `TextSource`

```python
@dataclass(frozen=True)
class TextSource:
    text: str
    from_format: str
    url: str | None = None
```
A document given as text, which `convert()` and `save_to_file()` take in place of a path or URL; this is how text reaches the outputs that only `save_to_file()` writes (PDF, Word, PowerPoint, Excel). `from_format` is required and must be a text format (`"markdown"`, `"text"`, `"html"`, `"latex"`, `"json"`, `"csv"`): an unknown or binary one raises `ValueError` on creation. `url` is the page the text comes from, such as HTML copied from a browser: site cleanup recognizes the site by it, and relative image addresses are downloaded from it. Passing a `from_format` to `convert()` or `save_to_file()` that is not the source's own raises `ValueError`.

## `convert()`

```python
def convert(
    source: str | TextSource,
    to_format: str,
    options: ConvertOptions | None = None,
    *,
    from_format: str | None = None,
    output_dir: str | None = None,
    image_dir_name: str | None = None,
    config: AppConfig | None = None,
) -> str:
```
Convert a file, a remote URL or a `TextSource` and return the result as a string.

- `source`: A file path, an `http://`/`https://` URL, or a `TextSource`. A path that does not exist raises `FileNotFoundError`.
- `to_format`: `"markdown"`, `"text"` (plain text), `"html"`, `"latex"`, `"json"` or `"csv"` (the first table; PDF, Word, PowerPoint and Excel output go through `save_to_file()`, which also writes one CSV file per table).
- `from_format`: `"markdown"`, `"text"`, `"html"`, `"latex"`, `"json"`, `"pdf"`, `"docx"`, `"pptx"`, `"csv"`, `"xlsx"` or `"image"`. Inferred when omitted: from the file extension (`.txt` and `.text` are plain text, `from_format="markdown"` reads one written in Markdown; the AST is `"json"` from a `.aston` file, and a `.json` file is read as one only with `from_format="json"`); for a URL, from the response's `Content-Type`, then the URL's extension, else HTML. A downloaded text page is decoded with the charset of its `Content-Type` or `<meta charset>`, else UTF-8. A PDF, Word, PowerPoint or Excel source that is not what `from_format` says raises `ValueError`.
- A URL that cannot be downloaded raises `textconverter._net.DownloadError` (a `RuntimeError`).
- `output_dir` / `image_dir_name`: Base directory and subdirectory name used to write downloaded and extracted images. Image paths in the result are relative to `output_dir` (to the source's folder when it is None), so local images referenced by a source in another folder still resolve.
- `config`: A `textconverter.config.AppConfig` to use instead of `config.json` (e.g. `load_config()` with the AI provider or models changed).

## `convert_text()`

```python
def convert_text(
    text: str,
    from_format: str,
    to_format: str,
    options: ConvertOptions | None = None,
    *,
    output_dir: str | None = None,
    image_dir_name: str | None = None,
    config: AppConfig | None = None,
) -> str:
```
Convert a document given as text: `convert(TextSource(text, from_format), to_format, ...)`. `from_format` is required and must be a text format (`"markdown"`, `"text"`, `"html"`, `"latex"`, `"json"`, `"csv"`); the text is never read as a file path, even when it names an existing file. Other parameters as in `convert()`.

## `save_to_file()`

```python
def save_to_file(
    source: str | TextSource,
    output_path: str,
    options: ConvertOptions | None = None,
    *,
    from_format: str | None = None,
    config: AppConfig | None = None,
) -> list[str]:
```
Convert a file, URL or `TextSource` like `convert()`, write the result to `output_path` and return the paths written (`[output_path]`, or one path per table for a `.csv` output with several tables, then `<output stem>_regions.png` for an image source: the image with what the AI found in it). The output format comes from its extension (`.md`, `.txt`, `.html`, `.tex`, `.aston` for `"json"`, `.pdf`, `.docx`, `.pptx`, `.xlsx`, `.csv`); linked images go to a `<output stem>_images` folder next to it, while embedded ones leave no folder. An output path that is the source file itself raises `ValueError`, and a missing output folder is created before the conversion starts (`OSError` if it cannot be).

A `.pdf` output path renders the document as HTML with a print version of the light theme (smaller type, code lines wrapped) and prints it: with a headless Edge, Chrome or Chromium when one is installed (full styling, formulas typeset by MathJax when online), otherwise with PyMuPDF's built-in layout engine (simpler styling, formulas shown as TeX). `template` is ignored, and images are embedded in the PDF. Nothing reads a PDF back, so references show what they stand for: notes are numbered and listed at the end, a citation shows its keys in brackets, `\ref` the number of its label when it can be told (a section, table or figure), else the label in brackets; the bibliography shows its entries only. HTML output keeps the macros visible.

A `.docx` output path writes the document with python-docx (A4, the built-in Word styles): headings, formatting, links, nested lists (each list counts from its own start), quotes, code (style `Code`), tables with a header row, auto-numbered captions (`SEQ` fields), images (embedded; WebP is converted to PNG; a picture with a frame takes its size, never wider than the text, and with a place on the page floats there), and native footnotes. Equations become native Word equations (fractions, scripts, radicals, sums and integrals, delimiters, functions, accents, matrices, `cases` and aligned equations; display environments are read back as `align`, and `equation` and `equation*` as a plain display); a formula using anything else stays LaTeX text in a style the Word parser reads back, with a warning. Citations, cross-references and the bibliography stay LaTeX macros. A code block's language is kept in a content control around it. A block quote whose first paragraph reads `Text box (x 10%, y 50%, w 30%, h 20%, font 14pt)` becomes a floating text box at that frame (percentages of the page; without `y` it stays at its paragraph), its text at that size. Title and author in the file properties are one line of at most 255 characters: line breaks become `; `, notes stay out, and a longer one is cut at a word, with a warning. Not representable and therefore lost: unnumbered headings, image titles, and a block quote's alert type beyond its label. `template` is ignored, and images are embedded. The file is written to a temporary name and renamed when complete.

A `.pptx` output path writes the document with python-pptx onto a neutral 16:9 template. A level 1 heading is a PowerPoint section (slides before the first one go to a "Default Section"; a section's own text becomes a slide titled like it, and a section without text has no slide of its own), every deeper heading a slide: a level 3 title starts with `#`, level 4 with `##`, and so on. A slide's text (paragraphs, lists, code, equations) is written in the content placeholder, shrunk down to half size until it fits; tables and pictures follow it, in that order, the pictures in a column on the right; a picture whose frame gives a place on the slide goes there instead, and the text stops before it. A block quote whose first paragraph reads `Text box (x 10%, y 50%, w 30%, h 20%, font 18pt)` becomes a text box at that frame (percentages of the slide), starting from that font size (`font` is optional) and shrunk if the text does not fit; any other quote, or one whose frame gives no place on a slide, becomes a text box under the content. Footnotes become the slide's speaker notes. The first slide uses the title layout when it holds one or two plain paragraphs of a section's own text, or under a level 2 heading a single line of at most 80 characters. A document made only of level 1 headings without text, which would have no slide, gets a title slide for each. Equations are native PowerPoint equations (a formula the converter cannot translate stays LaTeX text, with a warning). Metadata goes to the file properties and never to a slide. Not representable and therefore lost: the order of text, tables and pictures within a slide, captions as such (they become italic text), a footnote's position in the text, and the boundary between two consecutive footnotes of one slide. `template` is ignored, and images are embedded.

Reading a `.pptx` source gives a level 1 heading per section (none when the file has at most one section) and a level 2 heading per slide, hidden slides included; a title starting with `#` is a deeper slide, and a section's first slide titled like the section merges into it. A slide's main text box (its content placeholders, else the text box with the most text) is its body; every other text box and text-bearing shape is a quote headed by its frame and font: the size of most of its characters, from the run, the shape's list style or the presentation's defaults. A section named `Default Section` that comes first, which is what the renderer writes, is no heading. A font that is monospaced (Consolas, Courier, ...) is code. Speaker notes become a footnote on the slide's heading. Tables are read with their header row, native charts as a table of their cached data (the chart title is the caption), SmartArt as a nested list of its text (its structure is lost; writing it as a text diagram language such as Mermaid is a possible future step), embedded objects as their preview image; a picture keeps its frame on the slide. The theme, animations and transitions are ignored; video and audio, shapes without text, connectors and links to slides are dropped with a single warning.

Spreadsheets keep only tables. A `.xlsx` output path writes each table of the document as a sheet (XlsxWriter) named after the nearest heading above it (at most 31 characters, `[]:*?/\` replaced by spaces, a repeated name gets ` (2)`; `Sheet1`, `Sheet2`, ... without a heading); the header is the bold first row. A code block in the `excel` language under a table lists its formulas, one per line, as `D2:D100 = B2*C2` (a range, then the formula of its first cell, whose references move with the other cells) or `E5 = SUM(E2:E4)`; each formula cell is written with its table text as the stored result. A cell's text becomes a number, a boolean (`TRUE`/`FALSE`), a date (`2026-10-30`, `2026-10-30 14:30:00`) or a time (`14:30:00`) only when that is exactly how reading would write the value back (`007` and `1,5` stay text). A footnote in a cell is its comment, a link its hyperlink, and an embedded image in it is anchored to it (as large as fits in the range of cells its frame gives, when it gives one), its description, if it keeps one, in the comment. A quote after a table headed by a range of cells, `Text box (C4:F8, font 12pt)`, is a text box over those cells, in one style (XlsxWriter holds no more). Everything else in the document is dropped, and a document without a table raises `ValueError`. A `.csv` output path writes the tables as UTF-8 with a BOM, comma-separated: the file itself for one table, else `<stem>_<sheet name>.csv` for each; `convert(..., "csv")` returns the first table (with a warning when there are more). In both formats inline code is its text, math stays `$...$` and citations and cross-references stay LaTeX macros.

The tables of a PDF are found in its text layer only when they are drawn with ruled lines: a table laid out by alignment alone (typical of journals) stays text. `pdf_mode="raster"` reads the page images instead, and what it finds depends on the AI model.

Reading a `.xlsx` source gives a level 1 heading and a table per visible sheet (no heading for a workbook with one sheet); the table starts at A1 so the formula coordinates stay true, and its first row is the header. Values are normalized (whole numbers without `.0`, dates in ISO form, `TRUE`/`FALSE`, a formula cell shows its stored result, empty with a warning when the file stores none), comments are footnotes, hyperlinks links, partial bold/italic/strikethrough/script formatting is kept (not on the header row), and an image anchored to a cell is extracted like PDF images, its frame the range of cells it covers. A text box is a quote after the sheet's table, headed by the cells it covers and its font. Merged cells (the value stays in the first cell), charts, pivot tables, filters, conditional formatting and array formulas are dropped with a single warning. A `.csv`/`.tsv` source is read as one table whose header is the first row, with the delimiter (`, ; <tab> |`) detected and the encoding UTF-8 (with or without a BOM) or else Windows-1252. The Excel file's title, author and creation date are the document metadata.

A LaTeX source is read as a subset of LaTeX, not typeset. `\input` and `\include` read `.tex` files in the source's folder or below it, nothing else (`convert_text()` has no folder, so it reads none; a file not read is reported). `\newcommand`, `\renewcommand`, `\providecommand`, `\def` and `\DeclareMathOperator` are expanded in the text and in formulas; `\def` with delimited parameters is reported instead. `\begin{comment}` and `\iffalse ... \fi` are dropped. Citations and cross-references of LaTeX, natbib, biblatex, cleveref, varioref and hyperref stay macros, as written, in every format, and so do the bibliography's commands and a `thebibliography`, one per paragraph; the LaTeX output loads the packages they need. `\part` and `\chapter` are headings, the highest command in the document being level 1, and LaTeX output then uses the `report` class. A display formula keeps its environment (`equation`, `equation*`, `align`, ...); `\[...\]` and `$$...$$` have none, and LaTeX output writes them as `\[...\]`, or `equation` if they hold a `\label`. A code block's language travels as a `% language: x` comment above its `verbatim`. A command the parser does not know keeps its arguments as text, and all such commands are named in one warning.

A Markdown source follows CommonMark and GFM. HTML in it goes through the HTML parser: a block or an `<img>` gives real nodes, any other tag is dropped and its content stays; HTML comments are dropped. A list after a blank line continues the one before only if it is the same kind and, when numbered, its number follows. A fence that is never closed makes the rest of the document code, with a warning. PDF text and AI transcriptions are not read for indented code, as their indentation says nothing.

A link that would run code (`javascript:`, `vbscript:`, `data:`) points to `#` in every output, with a warning; only JSON output keeps the address.
