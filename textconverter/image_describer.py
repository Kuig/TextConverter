from __future__ import annotations
import hashlib
import json
import os
import tempfile
from textconverter.logger import log_action, log_info, log_success, log_warning
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from PIL import Image as PilImage
from .ast import BoxFrame, Document, Heading, Image, Node, Paragraph, Text, inner_frame, walk
from .config import AppConfig
from .images import Expansion, expand_images, resolve_local
from .parsers.transcription_parser import normalize_transcription, transcription_nodes
from .regions import (
    Block, contact_sheet, crop_image, draw_overlay, find_blocks, needs_labels, parse_labels, plan_crops,
    plan_regions,
)
from .renderers._common import plain_text, summary_text

# Categories of a whole page, which may hold more than text and so can split into regions.
PAGE_CATEGORIES = ("text", "document_scan")
# The labels the default ``region_prompt`` offers; a region's label is its category.
REGION_LABELS = ("text", "table", "formula", "photo_drawing_or_comic", "diagram", "chart", "map", "logo_or_icon")
# Margin around a transcribed crop, of the image's side: blocks are cut tight to the ink, and
# what lies next to them is blanked. A figure gets none: the model reads a neighbour into it.
_REGION_PADDING = 0.01
# Where a page of a source made of pages lies: all of the page.
_WHOLE_PAGE = BoxFrame(x=0, y=0, w=100, h=100)
# The first line of a page's text, cut to this length, stands for its title.
_PAGE_TITLE_LENGTH = 120
# Vector formats: Pillow reads their header, but no model reads the file.
_VECTOR_FORMATS = ("EMF", "WMF")
# Failed calls in a row after which a phase stops: past this the provider is down, not the image.
_MAX_FAILURES = 3

# Writes a crop's PNG bytes where the output keeps its images; returns the ``src`` for the Image.
SaveCrop = Callable[[bytes], str]

_FALLBACK_PROMPT = "Describe the image in detail."
_CONTEXT_INTRO = (
    "The image comes from a document. This text from around it is there only to help you name what "
    "you see. Describe only what is visible, and never quote or mention this text, the document or "
    "any context:"
)
_MISSING_CLIENT = (
    "The 'unified_ai_client' package is required for AI-based image description. "
    "Please install it first (e.g. via requirements_prod.txt)."
)


@dataclass(frozen=True)
class Treatment:
    """What an ``image_handling`` value makes of an image once it has been analyzed.

    Each attribute is ``"image"``, ``"text"`` or ``"both"``: what stays of the
    image, its transcription or description, or both. A text image is one whose
    category is in ``ai.ocr_prompts``; the others are figures.
    """
    text_image: str
    figure: str

    def of(self, category: str | None, config: AppConfig) -> str:
        """What stays of an image of ``category``."""
        return self.text_image if category in config.ai.ocr_prompts else self.figure


TREATMENTS = {
    "split": Treatment("image", "image"),
    "transcribe": Treatment("text", "image"),
    "describe": Treatment("text", "both"),
    "replace": Treatment("text", "text"),
    "append": Treatment("both", "both"),
}


def ai_client_available() -> bool:
    """True if the optional ``unified_ai_client`` package can be imported."""
    try:
        import unified_ai_client  # noqa: F401
    except ImportError:
        return False
    return True


def init_ai(config: AppConfig) -> None:
    """Register the provider connection settings, once per run.

    ``context_size`` is left out: it is passed to ``preload_model()`` instead,
    because Ollama allocates the context window at load time and a later
    mismatch forces a reload. A setup failure is logged, not raised: the calls
    that follow report the error per image.

    Args:
        config: The application configuration.
    """
    from unified_ai_client import configure_provider, silence_sdks

    silence_sdks()
    settings = dict(config.provider_settings())
    settings.pop("context_size", None)
    if not settings:
        return
    try:
        configure_provider(config.ai.provider, **settings)
    except Exception as exc:
        log_warning(f"AI provider setup failed: {exc}")


