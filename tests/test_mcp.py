"""The MCP tools, called in-process through MCPServer.

Usage: python -m unittest discover -s tests -p "test_mcp.py"
"""
from __future__ import annotations

import asyncio
import tempfile
from pathlib import Path

from _support import BaseConverterTest, setUpModule, tearDownModule, INPUT_DIR


class TestMcpTools(BaseConverterTest):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        from mcp.server.mcpserver import MCPServer
        from textconverter.mcp_tools import register_tools
        cls.server = MCPServer("TextConverter")
        register_tools(cls.server)

    def _call(self, name: str, **arguments) -> str:
        result = asyncio.run(self.server.call_tool(name, arguments))
        return result.content[0].text

    def test_image_options_reach_the_conversion(self):
        text = self._call("textconverter_convert_text", text="![x](data:image/png;base64,AAAA)\n",
                          from_format="markdown", to_format="html", image_handling="keep", image_output="embed")
        self.assertIn("data:image/png;base64,AAAA", text)

    def test_a_bad_image_output_is_a_tool_error(self):
        from mcp.server.mcpserver.exceptions import ToolError
        with self.assertRaisesRegex(ToolError, "image_output"):
            self._call("textconverter_convert_text", text="x", from_format="markdown", to_format="html",
                       image_output="copy")

    def test_spare_gpu_reaches_the_options_of_every_tool(self):
        from unittest.mock import patch
        from mcp.server.mcpserver import MCPServer
        from textconverter.mcp_tools import register_tools
        calls = {"textconverter_convert_text": ("convert_text", dict(text="x", from_format="markdown",
                                                                     to_format="html")),
                 "textconverter_convert_file": ("convert", dict(source="in.md", to_format="html")),
                 "textconverter_save_file": ("save_to_file", dict(source="in.md", output_path="out.html"))}
        for tool, (function, arguments) in calls.items():
            for value in (True, False, None):
                with self.subTest(tool=tool, spare_gpu=value),                         patch(f"textconverter.api.{function}",
                              return_value=["out.html"] if function == "save_to_file" else "<p>x</p>") as target:
                    server = MCPServer("TextConverter")
                    register_tools(server)
                    extra = {} if value is None else {"spare_gpu": value}
                    asyncio.run(server.call_tool(tool, {**arguments, **extra}))
                    self.assertIs(target.call_args.args[-1 if function == "convert_text" else 2].spare_gpu, value)

    def test_tool_names(self):
        tools = asyncio.run(self.server.list_tools())
        self.assertEqual({t.name for t in tools},
                         {"textconverter_convert_text", "textconverter_convert_file", "textconverter_save_file"})

    def test_convert_text(self):
        html = self._call("textconverter_convert_text", text="# Title", from_format="markdown",
                          to_format="html", template="dark")
        self.assertIn("<h1>Title</h1>", html)

    def test_convert_file(self):
        md = self._call("textconverter_convert_file", source=str(INPUT_DIR / "SampleLatex.tex"),
                        to_format="markdown")
        self.assertTrue(md.strip())

    def test_save_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out.html"
            message = self._call("textconverter_save_file", source=str(INPUT_DIR / "SampleMD.md"),
                                 output_path=str(out))
            self.assertIn(str(out), message)
            self.assertTrue(out.exists())

    def test_errors_are_tool_errors_with_the_message(self):
        """A failure reaches the client as isError with a readable message, not as a document."""
        from mcp.server.mcpserver.exceptions import ToolError, UnexpectedToolError
        cases = [
            ("textconverter_convert_text", {"text": "# a", "from_format": "markdown", "to_format": "md"}, "to_format"),
            ("textconverter_convert_text", {"text": "# a", "from_format": "markdown", "to_format": "html",
                                            "template": "drak"}, "template"),
            ("textconverter_convert_file", {"source": "no/such.md", "to_format": "html"}, "FileNotFoundError"),
        ]
        for name, arguments, expected in cases:
            with self.subTest(name=name, expected=expected):
                with self.assertRaises(ToolError) as ctx:
                    asyncio.run(self.server.call_tool(name, arguments))
                self.assertNotIsInstance(ctx.exception, UnexpectedToolError)
                self.assertIn(expected, str(ctx.exception))
