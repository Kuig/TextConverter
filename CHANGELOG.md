# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.7.1] - 2026-12-08

### Fixed

PDF input, as seen on a Springer LNCS paper typeset with LaTeX:

- Running heads and page numbers set lower on the page (up to 15% of its height, where LNCS on A4 paper puts them)
  are removed like the others.
- A page ending with a picture no longer takes in the first line of the next page.
- Section titles set larger than the text in a bold font that does not say it is bold (Computer Modern's `CMBX`)
  are headings again.
- A figure's caption (`Fig. 1.`, `Figure 1:`) is given to its picture, which moves to it, so HTML has a `<figure>`,
  LaTeX a `figure` with `\caption` and Markdown a `Figure:` line; sub-captions such as `(a) ...` join the caption.
  A picture whose caption cannot be told for sure stays where it was.
- A sentence interrupted by a figure, a caption or a page break is whole again, and so is a word broken with a
  hyphen at a page end.
- An accent LaTeX draws over a letter (`Universit´a`) is the accented letter (`Universitá`), and a compound word
  broken at a line end keeps its hyphen (`frequency-domain`, no longer `frequencydomain`).
- Superscripts are superscript text (`Presti,<sup>1</sup>`, `km s<sup>−1</sup>`) instead of `[1]`, and the lines of
  a centered block, such as the affiliations under the authors, stay separate lines.

## [0.7.0] - 2026-12-04

### Added

- `--site-cleanup` runs the site cleanup profiles for one conversion when `html.site_cleanup` is off in
  `config.json`, as `--no-site-cleanup` skips them when it is on.
- `ai.spare_gpu` in `config.json` (default `false`) leaves the GPU to the models already on it, for a TextConverter
  driven by a model on the same Ollama server: a model already loaded is used where it is, with its own context
  size, and one that is not loads on the CPU while another model holds GPU memory. `--spare-gpu` / `--no-spare-gpu`,
  the MCP tools' `spare_gpu` argument and `ConvertOptions.spare_gpu` override it for one conversion, and the GUI
  has a **Spare GPU** checkbox. A provider that cannot honour it (`lmstudio`, `llamacpp`) makes the conversion fail
  before any image is read.
- A Claude skill, `Windows Integration/claude-skills/textconverter-slides/SKILL.md`: it describes the Markdown that
  becomes a good PowerPoint deck (slides, sections, title slide, speaker notes, placed pictures and text boxes) and
  how to convert it, so Claude writes slides ready for `textconverter convert deck.md deck.pptx`.

### Changed

- Requires `unified-ai-client>=0.12.1` for AI features.
- The GUI shows a timed spinner while it lists the AI providers and models, so a slow server no longer looks like
  a frozen page.

### Fixed

- The GUI provider menu works with UnifiedAiClient 0.12, which moved a provider's file types to
  `ProviderInfo.capabilities`.

## [0.6.1] - 2026-11-29

### Changed

- With `--extract-html`, an element marked `role="navigation"` is dropped like `<nav>`, on any site: Wikipedia's
  "Part of a series" sidebar no longer opens the article as a table of links.

## [0.6.0] - 2026-11-28

### Added

- The clipboard as a source, on Windows: `textconverter convert --clipboard out.md`, and **Source: Clipboard** in the
  GUI. A page selected and copied in the browser is converted with the address it came from, so its relative images
  are downloaded and site cleanup recognizes the site, without saving the page first; without HTML on the clipboard,
  or with `--from`, its plain text is read. In the library, `convert()` and `save_to_file()` take a `TextSource`
  (text, its format and the page it comes from) in place of a path, so text reaches PDF, Word, PowerPoint and Excel
  output too.
- **Paste with TextConverter** in the Explorer menu of a folder's background: the clipboard converted into the folder
  as `clipboard_converted<ext>`, to any output format, keeping the main content of a copied page.
- Pictures remember where they sit. A picture read from PowerPoint keeps its place and size on the slide, one from Word
  its size on the page (and its place when it floats), one from Excel the range of cells it covers. PowerPoint output
  puts a picture back at its place, with the text stopping before it, instead of stacking every picture in a column;
  Word output gives it its size and floats it at its place; Excel output fits it to its range. A frame from a slide
  keeps the picture's proportions on a page.
- The frame travels through the other formats: in Markdown as a comment after the image, invisible when rendered
  (`![Logo](logo.png)<!--Picture (x 10%, y 20%, w 30%, h 40%)-->`), in HTML as `data-frame`, in LaTeX as the size
  (`\includegraphics[width=0.30\paperwidth,height=0.40\paperheight,keepaspectratio]`, read back too), in JSON as the
  image's `frame`.
- The pieces cut from a composite image keep where they sat, when the image's place is known (a picture with a frame,
  a page of a scanned PDF, an image file): a scanned page converted to PowerPoint or Word gets its figures back in
  place. A picture that would mostly cover one already placed on a slide goes to the column instead.
- Site cleanup profiles for arXiv abstract pages, GitHub repository pages, MDN Web Docs, RFC Editor pages, Wiktionary
  and Wikidata, next to Wikipedia's. They keep what a reader (or a model) needs from the page, such as the links to an
  arXiv paper's PDF and a repository's file tree, and make the page's links absolute.
- PDF section titles set in bold body text become headings when the PDF has no other headings (or only its title),
  with the level taken from their numbering (`3.1. Data Collection` under `3. Methodology`). They used to be bold
  paragraphs, so a converted paper had no sections.
- `--extract-html` warns when a page has no text without JavaScript (a single-page app), instead of returning an empty
  document silently.

### Changed

- PDF text loses the furniture printed on its pages: running heads (also when they alternate between even and odd
  pages), footers and page numbers, found from where they sit on the page. They came out in the middle of the text,
  often in the middle of a sentence split across two pages.
- PDF paragraphs that pymupdf4llm ends in the middle of a sentence are joined again: one that ends without
  punctuation and is followed by one starting in lowercase or with a citation mark (`[3], [4]. Consequently...`), or
  one that ends with a comma. Such a paragraph started with `\[3\]` in Markdown, which other tools may read as a
  formula.
- A picture cropped in Word or PowerPoint is extracted cropped, as the document shows it, in every output format.
- `--extract-html` keeps a `<header>` inside the main block (an article's title and byline) and drops `hidden`
  elements; a heading's permalink keeps only its text. A Wikipedia page keeps its title again (the current skin puts it
  in such a header) and its links become absolute.
- `SiteProfile.from_config` takes the page's URL as a second argument.

