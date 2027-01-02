"""deslop MCP server — a local Design Critic and Guide for mobile apps.

Run it as a stdio MCP server:

    python server.py

and point your AI coding agent (Claude/Cursor/Codex/...) at it. Every tool result
depends only on its own inputs; a lightweight in-process session (reported by
``get_all_rules``) accumulates context, rules and style profiles.

Tools:
    create_design_brief   — idea -> structured JSON brief (name, audience, screens, constraints)
    generate_reference_list — idea -> 3-5 popular apps to reference
    analyze_references    — URLs or descriptions -> UI patterns + distills constraints
    run_deslop_check      — screen description/code -> AI-generic trait findings + fixes
    score_screen          — screen description -> cognitive load / visual clarity / thumb-friendliness
    get_all_rules         — the full set of design constraints currently active in the session
"""

from __future__ import annotations

import logging
import os
import sys
import time
from functools import wraps
from pathlib import Path
from typing import Annotated

_SERVER_DIR = Path(__file__).resolve().parent
if str(_SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(_SERVER_DIR))

from pydantic import Field, ValidationError
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from deslop_mcp import core
from deslop_mcp.models import (
    ActiveRules,
    DesignBrief,
    DeslopReport,
    ReferenceAnalysis,
    ReferenceList,
    ScreenScore,
)

logger = logging.getLogger("deslop")


def _configure_logging() -> None:
    if logger.handlers:
        return
    level_name = os.getenv("DESLOP_LOG_LEVEL", "INFO").upper()
    level = getattr(logging, level_name, logging.INFO)
    logger.setLevel(level)
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(logging.Formatter("[%(asctime)s] %(name)s %(levelname)s %(message)s"))
    logger.addHandler(handler)
    logger.propagate = False

    file_log = os.getenv("DESLOP_LOG_FILE")
    if file_log:
        try:
            file_handler = logging.FileHandler(file_log, encoding="utf-8")
        except OSError as exc:
            logger.warning("DESLOP_LOG_FILE %r is not writable (%s); file logging disabled", file_log, exc)
        else:
            file_handler.setFormatter(logging.Formatter("[%(asctime)s] %(name)s %(levelname)s %(message)s"))
            logger.addHandler(file_handler)


_configure_logging()


def _first_error(exc: ValidationError) -> str:
    try:
        error = exc.errors()[0]
        location = ".".join(str(part) for part in error.get("loc", []))
        message = error.get("msg", str(exc))
        return f"{location}: {message}" if location else str(message)
    except Exception:
        return str(exc)[:300]


def _summarize(args: tuple, kwargs: dict) -> str:
    parts: list[str] = []
    for name, value in kwargs.items():
        if value is None:
            parts.append(f"{name}=None")
        elif isinstance(value, str):
            parts.append(f"{name}={value[:60]!r}" + ("..." if len(value) > 60 else ""))
        elif isinstance(value, list):
            parts.append(f"{name}=[{len(value)} item(s)]")
        else:
            parts.append(f"{name}={value!r}")
    return ", ".join(parts)[:300]


def _guard(tool: str):
    def decorator(fn):
        @wraps(fn)
        def wrapped(*args, **kwargs):
            started = time.monotonic()
            try:
                result = fn(*args, **kwargs)
                elapsed_ms = int((time.monotonic() - started) * 1000)
                logger.info("%s ok (%d ms, %s)", tool, elapsed_ms, _summarize(args, kwargs))
                return result
            except ToolError:
                raise
            except ValidationError as exc:
                logger.info("%s invalid input: %s", tool, _first_error(exc))
                raise ToolError(f"Invalid input for {tool}: {_first_error(exc)}") from exc
            except ValueError as exc:
                logger.info("%s rejected: %s", tool, exc)
                raise ToolError(f"Invalid input for {tool}: {exc}") from exc
            except Exception as exc:
                logger.exception("%s crashed", tool)
                raise ToolError(f"{tool} failed: unexpected error ({type(exc).__name__})") from exc

        return wrapped

    return decorator


server = MCPServer(
    name="deslop",
    instructions=(
        "Design critic and guide for mobile apps. Workflow: create_design_brief -> analyze_references -> "
        "generate the UI code -> run_deslop_check -> score_screen. Tools are local and offline-first. "
        "Each tool result depends only on its own inputs; a lightweight session accumulates "
        "rules and context for get_all_rules."
    ),
)


