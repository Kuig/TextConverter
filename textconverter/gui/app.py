from __future__ import annotations
import argparse
import dataclasses
import streamlit as st
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import textconverter.logger as logger
from textconverter.api import save_to_file
from textconverter.formats import (
    IMAGE_HANDLING_CHOICES, IMAGE_OUTPUT_CHOICES, INPUT_FORMATS, OUTPUT_FORMATS, PDF_MODES, TEMPLATE_CHOICES,
    infer_input_format, infer_output_format,
)
from textconverter.options import ConvertOptions, TextSource, resolve_images
from textconverter.clipboard import ClipboardError, read_clipboard
from textconverter.config import DEFAULT_CONTEXT_SIZE, AppConfig, load_config
from textconverter.gui.file_dialog import ask_path

logger.set_backend("streamlit")

# The GUI runs as its own `streamlit run` process and never enters main(),
# so silence the third-party SDK loggers here too.
try:
    from unified_ai_client import list_models, list_providers, silence_sdks
    silence_sdks()
    AI_AVAILABLE = True
except ImportError:
    AI_AVAILABLE = False

FORMAT_LABELS = {"markdown": "Markdown Files", "text": "Text Files", "html": "HTML Files", "latex": "LaTeX Files",
                 "json": "AST Files", "pdf": "PDF Files", "docx": "Word Files", "pptx": "PowerPoint Files",
                 "csv": "CSV Files", "xlsx": "Excel Files", "image": "Images"}


def _filetypes(formats: dict, all_label: str | None) -> list[tuple[str, str]]:
    """File dialog filters for the given formats, from the format registry."""
    patterns = {name: ";".join(f"*{ext}" for ext in f.extensions) for name, f in formats.items()}
    filters = [(FORMAT_LABELS[name], pattern) for name, pattern in patterns.items()]
    if all_label:
        filters.insert(0, (all_label, ";".join(patterns.values())))
    return [*filters, ("All Files", "*.*")]


INPUT_FILETYPES = _filetypes(INPUT_FORMATS, "All Supported Files")
OUTPUT_FILETYPES = _filetypes(OUTPUT_FORMATS, None)
# Session keys of the AI selection, each mirroring the AiConfig field of the same name.
MODEL_KEYS = ("classification_model", "description_model", "ocr_model", "region_model")
NO_OCR_LABEL = "(none: description model transcribes)"
IMAGE_HANDLING_LABELS = {
    "auto": "Automatic",
    "discard": "Remove images",
    "keep": "Keep images",
    "split": "Keep images, split pages into regions",
    "transcribe": "Transcribe text, keep figures",
    "describe": "Transcribe text, keep figures with a description",
    "replace": "Text only: transcriptions and descriptions",
    "append": "Keep images, each with its text",
}
IMAGE_OUTPUT_LABELS = {"auto": "Automatic", "embed": "Embedded in the output", "link": "Linked files"}
# The image handling choices that need no AI model.
NO_AI_HANDLING = ("auto", "discard", "keep")
CONTEXT_SIZES = (4096, 8192, 16384, 32768, 65536, 131072, 262144)
SOURCE_KIND_LABELS = {"file": "File or URL", "clipboard": "Clipboard"}
# How the clipboard is read: "auto" takes a browser's HTML, a format reads the plain text in it.
CLIPBOARD_FORMAT_LABELS = {"auto": "Automatic: a browser's HTML, else plain text", "text": "Plain text",
                           "markdown": "Markdown", "html": "HTML", "latex": "LaTeX", "json": "AST (JSON)",
                           "csv": "CSV"}


@st.cache_data(show_spinner="Listing the AI providers...", show_time=True, max_entries=1)
def _available_providers() -> dict[str, bool]:
    """Providers that can take images now, each with whether it can spare the GPU.

    Local servers count when they answer, cloud providers when they have a key.
    """
    return {p.name: p.capabilities.spare_gpu for p in list_providers() if "image" in p.capabilities.file_types}


def _spares_gpu(provider: str) -> bool:
    """Whether ``provider`` honours spare_gpu; a provider not listed now is given the benefit of the doubt."""
    return _available_providers().get(provider, True)