def _preload(model: str, config: AppConfig) -> None:
    """Load a model before its phase; a failure is logged and left to the calls.

    Raises:
        UnsupportedOperationError: If the provider cannot honour
            ``ai.spare_gpu``: no call that follows could either.
    """
    from unified_ai_client import UnsupportedOperationError, preload_model

    context_size = config.provider_settings().get("context_size")
    try:
        preload_model(config.ai.provider, model, context_size=context_size, spare_gpu=config.ai.spare_gpu)
    except UnsupportedOperationError:
        raise
    except Exception as exc:
        log_warning(f"Could not preload {model}: {exc}")


@dataclass
class Split:
    """A page split into regions.

    Attributes:
        regions: One Image per crop, in reading order; each has its category,
            and its result once the description and OCR phases have run.
        blocks: The labelled blocks the regions were planned from.
        boxes: Where each region lies in the page, in the order of ``regions``.
    """
    regions: list[Image]
    blocks: list[Block]
    boxes: list[Block] = field(default_factory=list)


def _ask(
    model: str,
    prompt: str,
    img_path: str,
    config: AppConfig,
    *,
    temperature: float | None = None,
    format_json: bool = False,
    max_tokens: int | None = None,
    thinking: bool | str = "default",
) -> str | None:
    """Make one AI call on one image.

    Returns:
        The stripped answer, or None if the call failed (the failure is logged).
    """
    from unified_ai_client import call_ai

    try:
        response = call_ai(
            provider=config.ai.provider,
            model=model,
            prompt=prompt,
            file_path=img_path,
            temperature=temperature,
            format_json=format_json,
            max_tokens=max_tokens,
            thinking=thinking,
            spare_gpu=config.ai.spare_gpu,
        )
    except Exception as exc:
        log_warning(f"AI call failed for {img_path}, skipping: {exc}")
        return None
    if not getattr(response, "text", None):
        log_warning(f"Empty AI answer for {img_path}, skipping.")
        return None
    return response.text.strip()


class _NoAnswer(Exception):
    """A model call failed; ``_ask`` has reported why."""


def _classify(img_path: str, config: AppConfig) -> str:
    """Return the image category, or ``"default"`` when the answer is not a known one.

    Raises:
        _NoAnswer: If the call failed.
    """
    ai = config.ai
    answer = _ask(
        ai.classification_model,
        ai.classification_prompt,
        img_path,
        config,
        temperature=ai.classification_temperature,
        format_json=True,
        thinking=False,
    )
    if answer is None:
        raise _NoAnswer
    try:
        category = json.loads(answer).get("category")
    except (TypeError, ValueError, AttributeError):
        return "default"
    return category if category in ai.prompts or category in ai.ocr_prompts else "default"


def _description_thinking(config: AppConfig) -> bool | str:
    """The ``thinking`` argument of a description call: the model's default, or off."""
    return "default" if config.ai.description_thinking else False


def _description_prompt(img: Image, config: AppConfig, context: str = "") -> str:
    """Category prompt for the description model, plus any text extracted from a vector image and any context."""
    ai = config.ai
    prompt = ai.prompts.get(img.category, ai.prompts.get("default", _FALLBACK_PROMPT))
    if img.extracted_text and ai.provide_extracted_text_to_describer:
        prompt += (
            f"\n\nThis image was originally vector-based and contained the following "
            f"extracted text:\n{img.extracted_text}"
        )
    if context:
        prompt += f"\n\n{_CONTEXT_INTRO}\n{context}"
    return prompt


def _context_text(title: str, section: str, before: str, after: str) -> str:
    """The lines of context that have something to say, each on one line; empty when none has."""
    parts = (("Title", title), ("Section", section), ("Text before", before), ("Text after", after))
    lines = ((name, " ".join(text.split())) for name, text in parts)
    return "\n".join(f"{name}: {text}" for name, text in lines if text)


def _document_contexts(doc: Document, chars: int) -> dict[int, str]:
    """The context of each image of a document, by ``id`` of its Image.

    A caption follows its image in ``walk``, so it opens the text after it.
    ``Image.alt`` stays out: it is often just a file name.

    Args:
        doc: The document.
        chars: Characters of text to take on each side of an image; 0 gives no context.
    """
    if not chars:
        return {}
    pieces: list[str] = []
    length = 0
    section = ""
    places: list[tuple[Image, int, str]] = []
    for node in (found for child in doc.children for found in walk(child)):
        if isinstance(node, Image):
            places.append((node, length, section))
            continue
        if isinstance(node, Heading):
            section = plain_text(node.children)
        pieces.append(node.content if isinstance(node, Text) else " ")
        length += len(pieces[-1])
    body = "".join(pieces)
    title = summary_text(doc.title)
    return {id(img): _context_text(title, heading, body[max(0, at - chars):at], body[at:at + chars])
            for img, at, heading in places}