@server.tool()
@_guard("create_design_brief")
def create_design_brief(
    idea: Annotated[
        str,
        Field(description="One-sentence app idea, e.g. 'an expense tracker'.", min_length=2, max_length=500),
    ],
    context: Annotated[str | None, Field(description="Optional extra context (platform, audience, brand notes).", max_length=2000)] = None,
) -> DesignBrief:
    """Create a structured design brief from a one-sentence app idea.

    Returns the generated product name, tagline, detected category (key + label), target persona,
    3-5 key screens with their primary action, design constraints, a recommended
    style profile, and 3-5 reference apps to analyse next.
    """
    return core.create_design_brief(idea, context)


@server.tool()
@_guard("generate_reference_list")
def generate_reference_list(
    idea: Annotated[
        str,
        Field(description="App idea or category description, e.g. 'habit tracker'.", min_length=2, max_length=500),
    ],
    category: Annotated[str | None, Field(description="Optional category hint (e.g. 'habits', 'finance').", max_length=100)] = None,
) -> ReferenceList:
    """Suggest 3-5 popular apps in the category of an idea, as future references."""
    return core.generate_reference_list(idea, category)


@server.tool()
@_guard("analyze_references")
def analyze_references(
    urls: Annotated[list[str], Field(description="Reference URLs to fetch and analyse. Fetching may fail (no network / client-rendered pages); failures fall back to the knowledge base.", max_length=20)] | None = None,
    descriptions: Annotated[list[str], Field(description="Text descriptions of reference apps/screens when URLs are unavailable.", max_length=20)] | None = None,
    category: Annotated[str | None, Field(description="Optional category hint (resolves the recommended style and the knowledge-base fallback).", max_length=100)] = None,
    context: Annotated[str | None, Field(description="Optional extra context.", max_length=2000)] = None,
) -> ReferenceAnalysis:
    """Analyse reference apps and distill concrete design constraints.

    Fetches URLs when provided (best-effort, with size cap and timeout), extracts
    visual patterns (spacing, typography, color usage, button placement), and/or
    falls back to a knowledge base of common design styles (Apple HIG, Material Design
    3, Bento Grids, Linear Dark Minimalism, Swiss Typographic, Neo-Brutalism).
    """
    return core.analyze_references(urls=urls, descriptions=descriptions, category=category, context=context)


@server.tool()
@_guard("run_deslop_check")
def run_deslop_check(
    screen_description: Annotated[
        str,
        Field(description="Description of the screen: layout, colors, typography, controls.", min_length=2, max_length=8000),
    ],
    code_snippet: Annotated[str | None, Field(description="Optional UI code (HTML/CSS/JSX/SwiftUI/Flutter) to inspect.", max_length=30000)] = None,
    context: Annotated[str | None, Field(description="Optional extra context.", max_length=2000)] = None,
) -> DeslopReport:
    """Detect 'AI-generic' traits and suggest fixes.

    Looks for overly symmetrical layouts, generic 'AI' colors (indigo/purple/blue/pink
    defaults), bland gradients, inconsistent spacing (8px vs 16px mix-ups), lack of
    visual hierarchy, card-everything, glassmorphism, glow/soft-shadow, emoji/marketing
    copy, and pure black/white. Negated mentions ("no gradients") are not flagged.
    """
    return core.run_deslop_check(screen_description, code_snippet, context)


@server.tool()
@_guard("score_screen")
def score_screen(
    screen_description: Annotated[
        str,
        Field(description="Description of the screen: layout, colors, typography, controls.", min_length=2, max_length=8000),
    ],
    code_snippet: Annotated[str | None, Field(description="Optional UI code (HTML/CSS/JSX/SwiftUI/Flutter) to inspect.", max_length=30000)] = None,
    context: Annotated[str | None, Field(description="Optional extra context.", max_length=2000)] = None,
) -> ScreenScore:
    """Score a screen on cognitive load, visual clarity and thumb-friendliness (1-10).

    Returns the three scores, their average, specific improvements and strengths.
    """
    return core.score_screen(screen_description, code_snippet, context)


@server.tool()
@_guard("get_all_rules")
def get_all_rules() -> ActiveRules:
    """Return the full set of design constraints currently active in the session.

    Includes the default design rules, plus constraints and style profiles accumulated
    by earlier tool calls in this session, and the latest context string.
    """
    return core.get_all_rules()


def main() -> None:
    server.run()


if __name__ == "__main__":
    main()
