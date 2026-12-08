# TextConverter Architecture

TextConverter needs to convert between ten heterogeneous document formats (PDF, Word, PowerPoint, Excel, CSV, HTML, Markdown, plain text, LaTeX, JSON), share the same image handling and code detection logic across all of them, and expose that logic through four different interfaces (CLI, MCP, GUI, library) without duplicating it once per interface. The rest of this document explains how the codebase is organized to satisfy that.

## Codemap

```
TextConverter/
├── config.json                      ← AI provider and app-level configuration
├── secrets.json.example             ← Template for API keys (copy to secrets.json)
├── pyproject.toml                   ← Packaging and project setup
├── requirements_dev.txt             ← Development dependencies
├── requirements_prod.txt            ← Production dependencies (includes unified_ai_client)
├── README.md
├── ARCHITECTURE.md
├── CONTRIBUTING.md
├── CHANGELOG.md
├── docs/
│   ├── api.md                       ← Library functions and parameters
│   └── configuration.md             ← Reference for every config.json field
├── DocsInput/                       ← Sample input documents
├── DocsOutput/                      ← Generated output documents
├── tests/                           ← Unit test suite (unittest)
├── Windows Integration/             ← Windows shell context menu integration
│   ├── claude-skills/textconverter-slides/SKILL.md  ← Claude skill: slides in the Markdown the pptx renderer reads
│   ├── convert.cmd                  ← Runs one menu entry: a file, or the clipboard into a folder, never overwriting
│   ├── launch_gui.bat               ← Starts the GUI, optionally on a file
│   └── generate_registry_files.ps1  ← Dynamic registry file generator
└── textconverter/                   ← Core package
    ├── __init__.py                  ← Package initializer, UTF-8 console setup
    ├── __main__.py                  ← CLI entry point (convert / mcp / gui subcommands)
    ├── api.py                       ← Public API: convert(), convert_text(), save_to_file()
    ├── ast.py                       ← Document AST node definitions
    ├── clipboard.py                 ← Windows clipboard as a TextSource: a browser's HTML with its page address, else plain text
    ├── code_detector.py             ← Heuristic code block detection
    ├── config.py                    ← Configuration loading and provider setup helpers
    ├── formats.py                   ← Registry of formats, image handling modes, PDF modes, templates
    ├── _net.py                      ← Outbound HTTP(S) helper; single point of TLS trust-store config
    ├── image_describer.py           ← AI-assisted image classification and description
    ├── images.py                    ← Image passes: download, path resolution, embed, remove; link unwrapping
    ├── regions.py                   ← Page segmentation with Pillow: blocks, reading order, contact sheet, crops
    ├── logger.py                    ← Dual-backend logger (console / Streamlit)
    ├── mcp_tools.py                 ← MCP tool definitions
    ├── options.py                   ← ConvertOptions dataclass (validated conversion options), TextSource (a document given as text)
    ├── parsers/                     ← Format-specific parsers
    ├── renderers/                   ← Format-specific renderers
    ├── site_profiles/               ← Source-specific HTML cleanup (base.py; one module per site: wikipedia.py, arxiv.py, github.py, ...)
    └── gui/                         ← Streamlit user interface
        ├── app.py                   ← Streamlit web interface entrypoint
        └── file_dialog.py           ← Native file dialogs, run in a child process
```

Every format flows through the same **parser → AST → renderer** pipeline: it is converted to and from a single, format-agnostic in-memory document tree, so adding a new format only requires a new parser and/or renderer; the rest of the pipeline (image handling, code detection, CLI/MCP/GUI) is shared automatically.