def _plan_split(img: Image, img_path: str, blocks: list[Block], tmp_dir: str, config: AppConfig) -> Split | None:
    """Label the blocks of a page and cut it into crops; None leaves the page whole.

    A contact sheet goes to ``ai.region_model`` with thinking off: on a task
    this plain, it costs minutes and can use up the token limit before any
    answer. Anything that goes wrong here leaves the image as it would be with
    no regions at all.

    Raises:
        _NoAnswer: If the call failed.
    """
    ai = config.ai
    try:
        sheet_path = os.path.join(tmp_dir, f"sheet_{id(img)}.png")
        with open(sheet_path, "wb") as f:
            f.write(contact_sheet(img_path, blocks))
        answer = _ask(ai.region_model, ai.region_prompt.replace("{count}", str(len(blocks))), sheet_path, config,
                      temperature=0.0, format_json=True, max_tokens=ai.region_max_tokens, thinking=False)
        if answer is None:
            raise _NoAnswer
        labels = parse_labels(answer, len(blocks), REGION_LABELS)
        if labels is None:
            log_warning(f"Unusable region labels for {img_path}, keeping the page whole.")
            return None
        planned = plan_regions(blocks, labels)
        regions, boxes = [], []
        for number, crop in enumerate(plan_crops(planned, ai.ocr_prompts)):
            path = os.path.join(tmp_dir, f"region_{id(img)}_{number}.png")
            padding = _REGION_PADDING if crop.box.label in ai.ocr_prompts else 0
            with open(path, "wb") as f:
                f.write(crop_image(img_path, crop, padding))
            regions.append(Image(src=path, alt=img.alt, category=crop.box.label))
            boxes.append(crop.box)
    except (OSError, ValueError) as exc:
        log_warning(f"Could not split {img_path} into regions, keeping the page whole: {exc}")
        return None
    return Split(regions, planned, boxes) if regions else None


def _region_contexts(split: Split, chars: int) -> dict[int, str]:
    """The context of the regions of a transcribed page, by ``id`` of their Image.

    Only text regions count: two figures in a row see the same text, not each
    other's descriptions, and a transcription that failed adds nothing.
    """
    texts = [region.description if region.category == "text" and region.description else ""
             for region in split.regions]
    title = next((text.strip().splitlines()[0] for text in texts if text.strip()), "")[:_PAGE_TITLE_LENGTH]
    return {id(region): _context_text(title, "", "\n".join(filter(None, texts[:number]))[-chars:],
                                      "\n".join(filter(None, texts[number + 1:]))[:chars])
            for number, region in enumerate(split.regions)}


def _worth_reading(path: str, min_pixels: int) -> bool:
    """False for an image no model should see: too small to hold anything, or in a form none reads."""
    try:
        with PilImage.open(path) as image:
            return image.format not in _VECTOR_FORMATS and image.width * image.height >= min_pixels
    except (OSError, ValueError, PilImage.DecompressionBombError):
        return False


def _digest(path: str) -> str:
    """What identifies the content of a file."""
    with open(path, "rb") as f:
        return hashlib.sha1(f.read()).hexdigest()


def _page_blocks(jobs: list[tuple[Image, str]], config: AppConfig) -> dict[int, list[Block]]:
    """The blocks of each page worth labelling, by ``id`` of its Image: no model is involved yet."""
    blocks_by_image = {}
    for img, img_path in jobs:
        if not config.ai.region_model or img.category not in PAGE_CATEGORIES:
            continue
        try:
            blocks = find_blocks(img_path)
        except (OSError, ValueError) as exc:
            log_warning(f"Could not read {img_path} to look for regions: {exc}")
            continue
        if len(blocks) > 1 and needs_labels(blocks):
            blocks_by_image[id(img)] = blocks
    return blocks_by_image


