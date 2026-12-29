"""Drive the full Brief -> Reference -> Deslop -> Score workflow over stdio.

Run:
    .venv/bin/python examples/run_workflow.py
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

SERVER_PATH = Path(__file__).resolve().parents[1] / "server.py"


def _show(title: str, payload: object) -> None:
    print(f"\n=== {title} ===")
    print(json.dumps(payload, ensure_ascii=False, indent=2))


async def main() -> None:
    params = StdioServerParameters(command=sys.executable, args=[str(SERVER_PATH)])
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            listed = await session.list_tools()
            print("Tools:", ", ".join(tool.name for tool in listed.tools))

            # 1. Brief
            brief = await session.call_tool(
                "create_design_brief", {"idea": "an expense tracker for freelancers"}
            )
            assert not brief.is_error, brief.content
            b = brief.structured_content
            _show(
                "brief",
                {
                    "app_name": b["app_name"],
                    "tagline": b["tagline"],
                    "category": b["category"],
                    "recommended_style": b["recommended_style"],
                    "reference_apps": b["reference_apps"],
                    "screens": [(s["name"], s["primary_action"]) for s in b["core_screens"]],
                },
            )

            # 2. References (text descriptions; no network needed)
            refs = await session.call_tool(
                "analyze_references",
                {
                    "descriptions": [
                        "Dark-first dashboard, rounded corners, bold typography, "
                        "bottom FAB, one accent color, asymmetric 2:1 grid"
                    ]
                },
            )
            assert not refs.is_error, refs.content
            r = refs.structured_content
            _show("references", {"summary": r["summary"], "constraints": r["inferred_constraints"]})

            # 3. Deslop check on a typical "AI-looking" screen
            deslop = await session.call_tool(
                "run_deslop_check",
                {
                    "screen_description": "Centered hero layout with a purple-blue gradient, symmetrical cards, "
                    "default indigo buttons and no clear hierarchy.",
                    "code_snippet": ".hero { text-align: center; background: linear-gradient(135deg, #6366f1, #8b5cf6); }"
                    " .card { padding: 13px; margin: 18px; }",
                },
            )
            assert not deslop.is_error, deslop.content
            d = deslop.structured_content
            _show(
                "deslop",
                {
                    "is_ai_generic": d["is_ai_generic"],
                    "slop_score": d["slop_score"],
                    "traits": [issue["trait"] for issue in d["issues"]],
                    "fixes": d["fixes"][:3],
                },
            )

            # 4. Score a well-built screen
            score = await session.call_tool(
                "score_screen",
                {
                    "screen_description": "Home screen with a bold title 28px, one primary action pinned at the bottom "
                    "(48px tall), bottom tab bar, high contrast, one accent color #FF5733, thumb-reachable controls."
                },
            )
            assert not score.is_error, score.content
            s = score.structured_content
            _show(
                "score",
                {
                    "cognitive_load": s["cognitive_load_score"],
                    "visual_clarity": s["visual_clarity_score"],
                    "thumb_friendliness": s["thumb_friendly_score"],
                    "total": s["total_score"],
                    "improvements": s["improvements"],
                },
            )

            # 5. Active rules in this session
            rules = await session.call_tool("get_all_rules", {})
            assert not rules.is_error, rules.content
            rr = rules.structured_content
            _show(
                "rules",
                {
                    "count": len(rr["rules"]),
                    "active_style_profiles": rr["active_style_profiles"],
                    "session_calls": rr["session_calls"],
                },
            )


if __name__ == "__main__":
    asyncio.run(main())