@st.cache_data(show_spinner="Listing the models...", show_time=True, max_entries=16)
def _available_models(provider: str) -> tuple[list[str], str]:
    """Image-capable model ids of a provider, and the error if they could not be listed.

    A model whose input types are unknown is kept.

    Returns:
        (model ids, '') on success, ([], error message) on failure.
    """
    try:
        models = list_models(provider)
    except Exception as exc:
        return [], str(exc) or type(exc).__name__
    return [m.id for m in models
            if not m.embeddings and (m.file_types is None or "image" in m.file_types)], ""


def _configured_context_size(provider: str) -> int:
    """The provider's ``context_size`` in config.json, or the default when it sets none."""
    return load_config().provider_settings(provider).get("context_size", DEFAULT_CONTEXT_SIZE)


def _start_source() -> str:
    """The source given by ``textconverter gui <file>`` (``--source`` after ``--``), or ''.

    Other arguments, such as a test runner's, are ignored.
    """
    parser = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    parser.add_argument("--source", default="")
    return parser.parse_known_args()[0].source


def _init_state() -> None:
    """Fill the session state with the paths and the AI selection from config.json."""
    ai = load_config().ai
    defaults = {"source": _start_source(), "output": "", "source_kind": "file", "provider": ai.provider,
                "context_size": _configured_context_size(ai.provider), "spare_gpu": ai.spare_gpu}
    defaults.update({key: getattr(ai, key) for key in MODEL_KEYS})
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)


def _on_provider_change() -> None:
    """Clear the model choices and load the new provider's context size."""
    st.session_state.update({key: "" for key in MODEL_KEYS})
    st.session_state.context_size = _configured_context_size(st.session_state.provider)


def _path_field(label: str, key: str, placeholder: str, filetypes: list, save: bool) -> str:
    """A text input bound to st.session_state[key], with a button opening a file dialog."""
    col_text, col_btn = st.columns([4, 1], vertical_alignment="bottom")
    with col_btn:
        if st.button("💾" if save else "📁", key=f"{key}_btn", use_container_width=True,
                     help="Browse for output path" if save else "Browse for source file"):
            selected = ask_path(st.session_state[key], filetypes, save=save)
            if selected:
                st.session_state[key] = selected
    with col_text:
        # The source field is hidden while the clipboard is the source: keep what was typed.
        return st.text_input(label, key=key, placeholder=placeholder, persist_state="page")


def _provider_picker() -> str:
    """Provider selectbox; a saved provider that is unavailable stays selectable, with a warning."""
    options = list(_available_providers())
    current = st.session_state.provider
    if current not in options:
        options = [current, *options]
        st.caption(f"⚠️ '{current}' is not available now: server not running or no API key.")
    return st.selectbox("Provider", options, key="provider", on_change=_on_provider_change)


def _model_picker(label: str, key: str, provider: str, optional: bool = False) -> None:
    """Model selectbox bound to st.session_state[key].

    Falls back to a text input when the provider cannot list its models. A
    saved model that is not offered stays selectable, with a warning.

    Args:
        label: Widget label.
        key: Session state key, also the AiConfig field name.
        provider: Provider whose models are offered.
        optional: Offer "" (no model) as the first choice.
    """
    models, error = _available_models(provider)
    if not models:
        st.text_input(label, key=key)
        reason = error.rstrip(".") or "the provider offers none"
        st.caption(f"⚠️ Models of '{provider}' could not be listed ({reason}). Type the model name.")
        return
    current = st.session_state[key]
    # Ollama lists "name:latest" for a model configured as plain "name".
    if current and current not in models and f"{current}:latest" in models:
        current = st.session_state[key] = f"{current}:latest"
    options = ([""] if optional else []) + models
    if not current and not optional:
        st.session_state[key] = models[0]
    elif current not in options:
        options = [current, *options]
        st.caption(f"⚠️ '{current}' is not offered by '{provider}' now.")
    st.selectbox(label, options, key=key,
                 format_func=lambda m: NO_OCR_LABEL if m == "" else m)