def _keep_crops(splits: dict[int, Split], treatment: Treatment, config: AppConfig, save_crop: SaveCrop) -> None:
    """Store the crops the document keeps: the treatment's, and what could not be read.

    Called while the temporary folder exists; a crop that is not stored loses its ``src``.
    """
    for split in splits.values():
        for region in split.regions:
            if treatment.of(region.category, config) == "text" and region.description:
                region.src = ""
                continue
            with open(region.src, "rb") as f:
                region.src = save_crop(f.read())


def _region_nodes(split: Split, page: BoxFrame | None) -> list[Node]:
    """The regions of a split page as Image nodes, in reading order, framed within ``page`` when it is known."""
    boxes = split.boxes if len(split.boxes) == len(split.regions) else [None] * len(split.regions)
    return [Paragraph(children=[replace(region, frame=inner_frame(page, box.x0, box.y0, box.x1, box.y1)
                                        if page is not None and box is not None else None)])
            for region, box in zip(split.regions, boxes)]


def _page_frame(img: Image, page_source: bool) -> BoxFrame | None:
    """Where a split page lies: its own frame when that tells a size, all of the page when the source is pages."""
    if img.frame is not None and img.frame.w and img.frame.h:
        return img.frame
    return _WHOLE_PAGE if page_source else None


def describe_images(
    images: list[Image],
    base_dir: str,
    *,
    config: AppConfig,
    treatment: Treatment,
    save_crop: SaveCrop,
    contexts: dict[int, str] | None = None,
    screen: bool = True,
) -> dict[int, Split]:
    """Classify, describe and transcribe images in phases, one model per phase.

    Every image is classified first; then pages holding more than text are
    split into regions; then the description model describes the images
    outside ``ai.ocr_prompts``; finally the OCR model (or, without one, the
    description model) transcribes the rest. ``treatment`` leaves out the
    phases whose result would not be used. With split pages and
    ``ai.description_context`` the last two phases swap, so that a figure's
    description can use the text around it. The calls are grouped by model, so
    models swap between phases and never image by image. Sets ``category`` and
    ``description`` on each Image in place; a missing file gets category
    ``"error"`` and a failed call leaves ``description`` unset. A phase stops
    after ``_MAX_FAILURES`` failed calls in a row, and after a stopped
    classification nothing runs. Images with the same content, in one file or
    in several, are processed once, and the result is given to all of them,
    so they share the context of the first.
    The regions of a split page take its place in the later phases, so the
    page itself gets no ``description``.

    Args:
        images: Image nodes to process.
        base_dir: Directory that relative image paths resolve against.
        config: The application configuration.
        treatment: What is kept of each image.
        save_crop: Stores the crops the document keeps.
        contexts: Text for the description of an image, by ``id`` of its node.
        screen: Leave out the images too small to matter or that no model reads.

    Returns:
        The split pages, by ``id`` of their Image node.
    """
    jobs: list[tuple[Image, str]] = []
    first: dict[str, Image] = {}  # content -> the image processed for it
    copies: dict[int, list[Image]] = {}  # id of an image processed -> the others with its content
    left_out = 0
    for img in images:
        img_path = resolve_local(img.src, base_dir)
        if img_path is None:
            img.category = "error"
            log_warning(f"Not a local image file, skipping description: {img.src[:80]}")
        elif not os.path.exists(img_path):
            img.category = "error"
            log_warning(f"Image file not found, skipping description: {img_path}")
        elif screen and not _worth_reading(img_path, config.ai.min_image_pixels):
            left_out += 1
        else:
            digest = _digest(img_path)
            if digest in first:
                copies[id(first[digest])].append(img)
            else:
                first[digest] = img
                copies[id(img)] = []
                jobs.append((img, img_path))
    if left_out:
        log_info(f"{left_out} image(s) left out of the analysis: too small, or in a form no model reads.")
    if not jobs:
        return {}
    splits: dict[int, Split] = {}
    with tempfile.TemporaryDirectory(prefix="textconverter_regions_") as tmp_dir:
        try:
            _run_phases(jobs, config, treatment, tmp_dir, splits, dict(contexts or {}))
            _keep_crops(splits, treatment, config, save_crop)
        finally:
            for img, _ in jobs:
                for copy in copies[id(img)]:
                    copy.category, copy.description = img.category, img.description
                    if id(img) in splits:
                        splits[id(copy)] = splits[id(img)]
    return splits