1. **Parse**: `parsers/` turns a source (file, raw text, or downloaded URL content) into a `Document` tree (`ast.py`): `pdf_parser.py` (via `pymupdf4llm`, page by page; `_pdf_geometry.py` reads the PDF's lines, spans and boxes once for the repairs; `_pdf_layout.py` removes the running heads, footers and page numbers it finds from the page geometry and joins the paragraphs pymupdf4llm ends mid-sentence, across figures and page breaks; `_pdf_text.py` repairs the text of each page (accents drawn over a letter, compound hyphens, superscripts, the lines of centered blocks); `_pdf_figures.py` gives each figure caption to its picture; `_bold_headings.py` reads bold section titles as headings, as font sizes or as bold paragraphs when the text has none; or, in raster mode, by rendering each page to an image, like an image input), `html_parser.py` (zero-dependency heuristic `HTMLParser` subclass; `_html_extract.py` strips boilerplate for `--extract-html` and, with `site_profiles/`, does source-specific cleanup, and `_html_tags.py` holds the tag sets both share), `latex_parser.py` (`_latex_source.py` first hides code, drops comments, includes files and expands the author's macros; `_latex_inline.py` reads inline commands and `_latex_tables.py` tables), `markdown_parser.py` (`_markdown_inline.py` reads inline syntax), `text_parser.py` (plain text: underlined headings, lists, quotes, indented code, grid tables, notes at the end; `_text_format.py` holds the conventions it shares with the renderer), `json_parser.py`, `docx_parser.py` (via `python-docx`; `_docx_blocks.py` assembles lists, quotes, code and captions, and `_omml.py` translates equations to LaTeX), `pptx_parser.py` (via `python-pptx`; `_pptx_xml.py` holds the geometry and the flattening of groups, `_pptx_text.py` the text bodies, bullets and equations, `_pptx_objects.py` tables, charts and SmartArt), `csv_parser.py` (delimiter detection, first row as header), `xlsx_parser.py` (via `openpyxl`: a heading and a table per sheet; `_excel_formulas.py` turns the formulas into `excel` code block lines and back, `_xlsx_shapes.py` reads the text boxes openpyxl does not load), and `image_parser.py` (a document holding the image: what it says comes from the image passes of step 2).
2. **Transform**: `api.py`'s `convert()` orchestrates cross-cutting steps on the AST: downloading and deduplicating remote images, resolving the image options once into an `ImagePlan` (`options.resolve_images`: `image_handling` says what stays in the document, `image_output` how it is written; see the README's [Image Handling](README.md#image-handling) section), optionally unwrapping every `Link` to its text (`discard_links`), and neutralizing links that would run code. A bibliography that a format can only show as LaTeX macros is rebuilt as a node right after parsing (`lift_bibliography`).
3. **Render**: `renderers/` turns the (possibly transformed) `Document` back into a string in the target format: `markdown_renderer.py`, `html_renderer.py` (using `templates.py`), `latex_renderer.py`, `json_renderer.py`, `text_renderer.py` (plain text, no inline markup), and `csv_renderer.py` (the tables as text; `save_to_file()` writes one file per table), `xlsx_renderer.py` (via XlsxWriter, tables only; `_sheets.py` collects the tables and names the sheets, shared with CSV), and `docx_renderer.py` and `pptx_renderer.py` (python-docx and python-pptx; written only by `save_to_file()`, which passes them the transformed AST through the `render` callback of the pipeline, so they see the images still on disk; `_pptx_writer.py` writes and measures a slide's text, and `_office.py` holds what both share). PDF output reuses the HTML renderer: `save_to_file()` renders the HTML in its `printed` mode (notes listed at the end, references resolved, the page `templates.PRINT_TEMPLATE`: the light theme with print rules) and `pdf_renderer.py` prints it with a headless Chromium browser (Edge or Chrome) or, without one, with PyMuPDF's Story layout engine, so PDF output adds no dependency.

### The AST

A small set of `@dataclass` node types (`Document`, `Paragraph`, `Heading`, `Text`, `Link`, `Image`, `Table`, `CodeBlock`, `Equation`, `Citation`, `Footnote`, ...) in `ast.py` models the structural and inline elements common across PDF, Word, PowerPoint, Excel, CSV, HTML, Markdown, plain text, LaTeX, and JSON. `Image` nodes carry both the raw source path and AI-derived metadata (`description`, `category`, `extracted_text`) populated during the transform step, and the `frame` an Office source gives it (a `BoxFrame`: its place and size as percentages of the slide or page, or the range of cells it covers, the same value a text box's preamble line holds), which the Office renderers use to place and size it and Markdown, HTML and LaTeX carry along; an `Image` or `Table` with a `caption` is a figure or a captioned table, `Document` holds the title, author and date, and `Bibliography` the commands and entries of a bibliography.

Passes over the tree never probe node types for their children themselves: `walk()` iterates every node, and `child_lists()` exposes each node's child lists for in-place edits. Both read a single list of child attribute names (the main list first, then captions and document metadata), so a new container node type is registered in one place.

Citations and cross-references (`\cite`, `\ref`, `\label` and their kin in natbib, biblatex, cleveref, varioref and hyperref) are kept as LaTeX macros in every text format, as written, and footnotes too except in Markdown, which has its own (GFM `[^1]`), so they come back unchanged when converted to LaTeX again. So is the bibliography. The HTML output wraps them in `tc-ref` / `tc-footnote` spans (and the title block in `tc-*` classes, labels in `data-label`), which the HTML parser reads back; in HTML that TextConverter wrote, bare macros are read back too.

## Interfaces

All four interfaces are thin wrappers around the same `convert()`/`convert_text()`/`save_to_file()` API in `api.py`, and take their choices (formats, modes, templates) from `formats.py`:

- **CLI** (`__main__.py`): `argparse` subcommands (`convert`, `mcp`, `gui`). `convert --clipboard` takes its source from `clipboard.read_clipboard()`, a `TextSource`, in place of a path.
- **MCP server** (`mcp_tools.py`): `MCPServer` tools (mcp 2.x) over stdio, for use from AI agents/IDEs; a failed conversion is raised as `ToolError`, which the client receives as `isError` with the message.
- **Python library**: direct import of `textconverter.api`.
- **Streamlit GUI** (`gui/app.py`): sidebar for options and for the AI provider, models and context size (models listed live by `unified_ai_client`, saved to `config.json` on request), main area for source (a path or URL, or the clipboard as a `TextSource`)/output and results. The chosen models reach `save_to_file()` as a `config` override, so the GUI holds no conversion logic.

## Invariants

- No business logic is duplicated between the four interfaces above: each one only parses its own kind of input (CLI args, MCP tool parameters, Streamlit widgets) and calls into `api.py`.
- `image_describer.py` is the project's only optional dependency boundary: core parsing and rendering work without `unified_ai_client` installed, and nothing outside `image_describer.py` imports it.

## Cross-cutting concerns

**AI image description** (`image_describer.py`): when `image_handling` requires it, the images are processed in phases, one model per phase so that models swap between phases and never image by image: every image is classified (photo, diagram, text, table, formula, chart, infographic, document scan, logo, map), then pages holding more than text are split into regions, then the non-text ones are described with a category-specific prompt, then text, tables, formulas and scans are transcribed by a dedicated OCR model (GLM-OCR). Models name what they see better than they locate it, so `regions.py`, which calls no model, finds the blocks of a page with Pillow and shows them as numbered tiles on a contact sheet for one labelling call; a split page is replaced in the document by its regions, as ordinary nodes, and its figures are kept as files. A description gets the text around its image in the prompt: from the AST for an image in a document, from the page's transcription for a region, which is why OCR runs first on split pages. Images with the same content are processed once. OCR answers, which may hold HTML tables, are parsed by `parsers/transcription_parser.py`. Image sources and raster PDF pages are images of a document like any other, so they take this same path. All calls go through `unified_ai_client`'s `call_ai()`/`preload_model()`/`configure_provider()`.

**Configuration** (`config.py`): `config.json` is loaded into typed dataclasses (`AppConfig`/`AiConfig`/`HtmlConfig`/`WikipediaCleanupConfig`), resolved in priority order CWD, then package root, then built-in defaults, so the app always starts even without a `config.json` present. Provider connection settings (e.g. the `"ollama"` block) intentionally stay a plain `dict`: their shape is provider-specific and owned by `unified_ai_client`, not by TextConverter.

**Logging** (`logger.py`): a dual-backend logger (`log_success`, `log_error`, `log_action`, ...) prints to the console by default and switches to Streamlit widgets when `set_backend("streamlit")` is called by the GUI, so the same business logic code path drives both interfaces without any conditional branching.

**Site cleanup profiles** (`site_profiles/`): during `--extract-html`, `convert()` asks `resolve_profiles()` which `SiteProfile` subclasses recognize the page (by origin URL or an HTML fingerprint). Each matched profile is built with its own settings (`from_config`) and contributes two cleanup hooks: `skip_subtree()` is consulted by `_html_extract.py`'s `_ContentExtractor` for every start tag to drop site chrome before the AST is built, and `clean_ast()` runs once on the finished tree for structural edits. Most profiles derive from `SelectorProfile`, which matches by host (and `matches_path`), drops elements declared by class, class prefix (for build-hashed class names), id, attribute or tag, and makes relative links absolute against the page's URL (passed to `from_config`); `drop_empty_sections` removes headings left without content, by what the page fills in with JavaScript or by the cleanup itself (Wikipedia's reference list). Profiles: `WikipediaProfile` (any MediaWiki page, by host or fingerprint; its settings live in the `html.wikipedia` config dataclass), and, without settings, arXiv, GitHub, MDN, RFC Editor, Wiktionary and Wikidata (the last two apply together with the Wikipedia one). Profiles never touch `Image` nodes: image handling stays in `api.py` and `images.py`. The default for whether profiles run is `html.site_cleanup`, overridable per call via `site_cleanup` / `--site-cleanup` / `--no-site-cleanup`.

**Outbound HTTP / TLS** (`_net.py`): every download (URL source in `api.py`, remote images in `images.py`) goes through `_net.fetch()`, which sets the User-Agent, returns the body with its `Content-Type` and charset, and raises `DownloadError`; it calls `_net.open_url()`, which is `urllib.request.urlopen()` plus a verifying `SSLContext` from `_net.ssl_context()`. That context uses the OS-native trust store via `truststore` (roots stay current through the OS), falling back to the `certifi` bundle, then to the stdlib default, so verification does not depend on the possibly-stale OpenSSL/system CA set. This is the only place TLS trust is configured; tests exercise the real path rather than disabling verification.
