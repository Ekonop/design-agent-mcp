"""Integration test: launch server.py over stdio and exercise the MCP protocol."""

from __future__ import annotations

import asyncio
import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SERVER_PATH = PROJECT_ROOT / "server.py"

from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client


class ServerIntegrationTests(unittest.TestCase):
    def test_tools_roundtrip_over_stdio(self) -> None:
        async def run() -> None:
            params = StdioServerParameters(command=sys.executable, args=[str(SERVER_PATH)])
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()

                    listed = await session.list_tools()
                    names = {tool.name for tool in listed.tools}
                    for required in (
                        "create_design_brief",
                        "generate_reference_list",
                        "analyze_references",
                        "run_deslop_check",
                        "score_screen",
                        "get_all_rules",
                    ):
                        self.assertIn(required, names)

                    brief = await session.call_tool("create_design_brief", {"idea": "an expense tracker"})
                    self.assertFalse(brief.is_error, msg=brief.content)
                    data = brief.structured_content
                    self.assertIsNotNone(data)
                    self.assertEqual(data["category"], "Personal finance / expense tracking")
                    self.assertGreaterEqual(len(data["core_screens"]), 3)

                    refs = await session.call_tool(
                        "analyze_references",
                        {"descriptions": ["Dark dashboard with bottom navigation and bold typography"]},
                    )
                    self.assertFalse(refs.is_error, msg=refs.content)
                    self.assertTrue(refs.structured_content["inferred_constraints"])

                    deslop = await session.call_tool(
                        "run_deslop_check",
                        {
                            "screen_description": "Centered hero layout, purple gradient, no hierarchy",
                            "code_snippet": "background: linear-gradient(180deg, #6366f1, #8b5cf6);",
                        },
                    )
                    self.assertFalse(deslop.is_error, msg=deslop.content)
                    self.assertTrue(deslop.structured_content["is_ai_generic"])
                    self.assertTrue(deslop.structured_content["fixes"])

                    score = await session.call_tool(
                        "score_screen",
                        {"screen_description": "Bottom tab bar, bottom primary button 48px, high contrast title 28px"},
                    )
                    self.assertFalse(score.is_error, msg=score.content)
                    self.assertGreaterEqual(score.structured_content["total_score"], 1)

                    rules = await session.call_tool("get_all_rules", {})
                    self.assertFalse(rules.is_error, msg=rules.content)
                    self.assertTrue(rules.structured_content["rules"])

                    # Invalid input should come back as a clean tool error, not a crash
                    bad = await session.call_tool("create_design_brief", {"idea": " "})
                    self.assertTrue(bad.is_error)

        asyncio.run(run())


if __name__ == "__main__":
    unittest.main()