def _run_phases(
    jobs: list[tuple[Image, str]],
    config: AppConfig,
    treatment: Treatment,
    tmp_dir: str,
    splits: dict[int, Split],
    contexts: dict[int, str],
) -> None:
    """The phases of ``describe_images`` on ``(image, file)`` jobs of distinct files.

    ``splits`` is filled in, and ``contexts`` gets the context of the regions.
    """
    ai = config.ai

    init_ai(config)
    current_model = ""

    def run_phase(verb: str, model: str, phase_jobs: list[tuple[Image, str]],
                  ask: Callable[[Image, str], None]) -> bool:
        """Load ``model`` unless it is the one in use, then run ``ask`` on each job with a progress line.

        A model coming back after another is loaded again here: left to the
        call, it would not get ``context_size`` (see ``init_ai``).

        Returns:
            False if the phase stopped because too many calls failed in a row.
        """
        nonlocal current_model
        if not phase_jobs:
            return True
        if model != current_model:
            _preload(model, config)
            current_model = model
        failures = 0
        for i, (img, img_path) in enumerate(phase_jobs, 1):
            log_action(f"[{i}/{len(phase_jobs)}] {verb}: {img.src}")
            try:
                ask(img, img_path)
                failures = 0
            except _NoAnswer:
                failures += 1
            if failures == _MAX_FAILURES and i < len(phase_jobs):
                log_warning(f"{verb} stopped: {failures} calls in a row failed, "
                            f"{len(phase_jobs) - i} image(s) left as they are.")
                return False
        return True

    def classify(img: Image, img_path: str) -> None:
        img.category = "default"  # what a failed call leaves
        img.category = _classify(img_path, config)
        log_action(f"Classified as: {img.category}")

    if not run_phase("Classifying", ai.classification_model, jobs, classify):
        return

    page_blocks = _page_blocks(jobs, config)

    def split(img: Image, img_path: str) -> None:
        result = _plan_split(img, img_path, page_blocks[id(img)], tmp_dir, config)
        if result is not None:
            splits[id(img)] = result
            log_action(f"Split into {len(result.regions)} regions")

    run_phase("Looking for regions", ai.region_model, [job for job in jobs if id(job[0]) in page_blocks], split)

    active = [job for job in jobs if id(job[0]) not in splits]
    active.extend((region, region.src) for page in splits.values() for region in page.regions)

    to_describe = [job for job in active if job[0].category not in ai.ocr_prompts and treatment.figure != "image"]
    to_transcribe = [job for job in active if job[0].category in ai.ocr_prompts and treatment.text_image != "image"]

    def describe(img: Image, img_path: str) -> None:
        prompt = _description_prompt(img, config, contexts.get(id(img), ""))
        img.description = _ask(ai.description_model, prompt, img_path, config,
                               max_tokens=ai.description_max_tokens, thinking=_description_thinking(config))
        if img.description is None:
            raise _NoAnswer

    def transcribe(img: Image, img_path: str) -> None:
        if ai.ocr_model:
            text = _ask(ai.ocr_model, ai.ocr_prompts[img.category], img_path, config,
                        temperature=ai.ocr_temperature, max_tokens=ai.ocr_max_tokens)
        else:
            text = _ask(ai.description_model, _description_prompt(img, config), img_path, config,
                        max_tokens=ai.ocr_max_tokens, thinking=_description_thinking(config))
        if text is None:
            raise _NoAnswer
        img.description = normalize_transcription(text)

    text_first = bool(splits and ai.description_context)
    if text_first:
        run_phase("Transcribing", ai.ocr_model or ai.description_model, to_transcribe, transcribe)
        for page in splits.values():
            contexts.update(_region_contexts(page, ai.description_context))
    run_phase("Describing", ai.description_model, to_describe, describe)
    if not text_first:
        run_phase("Transcribing", ai.ocr_model or ai.description_model, to_transcribe, transcribe)
    wanted = [*to_describe, *to_transcribe]
    log_info(f"{sum(1 for img, _ in wanted if img.description)} of {len(wanted)} images read.")