### Fixed

- The text of a link or of any other element inside `<pre>` was lost (an RFC's references, highlighted code).
- A code block marked `class="brush: js"` (SyntaxHighlighter, MDN) keeps its language.
- Formulas of Wikipedia pages served as MathML without a TeX annotation are read from their TeX source (`data-mw`)
  instead of their visible text, which gave unreadable runs such as `{C=C0NDL=ANα+BDβ+L0`.
- A display formula inside a paragraph (as Wikipedia writes it) is a block of its own in Markdown and plain text,
  between the paragraph's text before and after it, instead of a `$$` on a line with text and a line break after each
  of its lines; in a list item it stays in the item. In a heading or a table cell, where a block cannot go, Markdown
  writes it inline on one line.
- A line of a Markdown `$$` formula that looks like a block (`+ c`, `- c`, `1. c`) no longer gets a blank line inserted
  before it, and a formula indented under a list item loses that indentation, as a fenced code block does.
- Wikipedia pages: a section the cleanup leaves empty loses its heading too, so `keep_reference_list: false` no longer
  leaves an empty `References` heading (with its empty subsections) at the end of the article.

## [0.5.2] - 2026-11-13

### Added

- Plain text (`.txt`, format `text`) as a source and as a target. Its structure is readable and reads back: a title
  between two `=` rules with `Author:` and `Date:` lines, underlined headings, `-` and `1.` lists, `>` quotes, code
  indented by four spaces, grid tables, `$$` formulas and footnotes as `[n]` with their text at the end. There is no
  inline markup: a link is its text with the URL in parentheses, and images are left out (`replace` or `describe`
  keeps their text). Reading joins the lines of a text wrapped at a fixed width (an e-mail, an RFC) and keeps the line
  breaks of any other.
- The Windows context menu offers **to plain text (.txt)** and covers `.txt` and `.text` sources. Run
  `generate_registry_files.ps1` and import `register.reg` again.

### Changed

- `.txt` files are read as plain text, no longer as Markdown: `*`, `_`, `#` and `\` stay as written, and a single line
  break stays a line break. Read Markdown saved as `.txt` with `--from markdown` (`from_format="markdown"`).
- A `.txt` or `.csv` source saved by Notepad as "Unicode" (UTF-16) is read; both also take UTF-8, with or without a
  BOM, and Windows-1252.
- PDF output is printed from a print theme based on the light one: 10.5pt text, A4 margins, tighter spacing.

### Fixed

- A long code line in PDF output is wrapped instead of cut off in a scrolling box, which Edge sometimes printed as an
  image.

## [0.5.1] - 2026-11-10

### Added

- `textconverter gui <file>` starts the GUI with the file as the source; `launch_gui.bat` takes a file too.
- The Windows context menu has **Open with TextConverter**, which opens the GUI on the file, and **to AST (.aston)** among
  the targets.

### Changed

- The Windows context menu is one list of targets with the CLI's defaults: the submenus of 0.5.0 (image choices, raster
  pages, main content) are gone, and those options are in the GUI, through **Open with TextConverter**. Run
  `generate_registry_files.ps1` and import `register.reg` again.
- The AST (format `json`) is written and read as `.aston`, since a `.json` file is not necessarily an AST: a `.json`
  file is read as one only with `--from json` (`from_format="json"`). The format keeps its name, and a URL served as
  `application/json` is still read as AST. The Windows context menu covers `.aston` sources instead of `.json`.

### Fixed

- The Windows context menu showed only the first targets: Explorer shows at most 16 entries of a menu, submenus
  included, and the 0.5.0 submenus took 7 each (a PDF offered only Markdown and LaTeX). Already in 0.4.1 the raster and
  main content entries went past the limit.

## [0.5.0] - 2026-11-02

### Added

- `ai.min_image_pixels`, 1024 by default: images of a document smaller than that (width times height) cost no AI call and stay as they
  are, and so do those in a form no model reads, such as SVG. 0 turns the limit off.
- A phase of the image analysis stops after three failed calls in a row, instead of trying every image in turn, and a stopped
  classification ends the analysis. The log says how many images were read.
- Pages that mix text and figures are split into regions. A `text` or `document_scan` image holding more than text has its
  blocks found with Pillow and labelled by a vision model on one contact sheet: runs of text and tables are transcribed, while
  photos, diagrams and charts are described and kept as files in the image folder, all in reading order. Raster PDF pages and
  image sources get the same treatment. `ai.region_model` (default `gemma4:12b`) turns it on; empty turns it off. A page of plain
  text is recognized without a model and costs no extra call.
- An image source leaves `<output stem>_regions.png` next to the output of `save_to_file()`: the image with what the AI found in
  it, to check a detection by eye.
- A description is told what surrounds its image: title, section, caption and nearby text in a document, the transcribed text of the
  page for a figure of a split page, whose OCR now runs first. `ai.description_context` sets the characters per side (500); 0 turns
  it off.
- `ai.description_thinking`, off by default, leaves thinking to the model in description calls.
- `ai.description_max_tokens` and `ai.ocr_max_tokens`, 4096 by default: a model that loops stops there instead of running until the
  timeout.

### Changed

- **Breaking:** the image options are two. `image_handling` (`--image-handling`) says what happens to the images in the document:
  `discard`, `keep`, `split`, `transcribe`, `describe`, `replace` or `append`. The new `image_output` (`--image-output`) says how the
  ones left are written: `embed` or `link`. `embed`, `link` and `auto_latex` are no longer `image_handling` values. See the README's
  Image Handling.
- The Windows context menu opens a submenu per target on sources with images: **Default** and the image choices, then **Raster pages**
  for a PDF and **Main content** for HTML, which used to be flat entries. Run `generate_registry_files.ps1` and import `register.reg` again.
- The GUI has two image menus, with labels saying what each choice does. **Image output** is off when the output has one way of holding
  images, a line says what the options come to for the paths typed, and without the AI client only what needs no model is offered.
- An image that keeps its description is a real image, followed by the description between marker lines that now name its category:
  the `[Image Reference: ...]` line is gone, and Markdown reads the new form back. A text image transcribed by `describe` is replaced by
  its text, without markers. `Image.render_metadata` is gone.
- An image that has a description already (a JSON or Markdown document read back) is not analyzed again.
- Image sources and raster PDF pages go through the same analysis as the images of a document and take every `image_handling` value:
  `keep` gives the pages as images, without the AI client. `auto` transcribes their text and leaves figures as images, so a photo as
  the source needs `describe` to get a description. `discard` on them is an error, with `replace` for the text alone.
- `parse_image()` and `parse_pdf()` no longer take `config` and call no model; `transcribe_images()` is gone.
- `auto` no longer calls the AI for JSON output, which keeps the images, embedded. JSON is an ordinary source: `discard`, the image
  output and the analysis apply to it.
- The AI calls of image processing no longer think, unless `ai.description_thinking` is set: thinking cost minutes without
  giving better classifications.
- The default Ollama `timeout` goes from 300 to 600 seconds.
- A described image embedded as a data URL shows the image instead of a reference line holding the whole file.
- A model that comes back after another one is preloaded again: left to the next call, it lost `context_size`.

### Fixed

- `auto` to CSV no longer leaves an image folder next to the output.
- The same image under different names costs one AI call, and the same image downloaded from several URLs one file.
- A PDF or Word file converted from a URL no longer tries to download its own extracted images from the site.
- `transcribe` also reads a whole-page scan, which `auto` used to leave as an image unless it held a figure.
- `describe` keeps the image in Word, PowerPoint, Excel and PDF, where it used to leave only a reference to a file. In Excel the
  description of an image in a cell, which used to be lost, is the cell's comment.
- An image in a `data:` URL reaches the AI models with any output, and `link` writes it to a file with any output, not only LaTeX.
- A way of writing images that a format lacks gives the same warning everywhere, where Word, PowerPoint, Excel and PDF were silent.

### Removed

- The `ai.classification_visual_token_budget` and `ai.description_visual_token_budget` settings: Ollama has no such option, ignores
  them and picks the image resolution itself. A `config.json` that still has them works, with a warning about the unknown keys.

## [0.4.1] - 2026-10-31

### Added

- The citation and cross-reference macros of natbib, biblatex, cleveref, varioref, amsmath and hyperref (`\eqref`, `\autoref`,
  `\cref`, `\pageref`, `\hyperref`, `\parencite`, `\autocite`, `\textcite`, `\citeauthor`, ...) stay macros in every format, as
  written, stars included; LaTeX output loads the packages they need.
- The bibliography survives: `\bibliography`, `\bibliographystyle`, `\addbibresource`, `\printbibliography` and
  `thebibliography` are a `Bibliography` node, shown as macros in the formats that have no construct of their own.
- `\part` and `\chapter` are headings; `\input` and `\include` read `.tex` files in the source's folder or below it; the author's
  macros are expanded, also in formulas; `\verb`, `\lstinline`, `\mintinline`, `minted` and `Verbatim` are code; a listing's caption
  is a `Listing: ...` paragraph; `subfigure` keeps every caption; `\footnotemark` with `\footnotetext`, `{\tt x}`, `\begin{math}`,
  a theorem's title, `\thanks` and `\and` are read.
- A text box tells its font size: `Text box (x 10%, y 50%, w 30%, h 20%, font 18pt)`. Word text boxes now give their frame too and are
  written back as floating text boxes; Excel text boxes, which were lost, are read and written back (`Text box (C4:F8, font 12pt)`).
- A code block's language survives LaTeX (`% language: x` above the `verbatim`) and Word (a content control), so the formulas of a
  workbook come back through both.
- Markdown: indented code, shortcut reference links (`[foo]`), entities, closing `#` of a heading; HTML goes through the HTML parser.
- PDF output: notes are numbered and listed at the end, citations show their keys, `\ref` the number of its label when it can be told.
- A file that is not what `from_format` says gives a readable `ValueError`; a missing output folder is created first.

### Changed

- A plain display formula (`$$...$$`, `\[...\]`) is written as `\[...\]` in LaTeX, not `equation`: it has no number. `equation`,
  `equation*` and `displaymath` are kept, in Markdown too (`$$\begin{equation}...`), and a formula with a `\label` stays numbered.
- `discard` also drops an image's caption and a link left empty.
- A numbered list after a blank line starts a new list when its number does not follow: `1. a`, blank line, `1. b` is two lists.
- A link that would run code points to `#` in Markdown and LaTeX too, with a warning; JSON output keeps the address.
- `embed` on LaTeX acts as `link` with a warning, and `data:` images become files.
- `Citation.style` keeps the star (`citet*`); JSON output gains `Document.section_root` and `LineBreak.author_separator`.
- The Markdown, LaTeX and HTML parsers are split by concept: inline syntax, tables and page cleanup have
  their own modules (`_markdown_inline.py`, `_latex_inline.py`, `_latex_tables.py`, `_html_extract.py`,
  `_html_tags.py`). Behaviour does not change.

### Fixed

- LaTeX tables: a cell starting with `(...)` or `[...]` right after `\hline`, `\toprule` or the like was lost; unbalanced braces in
  a cell no longer join the rows.
- Environments inside `$...$` and `\[...\]` stay formulas; `aligned` is no longer wrapped again at every conversion, and `\\` stays
  in formulas in cells, titles and captions.
- A macro with several arguments keeps its content (`\textcolor{red}{word}` gave `red`); unknown ones keep all their arguments and
  are reported in one warning.
- `\begin{comment}` and `\iffalse` no longer reach the output.
- LaTeX output keeps paragraphs apart in quotes, items and abstracts, reads back alerts and line breaks in cells, and keeps `’`.
- Word and PowerPoint: a title or author over 255 characters no longer crashes; file properties keep formulas and line breaks. A JPEG
  that declares 0 dpi is embedded. A presentation written by the converter no longer reads back a `Default Section` heading.
- Markdown: code keeps its indentation; a fence never closed is code, with a warning; hard breaks in list items and the indentation
  of notes are stable; HTML comments are dropped; no private-use character in a title.
- HTML: the second row of a `<thead>` is kept, a first row of `<th>` with `colspan` is the header, and a table inside a cell is text.
- Image paths on another drive use forward slashes.

## [0.4.0] - 2026-10-31

### Added

- CSV and Excel input: `.csv`, `.tsv` and `.xlsx` files, local or downloaded, are read into the AST (`openpyxl` is now a
  dependency). A CSV is one table whose header is the first row (delimiter and encoding detected). A workbook is a level 1
  heading and a table per visible sheet; formulas become an `excel` code block under the table (one line per column or row of
  repeated formula, e.g. `D2:D100 = B2*C2`), cells show their stored result, comments become footnotes, and links, partial
  text formatting and images anchored to a cell are read. Merged cells, charts, pivot tables, filters and conditional
  formatting are dropped with a single warning.
- CSV and Excel output: a `.xlsx` target writes the document's tables only, one sheet each, named after the heading above
  (`XlsxWriter` is now a declared dependency); the `excel` code block under a table gives its formulas, written with the
  table text as their stored result. Footnotes in cells are comments, images are anchored to their cell, `auto` image handling
  resolves to `embed`. A `.csv` target writes the tables as UTF-8 with a BOM: one file, or `<stem>_<sheet>.csv` per table;
  `to_format="csv"` returns the first table, and `auto` image handling resolves to `discard`. A document without a table
  raises `ValueError`. Reading the written Excel file gives back the same AST.
- The Windows context menu offers the conversions of `.csv`, `.tsv` and `.xlsx` files (including CSV to Excel and Excel to CSV).
- Word input: `.docx` files, local or downloaded, are read into the AST (`python-docx` is now a
  dependency). Styles are recognized by name, so documents in any Word language work. Read:
  title and metadata, headings, formatting, links, nested bulleted and numbered lists (mixed
  kinds per level), quotes, code (by font or style), tables (header row, merged cells), captions
  (the `SEQ` label and number are dropped), footnotes and endnotes, images (extracted like PDF
  images), text boxes (as quotes) and equations (Office Math is translated to LaTeX). What the
  AST cannot hold (underline, highlight, headers and footers, shapes) is dropped with a single
  warning.
- Word output: a `.docx` target (`save_to_file`, `textconverter convert x.md x.docx`, the MCP save tool, the GUI) writes headings, formatting, links, nested lists with their own
  numbering, quotes, code, tables with a header row, numbered captions, embedded images and
  native footnotes. Equations are written as native Word equations (a formula the converter cannot translate stays
  LaTeX text, with a warning) and citations as macros. `auto` image
  handling resolves to `embed`. Reading the written file gives back the same AST.
- The Windows context menu offers the conversions of a `.docx` file, and "to Word" for the
  other sources.
- PowerPoint input: `.pptx` files, local or downloaded, are read into the AST (`python-pptx` is now a
  dependency). A section is a level 1 heading, a slide a level 2 heading (a title starting with `#` is a
  deeper slide). The main text box is the slide's body, other text boxes are quotes headed by their frame
  as percentages of the slide, speaker notes are a footnote on the heading, monospaced text is code.
  Tables, native charts (as their data), SmartArt (as a list), pictures, links and equations are read.
  Animations, transitions and the theme are ignored; what the AST cannot hold (video, shapes without
  text) is dropped with a single warning.
- PowerPoint output: a `.pptx` target writes sections, slides, lists, code, tables, pictures, native equations
  and speaker notes onto a neutral 16:9 template, shrinking the text of a crowded slide. A quote headed by
  `Text box (x .., y .., w .., h ..)` is placed at that frame. `auto` image handling resolves to `embed`.
- The Windows context menu offers the conversions of a `.pptx` file, and "to PowerPoint" for the other
  sources.

### Changed

- `save_to_file()` returns the list of paths written.
- The Windows context menu goes from every source to every target, with Excel and CSV added, except JSON and a format to
  itself (HTML to HTML stays, to clean a page up). Results are named `<name>_converted<ext>`, then `<name>_converted2<ext>`
  and so on, so nothing is overwritten; `register.reg` replaces the earlier entries. "main content" entries now read like
  "to Markdown (.md) - main content".
- `code_parsing` also works on Word and PowerPoint sources: unformatted paragraphs that read as code become one code block.
- With a `.csv` or `.xlsx` target and no table, the error tells the likely cause, and suggests `pdf_mode="raster"` for a PDF.
- Word and PowerPoint parsers share image storage (`ImageStore`) and monospace detection, and the renderers
  share how images are read and file properties are written.
- `lift_macros` (reading reference macros written as text) moved from the HTML parser to the
  shared `parsers/_latex_macros.py`; `images.store_image` and `renderers/_common.safe_href` are
  now public helpers.

### Fixed

- LaTeX tables that were lost or garbled, in every output format: `tabularx`, `tabular*`, `tabulary`, `longtable` and
  `xltabular` are tables, a float keeps all its tables, and `sidewaystable` and `wraptable` keep their caption. `\multicolumn`
  and `\multirow` keep their text (a `\multicolumn` is followed by blank cells), rule and color commands leave no trace in the
  cells (`\cline`, `\cmidrule(lr){1-2}`, `
owcolor`, ...), and a row or cell no longer ends inside a group or a nested table.
  A `longtable`'s repeated head and feet are not rows, and its caption and label go to the table.
- CSV and Excel cells keep math (`$x^2$`), citations and cross-references; CSV also keeps inline code. They used to come out empty.
- The confirmation of a `.csv` output with several tables named a file that does not exist: CLI, MCP and GUI report the files written.
- The context menu entries "to HTML" of a `.html` file always failed, because the output was the source file.
- A PowerPoint deck made only of level 1 headings without text had no slide: each now gets a title slide.
- A first slide under a level 2 heading took the title layout with up to two paragraphs: it now needs a single line of at
  most 80 characters.

## [0.3.1] - 2026-10-29

### Added

- The AST can hold more of a document: `Document` metadata (`title`, `author`, `date`), table
  and figure captions and labels (`Table.caption`/`label`, `Image.caption`/`label`), the
  optional arguments of a citation (`Citation.options`, as in `\citep[e.g.][p.~3]{key}`),
  superscript and subscript text (`Text.script`), unnumbered headings (`Heading.numbered`),
  the start of the appendices (`Appendix`), the first number of an ordered list
  (`ListBlock.start`) and task list items (`ListItem.checked`). The JSON output carries the
  new fields; JSON written by 0.3.0 still loads.
- HTML input reads table captions (`<caption>`), figures (`<figure>` with `<figcaption>`),
  superscript and subscript, `<ol start>` and task list checkboxes; HTML output writes them
  back. Markdown and LaTeX output show a caption as a `Table: ...` / `Figure: ...` paragraph.
- Markdown input reads more syntax: `~~~` code fences, setext headings (`Title` over `===` or
  `---`), the first number of an ordered list (`3.`), task lists (`- [ ]`, `- [x]`), GFM
  footnotes (`[^1]` with `[^1]: text`), YAML front matter (`title`, `author`, `date`), a table
  without header (an empty header row), and a `Table: ...` paragraph before a table or a
  `Figure: ...` paragraph after an image as their caption (a `\label{...}` in it is the label).
  Markdown output writes all of them, and a display equation's environment
  (`$$\begin{align}...\end{align}$$`), so LaTeX → Markdown → LaTeX keeps `align`.
- Markdown input reads autolinks (`<https://...>`, `<user@host>`), bare URLs as GFM does
  (`https://...`, `www....`, without trailing punctuation), and the inline HTML tags `<sup>`,
  `<sub>`, `<kbd>`, `<strong>`/`<b>`, `<em>`/`<i>` and `<del>`/`<s>` (any other tag stays
  text). Markdown output writes superscript and subscript as `<sup>`/`<sub>`, and a link
  showing its own URL as a bare URL or an autolink.
- LaTeX input reads `\subparagraph`, `\textsuperscript`/`\textsubscript`, the start of an
  enumerate (`\setcounter{enumi}{2}` before the first item), task items
  (`\item[$\square$]`, `\item[$\boxtimes$]`), and `\textless`, `\textgreater`, `\textbar`,
  `\textcopyright`; LaTeX output writes all of them.

### Changed

- Markdown line breaks follow CommonMark: a single line break inside a paragraph is a space,
  and only two trailing spaces, a trailing backslash or `<br>` make a hard break (the form
  Markdown output already wrote). Text extracted from PDFs no longer keeps every visual line
  as a hard break; hand-written Markdown that relied on single line breaks is reflowed.
- Markdown output writes footnotes as GFM footnotes (`[^1]`, defined at the end) instead of
  `\footnote{...}`, which Markdown input still reads; citations, references and labels stay
  LaTeX macros. Paragraphs of a block quote are separated by a blank `>` line, and a list item
  with several paragraphs makes the list loose (blank lines between items).
- Markdown emphasis follows CommonMark's delimiter rules, in input and output. Input reads
  `***x***`, nesting such as `***a** b*`, emphasis around code or links (`**a `c` b**`), and
  leaves markers that cannot open or close as text: `**Keywords: **x` (a closer after a
  space), as some 0.3.0 output wrote it, now shows its asterisks, as Markdown viewers do.
  Output writes runs of formatting with shared markers (`_a **b** c_` instead of
  `_a _**_b_**_ c_`, `**1. INTRODUCTION**` instead of `**1.** **INTRODUCTION**`), keeps
  spaces outside them (`**Keywords:** x`), uses `*` for italic inside a word and falls back to
  `<strong>`/`<em>`/`<del>` where no marker would work. Literal text escapes what would now
  be markup: a `<` before a letter, a `~` at either end of a run, an underscore run that could
  open or close emphasis, and the `:` of `https://` (or the `.` of `www.`), so a URL written as
  text stays text.
- LaTeX input puts `\title`, `\author` and `\date` in the document metadata instead of a first
  section and plain paragraphs, and LaTeX output writes them back with `\maketitle`. The
  caption and label of a `figure` or `table` belong to its image or table (instead of a
  `Figure: ...` paragraph and a lost `\label`), and LaTeX output writes real `figure` and
  `table` floats. `\section*` stays unnumbered and `\appendix` is kept in LaTeX output (the
  other formats have no numbering).
- LaTeX output writes formatting per run of text, like Markdown output: `\textit{a \textbf{b}}`
  instead of `\textit{a }\textbf{\textit{b}}`, `\textbf{Keywords:} x` with the space outside,
  no space before `\\`, and `{}` after `\\` when the next line starts with `[` (which would be
  read as the break's argument). `<`, `>` and `|` are written `\textless{}`, `\textgreater{}`
  and `\textbar{}`, which the default font encoding needs. LaTeX → Markdown, HTML or JSON →
  LaTeX gives back the same LaTeX, save `\section*` and `\appendix` through Markdown or HTML.
- HTML output marks the reference macros it writes (`\cite`, `\footnote`, `\ref`, `\label`,
  still shown as LaTeX) with `tc-ref` / `tc-footnote` spans, and the document title block
  with `tc-*` classes, so LaTeX → HTML → LaTeX keeps them; the macros of HTML written by
  0.3.0 are read back too. Macros typed in any other page stay text.
- The optional arguments of a citation (`\citep[e.g.][p.~3]{key}`) are kept in every format.
- HTML output: the page `<title>` is the document title (or the first main heading) instead of
  "Document"; a list item holding one paragraph is written without `<p>`; a display formula or
  a figure is no longer nested inside a `<p>`.
- With `--image-handling discard`, a figure's caption stays as text.
- Wikipedia cleanup also drops the "^" back links of the reference list when the citation
  markers they point to are dropped.
- AI image description processes an image file once, however many times the document shows
  it (by its absolute path), and gives the result to every occurrence: one classification
  and one description instead of one per occurrence.
- Embedded images (`embed`, and `auto` for HTML) only pass through a temporary folder:
  downloaded and PDF-extracted images no longer leave an `<output>_images` folder that the
  output does not use. An image with a root-relative path (`/media/x.png`, as in a saved web
  page) that cannot be embedded gets a warning saying why.

### Fixed

- A described image inside a link, a table cell or a heading had its whole description
  crammed into the link text, cell or heading. The reference line now stays there and the
  description follows the paragraph, table or heading; the caption of a described or
  transcribed figure is kept, after its content.
- A table transcribed by GLM-OCR, which writes every row with `<td>`, takes its first row as
  the header again, instead of an empty header row.

- HTML input with a table `<caption>`, or with text directly inside `<ul>`, `<ol>`, `<table>`
  or `<tr>`, no longer crashes the HTML and Markdown output; such text is kept (in the list's
  last item, or before the table as browsers show it), and a cell outside any row opens one.
- An anchor without `href` (`<a name="top">`) is plain text instead of an empty link, and
  MathML without a TeX annotation keeps its text instead of becoming an empty formula.
- Markdown parsing:
  - a `~~~` code fence was read as strikethrough spanning the whole block, and
    strikethrough no longer starts or ends on `~~~`;
  - a code fence at the start of a line after a list ends the list instead of being pulled
    into its last item (and merging the following list into it); an indented fence, or one
    right below the item, still belongs to the item;
  - an indented paragraph after a blank line stays in its list item instead of leaving the
    list and splitting it in two;
  - `***x***` lost its formatting and `**a *b* c**`-like runs written by the renderer
    (`**bold ****_it_**** bold**`) were not valid Markdown.
- `--code-parsing` no longer fences prose as code: a one-line label ending with `:` ("List:",
  "Reference in `requirements.txt`:"), a quote, a bibliography entry (`[4] A. Author, ...`),
  a paragraph with Markdown links, emphasis or citation markers, PDF affiliation and e-mail
  lines, a paragraph that is only a code span. The second check now runs on the text a reader
  sees (what the Markdown parser reads, line by line, without code spans, URLs and short
  `[n]` markers), and only ASCII punctuation counts as code characters (not accented letters,
  `★` or typographic quotes). Unfenced code is still detected.
- LaTeX parsing:
  - a `{...}` group printed its braces (`{\small Original Article}` gave
    `{ Original Article}`); groups now apply font declarations (`{\bfseries ...}`,
    `{\itshape ...}`, `{\em ...}`, `\bf`, `\it`, ...) up to their end, and spaces meeting
    across a group's edge or a dropped command collapse into one;
  - a `%` inside `\url{...}` or the URL of `\href` cut the rest of the line as a comment;
  - an escaped brace (`\{`, `\}`) inside a command's argument ended or extended the
    argument (`\textbf{a\}b}`);
  - a display formula (`\[...\]`, `$$...$$`) inside a paragraph is a block of its own
    between the text before and after it.

## [0.3.0] - 2026-10-26

### Breaking changes

- `convert(source, to_format, options=None, *, from_format, output_dir, image_dir_name,
  config)` and `save_to_file(source, output_path, options=None, *, from_format, config)` take
  a `ConvertOptions` instead of one keyword per option; `is_file` is gone, and text given
  directly goes through the new `convert_text()`. The parsers take keyword-only options with
  uniform names (`parse_html(text, extract_html=...)`, `parse_pdf(path, config=...,
  pdf_mode=...)`, `parse_image(path, config=...)`, `parse_json(text)`), `render_latex(doc)` no
  longer takes `image_handling`, and `config` is a required keyword below the API.
- Requires `mcp>=2.3,<3`; the MCP server runs on `MCPServer` (FastMCP's new name), so
  `textconverter mcp` works again with the mcp 2.x that pip installs.
- MCP: `textconverter_convert_text` takes only text (`text`, `from_format`, `to_format`); files
  and URLs go through the new `textconverter_convert_file`. Errors come back as tool errors
  (`isError`) instead of an `"Error: ..."` result.
- Site profiles are built with their settings (`SiteProfile.from_config()`), and their hooks
  are `skip_subtree(tag, attrs)` and `clean_ast(doc)`.

### Added

- The GUI exposes the provider's context size as a slider (4k to 256k tokens), saved to
  `config.json` with **Save as default**.
- `convert_text()` converts a document given as text; `convert()` now takes only file paths and
  URLs, so text that happens to name an existing file is no longer read from disk.
- `ConvertOptions` groups the conversion options in one validated dataclass, and `formats.py`
  declares the formats, image handling modes, PDF modes and template names in one place.
- `save_to_file()` accepts `from_format`, for URLs or files whose extension does not tell the
  format.
- `.txt` files are read as Markdown.
- `--from` (CLI) and `from_format` (MCP `textconverter_save_file`) set the source format.
- The Windows context menu also covers `.json` sources.
- `Equation` nodes carry an optional `env` (e.g. `align`, `gather*`), so a display environment
  can be reproduced instead of being forced into `equation`.

### Changed

- The committed `config.json` sets the Ollama `context_size` to 8192: at 4096, a page
  transcribed in PDF raster mode could fill the window by itself and come out truncated.
- An unknown template, image handling mode, PDF mode or format raises `ValueError` before any
  work starts, instead of falling back silently (template, image handling) or failing after
  the AI calls (output format).
- `save_to_file()` refuses an output path that is the source file itself.
- The CLI, the GUI and the MCP docstrings take their template, image handling and PDF mode
  choices from the format registry; `--template` rejects unknown names. The GUI file dialogs
  list every supported extension (`.markdown`, `.latex`, `.txt` included).
- The Windows context menu runs the CLI (through `convert.cmd`) with its default options: images
  follow `--image-handling auto` like on the command line, code detection applies to PDF
  sources in text mode, and a failed conversion keeps its window open to show the error.
- JSON input is checked against an explicit registry of node types: an unknown or missing
  `type`, a missing required field or a child list that is not a list raises `ValueError`
  instead of silently dropping the node from the output.
- A URL source's format comes from the response's `Content-Type` first, so a PDF served from
  a URL without `.pdf` (e.g. arXiv) is no longer read as HTML. A failed download raises
  `DownloadError` (a `RuntimeError`).
- Image and file sources downloaded from a URL go to the system temporary folder, not to the
  output or current directory.

### Fixed

- Downloaded pages are decoded with the charset of their `Content-Type` or `<meta charset>`:
  accented letters of a non-UTF-8 page were silently dropped.
- Images are found wherever the output goes: embedding, description and transcription used to
  look for downloaded images next to the source while they were saved next to the output, and
  `convert()` resolved a file's relative images against the current directory. Image links in
  the output are relative to the output folder, so a Markdown file written to another folder
  still points at the source's local images.
- An image with an empty `src` on a web page no longer downloads the page itself as an image;
  a response typed as a non-image (an HTML error page) is not saved as one; an image served as
  `application/octet-stream` keeps its extension instead of becoming `.bin`.
- Protocol-relative image sources (`//host/x.png`) are downloaded instead of being opened as
  network paths on Windows; `data:` images are no longer looked up as files.
- With LaTeX or JSON output, image sources and PDF pages in raster mode are no longer sent to
  the AI a second time.
- A table or formula transcribed from an image inside a document becomes a real table or
  equation, as it already did for an image given as the source: with LaTeX output a table
  used to come out as escaped Markdown text. An image amid text splits its paragraph around
  the transcription. The JSON output holds the transcribed nodes too.
- Image descriptions (`describe`) are parsed like transcriptions in every output: in HTML and
  LaTeX a described table or formula used to be printed as escaped Markdown.
- An AI answer with no text is reported and skipped instead of raising `AttributeError`.
- Tables are padded to their widest row in every output and never cut: LaTeX sized a table on
  its first row and dropped cells beyond it, and Markdown dropped cells beyond the header.
- LaTeX output compiles in more cases: the preamble loads `amsmath`/`amssymb` for equations and
  `natbib` for `\citet`/`\citep`; a multi-line or aligned formula goes into `aligned` (or its
  original `align`, `gather`, ... environment) instead of a bare `equation`; a line break at the
  start or end of a paragraph is dropped; `~` in a link URL is no longer turned into
  `\textasciitilde{}`.
- HTML output renders `javascript:`, `vbscript:` and `data:` links as `#`.
- Strikethrough text is rendered in every format (`~~x~~`, `<s>`, `\sout`), and read from
  HTML `<s>`, `<del>` and `<strike>`.
- HTML main-content extraction (`--extract-html`) no longer corrupts or loses content:
  escaped markup in the text (`a &lt;b&gt;`, code samples) stayed escaped instead of turning
  into tags or vanishing; quoted attributes are no longer truncated; an omitted end tag
  (`</li>`, `</p>`, valid HTML5) inside dropped navigation no longer swallows the rest of the
  page, and a stray end tag no longer ends the main block early.
- HTML parsing: `<br>` (or another void element) inside `<b>`/`<i>` no longer makes the
  following text bold or italic; line breaks of the HTML source are spaces instead of hard
  breaks, and the space between two inline elements (`<b>a</b> <i>b</i>`) is kept; a stray
  end tag (such as `</code>` inside `<pre>`) no longer closes the enclosing block; a first
  row of `<th>` cells without `<thead>` is the table header; unclosed rows and cells are
  closed in place.
- HTML round trips: the page `<title>` becomes the main heading only when the page has no
  `h1` (TextConverter's own HTML is recognized and its placeholder title skipped, so
  md → html → md no longer adds `# Document`); the code language is read from
  `<code class="language-x">` (as written) and only from `language-`/`lang-` classes.
- Lazy-loaded images (`data-src`, `srcset`) keep their real source.
- A block quote starting with "Abstraction" (or any word beginning with "abstract") is no
  longer turned into an abstract.
- A Markdown hard break inside a paragraph is written with two trailing spaces, not four.
- Markdown output escapes literal text that would read back as markup (`*`, `` ` ``, `[`,
  `]`, `$`, word-edge `_`, `~~`, a backslash before punctuation or a macro name, and a line
  starting with `#`, `>`, `-`, `+`, `1.` or `---`); the Markdown parser understands backslash
  escapes. Code spans and code blocks use more backticks than the code holds, and a link or
  image URL with spaces or unbalanced parentheses goes between `<...>`. Markdown round trips
  are stable on the test documents.
- Markdown parsing: the text right after a heading line is no longer dropped; an empty header
  cell (`| | Q1 | Q2 |`) no longer shifts the columns and loses the last one; only a real
  delimiter row (`|---|`) makes a table; an undefined reference (`matrix[i][j]`) stays text
  instead of a link to `#`; an underscore inside a word (`my_var_name`) is not emphasis;
  nested emphasis (`**_x_**`) is bold and italic; `~~x~~` is strikethrough; URLs with
  parentheses (Wikipedia's `Foo_(bar)`) are kept whole; reference links work in list
  continuation lines; `\citet*{...}` is a citation; a code fence right after a `•` item
  belongs to that item; the two trailing spaces of a hard break are not kept as text.
- The described-image block written to Markdown is read back into the image's description
  and category.
- `--code-parsing` no longer alters the code it detects (`__init__` became `init`,
  `a * b * c` became `a  b  c`).
- A root-relative image path in a local HTML file (`/media/x.png`) is kept as is instead of
  being turned into a path on the current drive.
- LaTeX parsing:
  - source line breaks and indentation are spaces, as LaTeX typesets them, instead of hard
    breaks in Markdown and HTML (`\\` stays a line break, which LaTeX output now writes for a
    hard break from any source);
  - `equation*`, `align(*)`, `gather(*)`, `multline(*)`, `flalign(*)` and `eqnarray(*)` are
    equations (the environment is kept), not text like `equation* a=b equation*`;
  - nested lists are kept, `\itemsep` is not an item, and `\item[label]` keeps its label;
  - `%` inside `verbatim`/`lstlisting` is code, not a comment, and `lstlisting`'s
    `language=` sets the code language;
  - `\&` in a table cell is an ampersand, not a column separator;
  - `\emph` and `\textsl` are italic, `\sout` is strikethrough; accents (`\'e`, `` \`a ``,
    `\"o`, `\c{c}`, ...), `\ss`, `\o` and similar, `~` (no-break space), `--`/`---` (dashes),
    `\,` and the other spacing commands become the characters they print;
  - a `\section` after `\sectionmark` is no longer read as plain text;
  - `\citep[e.g.][p. 3]{key}` is a citation;
  - `\texttt{...}` and link URLs lose their LaTeX escapes (`a\_b` is `a_b`);
  - layout environments (`center`, `minipage`, ...) contribute their content instead of their
    name, and `quote` is a block quote;
  - a full-width `\rule` (how LaTeX output writes a horizontal rule) is read back as one.
  LaTeX → LaTeX and Markdown → Markdown round trips are stable on the test documents.
- A transcription with several formulas (`$$a$$ and $$b$$`) is no longer merged into one
  broken equation.
- Without a `config.json`, changing a setting in the GUI (e.g. the context size) no longer
  changes the built-in defaults for every later configuration in the same process.
- A `config.json` section that is not a JSON object (e.g. `"wikipedia": [...]`) is reported
  with a warning before it is replaced by defaults, instead of being ignored silently.
- The GUI's site cleanup checkbox starts from `html.site_cleanup` in `config.json` (it was always
  ticked, so `false` was ignored in the GUI).
- GUI log messages are shown as text: a URL or an error message containing `<` no longer
  injects markup into the page.

### Removed

- `config.get_ai_config()`, which had no callers; use `AppConfig.ai`. `AppConfig` gains
  `provider_settings()` for the active provider's settings block.

## [0.2.0] - 2026-10-26

### Added

- **Site-specific HTML cleanup.** During `--extract-html`, a Wikipedia profile (any language
  edition, recognized by URL or by the MediaWiki markup) removes edit links, navboxes,
  maintenance banners, hatnotes, the table of contents, category footers and inline `[n]`
  citation markers, and drops configurable end-matter sections. `--no-site-cleanup` turns it
  off for one run; the `html` section of `config.json` sets the default and tunes the profile.
- `--discard-links` (API: `discard_links=True`) replaces every hyperlink with its visible text,
  for any source format.
- The GUI exposes the site cleanup and discard links options.
- `docs/configuration.md` documents every `config.json` field.
- **OCR model for text, tables and formulas.** Images are classified first; text, tables,
  formulas and page scans are then transcribed by `ai.ocr_model` (default `glm-ocr`) with its
  task prompts (`ai.ocr_prompts`), while the other categories are still described by the
  description model. HTML tables in OCR answers become regular tables.
- `convert()` and `save_to_file()` take an optional `config` that overrides `config.json`.
- **PDF raster mode.** `--pdf-mode raster` (API and MCP: `pdf_mode="raster"`) renders every
  page and sends it through the AI image pipeline (classification, then OCR or description),
  for scanned PDFs or PDFs with an unusable text layer. A page that cannot be transcribed is
  kept as an image.
- Opt-in live tests against the configured AI provider (`TEXTCONVERTER_LIVE_AI=1`).
- **The GUI offers the available providers and models as menus**, listed by UnifiedAiClient:
  local servers that answer and cloud providers with a key, and the models that accept images,
  for classification, description and OCR. A saved value that is not available stays selected,
  with a warning; a provider that cannot list its models falls back to a text field; a refresh
  button reloads the lists. **Save as default** writes the choice to `./config.json`
  (`AppConfig.save()`).
- The GUI also offers the PDF input mode, PDF as an output type, and images as input files.
- `docs/api.md` documents the library functions (moved out of the README).
- The Windows context menu offers PDF output for every non-PDF source, and a "(raster)"
  variant of every command for PDF sources.
- **PDF output.** An output path ending in `.pdf` prints the light-theme HTML rendering, with
  images embedded: through a headless Edge, Chrome or Chromium when one is installed
  (formulas typeset by MathJax), otherwise through PyMuPDF's built-in layout engine. No new
  dependency.

### Changed

- Requires `unified-ai-client>=0.8.0` for AI features. Since 0.8.0 the library no longer sends
  default sampling values (temperature, top_k, top_p), so the model's own defaults apply.
- The default classification and description model is `gemma4:e2b` (was `gemma4:12b`).
- **Image processing runs in phases, one model at a time** (classify all, describe, then
  transcribe), so each model is loaded once per conversion instead of alternating per image.
- The image category `short_text_table_or_formula` is split into `text`, `table` and `formula`;
  a `config.json` that still uses the old key falls back to the `default` prompt for it.
- Classification and OCR calls use temperature 0 (`ai.classification_temperature`,
  `ai.ocr_temperature`).
- Without `unified_ai_client`, LaTeX and JSON output (`image_handling="auto"`) keep images as
  plain references with a warning instead of failing.
- `pymupdf4llm` is pinned to `>=0.3.4,<1` and `pymupdf` is declared explicitly. Newer
  `pymupdf4llm` releases need `onnxruntime`; where it is unavailable (e.g. on new Python
  versions) pip installed `pymupdf4llm` 2.0, an empty package, and PDF input failed.
- HTML main-content extraction drops a skipped element together with all its nested children.
- The test suite is split into one `tests/test_<area>.py` per area and runs with
  `python -m unittest discover -s tests`; the root `test.py` wrapper is gone. No test can
  reach a live AI model any more (a LaTeX conversion test used to preload one).

### Removed

- The unused `config.configure_provider_from_config()` helper.

### Fixed

- The `--code-parsing` help text described the detection as AI-assisted; it is heuristic.
- The GUI file dialogs sometimes failed with "main thread is not in main loop"; they now run
  in a separate process.
- PDF input no longer prints the `pymupdf_layout` recommendation on stdout, which could also
  corrupt the MCP protocol stream.
- LaTeX output omitted `\usepackage{graphicx}` (or `hyperref`) when the only image or link sat
  inside a link or a table header.
- PDF input left the extraction folder prefix on image paths found in table headers.

## [0.1.4] - 2026-09-10

### Fixed

- Markdown tables: escaped pipes and pipes inside inline code no longer split cells.
- HTML tables with `colspan`/`rowspan` (e.g. from Word) are expanded into a regular grid
  instead of losing or shifting cells; line breaks inside cells are kept in every renderer.

## [0.1.3] - 2026-09-03

### Fixed

- Downloads (URL sources, remote images) failed with "certificate has expired" on systems with
  a stale CA bundle. TLS is now verified against the operating system trust store
  (`truststore`), falling back to `certifi`.

## [0.1.2] - 2026-08-30

### Changed

- AI provider setup and model preloading run once per conversion instead of once per image.
- A failed image description is skipped with a warning instead of writing an error string into
  the document.
- `config.json` loading reports unknown keys and invalid JSON instead of failing silently; the
  JSON AST loader ignores unknown keys with a warning.
- The MCP server routes log output to stderr so it cannot corrupt the protocol stream.
- Documentation split into README, `ARCHITECTURE.md` and `CONTRIBUTING.md`.

## [0.1.1] - 2026-08-08

### Fixed

- Images wrapped in a link were rendered broken.

## [0.1.0] - 2026-08-08

### Added

- First tagged release: conversion between PDF, HTML, Markdown, LaTeX and JSON through a shared
  document AST, with URL inputs, HTML main-content extraction, remote image download, AI image
  classification and description, heuristic code detection, equations, and CLI, MCP, GUI and
  library interfaces.

[Unreleased]: https://github.com/Kuig/TextConverter/compare/v0.7.1...HEAD
[0.7.1]: https://github.com/Kuig/TextConverter/compare/v0.7.0...v0.7.1
[0.7.0]: https://github.com/Kuig/TextConverter/compare/v0.6.1...v0.7.0
[0.6.1]: https://github.com/Kuig/TextConverter/compare/v0.6.0...v0.6.1
[0.6.0]: https://github.com/Kuig/TextConverter/compare/v0.5.2...v0.6.0
[0.5.2]: https://github.com/Kuig/TextConverter/compare/v0.5.1...v0.5.2
[0.5.1]: https://github.com/Kuig/TextConverter/compare/v0.5.0...v0.5.1
[0.5.0]: https://github.com/Kuig/TextConverter/compare/v0.4.1...v0.5.0
[0.4.1]: https://github.com/Kuig/TextConverter/compare/v0.4.0...v0.4.1
[0.4.0]: https://github.com/Kuig/TextConverter/compare/v0.3.1...v0.4.0
[0.3.1]: https://github.com/Kuig/TextConverter/compare/v0.3.0...v0.3.1
[0.3.0]: https://github.com/Kuig/TextConverter/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/Kuig/TextConverter/compare/v0.1.4...v0.2.0
[0.1.4]: https://github.com/Kuig/TextConverter/compare/v0.1.3...v0.1.4
[0.1.3]: https://github.com/Kuig/TextConverter/compare/v0.1.2...v0.1.3
[0.1.2]: https://github.com/Kuig/TextConverter/compare/v0.1.1...v0.1.2
[0.1.1]: https://github.com/Kuig/TextConverter/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/Kuig/TextConverter/releases/tag/v0.1.0
