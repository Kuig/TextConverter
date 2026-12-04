from __future__ import annotations
from pathlib import Path
import argparse
import subprocess
import sys

from textconverter.api import save_to_file
from textconverter.clipboard import read_clipboard
from textconverter.formats import IMAGE_HANDLING_CHOICES, IMAGE_OUTPUT_CHOICES, INPUT_FORMATS, PDF_MODES, TEMPLATES
from textconverter.options import ConvertOptions, TextSource
from textconverter import logger
from textconverter.logger import log_action, log_success, log_error


def cmd_convert(args: argparse.Namespace) -> None:
    """Handle the convert subcommand.

    Args:
        args: Parsed argument namespace.
    """
    try:
        written = save_to_file(
            _source(args),
            args.output,
            ConvertOptions(
                template=args.template,
                image_handling=args.image_handling,
                image_output=args.image_output,
                code_parsing=args.code_parsing,
                extract_html=args.extract_html,
                discard_links=args.discard_links,
                site_cleanup=args.site_cleanup,
                pdf_mode=args.pdf_mode,
                spare_gpu=args.spare_gpu,
            ),
            from_format=args.from_format,
        )
        log_success(f"Saved to {', '.join(written)}")
    except Exception as exc:
        log_error(f"Error: {exc}")
        sys.exit(1)


def _source(args: argparse.Namespace) -> str | TextSource:
    """The source of ``convert``: the path or URL given, or the clipboard with ``--clipboard``.

    Raises:
        ValueError: If both a source and ``--clipboard`` are given, or neither.
        ClipboardError: If the clipboard cannot be read or holds no text.
    """
    if args.clipboard == bool(args.source):
        raise ValueError("Give a source file or URL, or --clipboard, not both.")
    if not args.clipboard:
        return args.source
    source = read_clipboard(args.from_format)
    origin = f" from {source.url}" if source.url else ""
    log_action(f"Reading the clipboard: {len(source.text):,} characters of {source.from_format}{origin}")
    return source


def cmd_mcp(args: argparse.Namespace) -> None:
    """Handle the mcp subcommand: start the MCP server on stdio.

    Args:
        args: Parsed argument namespace (unused).
    """
    try:
        from mcp.server.mcpserver import MCPServer
    except ImportError:
        log_error("'mcp' 2.x is not installed. Run: pip install \"mcp>=2.3,<3\"")
        sys.exit(1)
    # In stdio transport, stdout carries the JSON-RPC framing. Route all log
    # output to stderr before the server starts serving so business-logic
    # messages during a tool call cannot corrupt the protocol stream.
    logger.set_backend("mcp")
    from textconverter.mcp_tools import register_tools
    mcp = MCPServer("TextConverter")
    register_tools(mcp)
    mcp.run()


def cmd_gui(args: argparse.Namespace) -> None:
    """Handle the gui subcommand: launch the Streamlit web interface.

    Args:
        args: Parsed argument namespace; ``args.source``, when given, starts as the source path.
    """
    command = [sys.executable, "-m", "streamlit", "run", str(Path(__file__).parent / "gui" / "app.py")]
    if args.source:
        # Streamlit hands what follows "--" to the script as its sys.argv.
        command += ["--", "--source", str(Path(args.source).resolve())]
    subprocess.run(command)


def build_parser() -> argparse.ArgumentParser:
    """Build and return the top-level argument parser with subcommands.

    Returns:
        Configured argparse.ArgumentParser instance.
    """
    parser = argparse.ArgumentParser(
        prog="textconverter",
        description="TextConverter: multi-format document conversion tool.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    p_convert = subparsers.add_parser("convert", help="Convert and save a document.")
    p_convert.add_argument("source", nargs="?",
                           help="Source file path or remote URL (e.g., http:// or https://); omitted with --clipboard.")
    p_convert.add_argument("output", help="Output file path (format inferred from extension).")
    p_convert.add_argument(
        "--clipboard",
        action="store_true",
        help="Convert the clipboard (Windows): the HTML a browser copied, else the plain text; "
             "with --from, the plain text in that format.",
    )
    p_convert.add_argument(
        "--from",
        dest="from_format",
        choices=list(INPUT_FORMATS),
        help="Source format, when the extension (or, for a URL, the Content-Type) does not tell it.",
    )
    p_convert.add_argument("--template", default="plain", choices=TEMPLATES, help="HTML template (default: plain).")
    p_convert.add_argument(
        "--image-handling",
        default="auto",
        choices=IMAGE_HANDLING_CHOICES,
        help="What happens to the images in the document.",
    )
    p_convert.add_argument(
        "--image-output",
        default="auto",
        choices=IMAGE_OUTPUT_CHOICES,
        help="How the images left in the document are written.",
    )
    p_convert.add_argument(
        "--pdf-mode",
        default="text",
        choices=PDF_MODES,
        help="How to read PDF input: its text layer, or every page rendered and transcribed by AI.",
    )
    p_convert.add_argument(
        "--code-parsing",
        action="store_true",
        help="Fence code blocks found by heuristic detection (Markdown, plain text, Word and PowerPoint sources, "
             "PDF sources in text mode).",
    )
    p_convert.add_argument("--extract-html", action="store_true", help="Filter noise and extract main content from HTML.")
    p_convert.add_argument(
        "--site-cleanup",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Site-specific HTML cleanup (e.g. Wikipedia) with --extract-html (default: html.site_cleanup in config.json).",
    )
    p_convert.add_argument("--discard-links", action="store_true", help="Replace every hyperlink with its visible text.")
    p_convert.add_argument(
        "--spare-gpu",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Leave the GPU to the models already on it, such as a model calling TextConverter "
             "(default: ai.spare_gpu in config.json).",
    )
    p_convert.set_defaults(func=cmd_convert)

    p_mcp = subparsers.add_parser("mcp", help="Start the MCP server on stdio.")
    p_mcp.set_defaults(func=cmd_mcp)

    p_gui = subparsers.add_parser("gui", help="Launch Streamlit web interface.")
    p_gui.add_argument("source", nargs="?", help="File to set as the source.")
    p_gui.set_defaults(func=cmd_gui)

    return parser


def main() -> None:
    """Main entry point for the TextConverter CLI."""
    try:
        from unified_ai_client import silence_sdks
        silence_sdks()
    except ImportError:
        pass
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