def _apply_treatment(node: Node, treatment: Treatment, config: AppConfig) -> None:
    """Make each analyzed image what ``treatment`` says, in place.

    What stays as text replaces the image as AST nodes: a formula becomes an
    Equation, a table a Table, and so on (see ``transcription_nodes``), and an
    image alone in its paragraph replaces the whole paragraph. An image that
    keeps both stays with its ``description``, which becomes nodes just before
    rendering. An image with no text stays as it is.
    """
    def blocks(img: Image) -> Expansion | None:
        if not img.description:
            return None
        kept = treatment.of(img.category, config)
        if kept == "image":
            img.description = None
        return Expansion(transcription_nodes(img.description, img.category)) if kept == "text" else None

    expand_images(node, blocks)


def process_images(
    doc: Document,
    base_dir: str,
    *,
    config: AppConfig,
    handling: str,
    save_crop: SaveCrop,
    required: bool = True,
    overlay_path: str | None = None,
    page_source: bool = False,
) -> None:
    """Analyze the Image nodes of a document AST and treat them as ``handling`` says, in place.

    An image that has a ``description`` already (a document written with one,
    read back) is not analyzed again. A page split into regions is replaced by
    them, in reading order; where blocks cannot go (a link, a table cell, a
    heading) the image stays and they follow.

    Args:
        doc: Root AST document node.
        base_dir: Base directory for resolving relative image paths.
        config: Application configuration.
        handling: A key of ``TREATMENTS``.
        save_crop: Stores the crops the document keeps.
        required: Without ``unified_ai_client``, raise ImportError; when False,
            keep the images with a warning.
        overlay_path: Where to save the first image with what was found in it.
        page_source: The images are the source itself (pages of a raster
            PDF, an image file): none is left out as too small or unreadable,
            and the regions of a split page are framed as parts of a page.

    Raises:
        ImportError: If ``required`` and ``unified_ai_client`` is not installed.
        ValueError: If ``handling`` is ``"split"`` and no ``ai.region_model`` is set.
    """
    if handling == "split" and not config.ai.region_model:
        raise ValueError("image_handling 'split' needs ai.region_model in config.json.")
    treatment = TREATMENTS[handling]
    images = [node for node in walk(doc) if isinstance(node, Image) and not node.description]
    splits: dict[int, Split] = {}
    if images and not ai_client_available():
        if required:
            raise ImportError(_MISSING_CLIENT)
        log_warning("unified_ai_client is not installed: the images are not analyzed.")
    elif images:
        ai = config.ai
        log_info(
            f"Starting description of {len(images)} images via {ai.provider} "
            f"(Class: {ai.classification_model}, Desc: {ai.description_model}, "
            f"OCR: {ai.ocr_model or ai.description_model})..."
        )
        splits = describe_images(images, base_dir, config=config, treatment=treatment, save_crop=save_crop,
                                 contexts=_document_contexts(doc, ai.description_context), screen=not page_source)
        if overlay_path:
            _write_overlay(images[0], resolve_local(images[0].src, base_dir), splits.get(id(images[0])), overlay_path)
        log_success("Image description completed.")

    def regions(img: Image) -> Expansion | None:
        if id(img) not in splits:
            return None
        return Expansion(_region_nodes(splits[id(img)], _page_frame(img, page_source)),
                         inline=[replace(img, description=None)])

    if splits:
        expand_images(doc, regions)
    _apply_treatment(doc, treatment, config)


def _write_overlay(img: Image, img_path: str, split: Split | None, overlay_path: str) -> None:
    """Save the image with what was found in it, or one box with its category; a failure is only reported."""
    if img.category in (None, "error"):
        return
    blocks = split.blocks if split else [Block(0.0, 0.0, 1.0, 1.0, label=img.category)]
    try:
        draw_overlay(img_path, blocks, overlay_path)
    except (OSError, ValueError) as exc:
        log_warning(f"Could not write the region overlay {overlay_path}: {exc}")