def _context_size_picker() -> None:
    """Context size slider over CONTEXT_SIZES; a saved size off that scale is added, with a warning."""
    current = st.session_state.context_size
    options = CONTEXT_SIZES
    if current not in options:
        options = tuple(sorted({*options, current}))
        st.caption(f"⚠️ Context size {current} from config.json is not one of the standard sizes.")
    st.select_slider(
        "Context size", options, key="context_size",
        format_func=lambda size: f"{size // 1024}k" if size % 1024 == 0 else str(size),
        help="Tokens per call, shared by the image and the answer; raise it if long pages come out "
             "truncated. More context uses more memory. Ignored by providers without this setting.",
    )


def _spare_gpu_picker(provider: str) -> None:
    """Spare GPU checkbox, disabled for a provider that cannot keep a model off the GPU."""
    st.checkbox(
        "Spare GPU", key="spare_gpu", disabled=not _spares_gpu(provider),
        help="Leave the GPU to the models already on it, such as a model calling TextConverter: a model "
             "already loaded is used where it is, one that is not loads on the CPU while another holds the GPU. "
             "Ollama only; cloud providers need nothing, LM Studio and llama.cpp cannot.",
    )


def _image_outputs() -> tuple[str, ...]:
    """The ways of writing images the output path allows; all of them until it tells the format."""
    to_format = infer_output_format(st.session_state.output)
    return OUTPUT_FORMATS[to_format].image_outputs if to_format else IMAGE_OUTPUT_CHOICES[1:]


def _clipboard() -> tuple[TextSource | None, str]:
    """The clipboard read as the chosen format says, and '' or why it cannot be converted.

    It is read on every run, so the note under it and Convert see what is on it now.
    """
    chosen = st.session_state.get("clipboard_format", "auto")
    try:
        return read_clipboard(None if chosen == "auto" else chosen), ""
    except (ClipboardError, ValueError) as exc:
        return None, str(exc)


def _clipboard_note(clip: TextSource) -> str:
    """What the clipboard holds: its format, the page it comes from, its size."""
    origin = f" from {clip.url}" if clip.url else ""
    return f"Clipboard: {CLIPBOARD_FORMAT_LABELS[clip.from_format]}{origin}, {len(clip.text):,} characters."


def _images_note(options: ConvertOptions, from_format: str | None) -> str:
    """What the image options come to for this source and output; empty until both formats are known."""
    to_format = infer_output_format(st.session_state.output)
    if from_format is None or to_format is None:
        return ""
    try:
        plan = resolve_images(options, from_format, to_format)
    except ValueError as exc:
        return f"⚠️ {exc}"
    written = IMAGE_OUTPUT_LABELS[plan.output].lower() if plan.output else "this format holds none"
    return f"For these paths: {IMAGE_HANDLING_LABELS[plan.handling].lower()}; images: {written}."


def _selected_config() -> AppConfig:
    """config.json with the provider, models and context size chosen in the sidebar."""
    config = load_config()
    if AI_AVAILABLE:
        chosen = {key: st.session_state[key] for key in ("provider", *MODEL_KEYS)}
        chosen["spare_gpu"] = st.session_state.spare_gpu and _spares_gpu(chosen["provider"])
        config.ai = dataclasses.replace(config.ai, **chosen)
        block = config.providers.setdefault(config.ai.provider, {})
        block["context_size"] = st.session_state.context_size
    return config


st.set_page_config(page_title="TextConverter", page_icon="📝", layout="wide")
st.title("📝 TextConverter: Document Conversion")
st.caption("Convert between PDF, HTML, Markdown, LaTeX and JSON, and to PDF, with optional AI features.")
_init_state()
from_clipboard = st.session_state.source_kind == "clipboard"
clip, clip_problem = _clipboard() if from_clipboard else (None, "")
source_format = (clip.from_format if clip else None) if from_clipboard else infer_input_format(st.session_state.source)

