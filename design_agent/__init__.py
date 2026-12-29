"""Design Agent MCP server — a local Design Critic and Guide.

The package implements the Sapientaste-style workflow:

    Brief -> Reference -> Deslop -> Score

and exposes it as MCP tools from ``server.py``.
"""

from .models import (
    ActiveRules,
    AnalyzeReferencesInput,
    DesignBrief,
    DeslopCheckInput,
    DeslopIssue,
    DeslopReport,
    ReferenceAnalysis,
    ReferenceList,
    ReferenceResult,
    RuleEntry,
    ScreenScore,
    ScreenSpec,
    ScoreScreenInput,
)

__all__ = [
    "ActiveRules",
    "AnalyzeReferencesInput",
    "DesignBrief",
    "DeslopCheckInput",
    "DeslopIssue",
    "DeslopReport",
    "ReferenceAnalysis",
    "ReferenceList",
    "ReferenceResult",
    "RuleEntry",
    "ScreenScore",
    "ScreenSpec",
    "ScoreScreenInput",
]