with st.sidebar:
    st.header("⚙️ Options")
    template = st.selectbox("Template", TEMPLATE_CHOICES,
                            help="HTML output only; PDF output always uses the light theme.")
    pdf_mode = st.selectbox(
        "PDF input", PDF_MODES,
        format_func={"text": "Text layer", "raster": "Raster pages + AI transcription"}.get,
        help="Raster renders every page and transcribes it with the AI models below (for scans).",
    )
    image_handling = st.selectbox(
        "Image handling", IMAGE_HANDLING_CHOICES if AI_AVAILABLE else NO_AI_HANDLING,
        format_func=IMAGE_HANDLING_LABELS.get,
        help="What becomes of the images in the document. Automatic depends on the source and the output.",
    )
    image_outputs = _image_outputs()
    image_output = st.selectbox(
        "Image output", IMAGE_OUTPUT_CHOICES, format_func=IMAGE_OUTPUT_LABELS.get, disabled=len(image_outputs) < 2,
        help="How the images left in the document are written. Some formats offer one way only.",
    )
    if len(image_outputs) < 2:
        image_output = "auto"
    images_note = _images_note(ConvertOptions(image_handling=image_handling, pdf_mode=pdf_mode), source_format)
    if images_note:
        st.caption(images_note)
    code_parsing = st.checkbox("Enable code detection", help="Markdown, plain text, Word and PowerPoint sources, and PDF sources in text mode.")
    extract_html = st.checkbox("Clean HTML & extract main content")
    site_cleanup = st.checkbox("Site-specific cleanup (e.g. Wikipedia)", value=load_config().html.site_cleanup,
                               disabled=not extract_html)
    discard_links = st.checkbox("Discard links (keep text)")
    st.divider()

    st.header("🤖 AI models")
    if not AI_AVAILABLE:
        st.caption("AI features need the 'unified_ai_client' package (see requirements_prod.txt).")
    else:
        st.caption("Used by the image handling modes that analyze images, image inputs, raster PDF input, and LaTeX output.")
        provider = _provider_picker()
        _model_picker("Classification model", "classification_model", provider)
        _model_picker("Description model", "description_model", provider)
        _model_picker("OCR model", "ocr_model", provider, optional=True)
        _model_picker("Region model", "region_model", provider, optional=True)
        _context_size_picker()
        _spare_gpu_picker(provider)
        col_refresh, col_save = st.columns(2)
        with col_refresh:
            if st.button("🔄 Refresh", use_container_width=True, help="Reload providers and models"):
                _available_providers.clear()
                _available_models.clear()
                st.rerun()
        with col_save:
            if st.button("💾 Save as default", use_container_width=True,
                         help="Write these choices to config.json in the working directory"):
                try:
                    st.success(f"Saved to {_selected_config().save()}")
                except OSError as exc:
                    st.error(f"Save failed: {exc}")

st.radio("Source", tuple(SOURCE_KIND_LABELS), key="source_kind", format_func=SOURCE_KIND_LABELS.get,
         horizontal=True, help="Clipboard: copy a page in the browser (Ctrl+A, Ctrl+C), or any text.")
col1, col2 = st.columns(2)
with col1:
    if from_clipboard:
        st.selectbox("Clipboard content", tuple(CLIPBOARD_FORMAT_LABELS), key="clipboard_format",
                     format_func=CLIPBOARD_FORMAT_LABELS.get, persist_state="page",
                     help="A format reads the clipboard's plain text in it, such as Markdown copied from a web page.")
        st.caption(f"⚠️ {clip_problem}" if clip_problem else _clipboard_note(clip))
        source = clip
    else:
        source = _path_field("Source file path or URL", "source",
                             "DocsInput/document.pdf or https://example.com", INPUT_FILETYPES, save=False)
with col2:
    output = _path_field("Output file path", "output",
                         "DocsOutput/document.md", OUTPUT_FILETYPES, save=True)

if st.button("Convert", type="primary", use_container_width=True):
    if from_clipboard and not clip:
        st.error(clip_problem)
    elif not source or not output:
        st.error("Source and output paths are required.")
    else:
        with st.spinner("Converting..."):
            try:
                options = ConvertOptions(
                    template=template,
                    image_handling=image_handling,
                    image_output=image_output,
                    code_parsing=code_parsing,
                    extract_html=extract_html,
                    discard_links=discard_links,
                    site_cleanup=site_cleanup,
                    pdf_mode=pdf_mode,
                )
                written = save_to_file(source, output, options, config=_selected_config())
                st.success("Saved to: " + ", ".join(f"`{path}`" for path in written))
            except Exception as exc:
                st.error(f"Error: {exc}")
