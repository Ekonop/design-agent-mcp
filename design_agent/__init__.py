"""Design Agent MCP server — a local Design Critic and Guide.

The package implements the Brief -> Reference -> Deslop -> Score workflow
(Sapientaste-style) and exposes it as MCP tools from ``server.py``.
"""

from .models import (
    ActiveRules,
    AnalyzeReferencesInput,
    BriefInput,
    DesignBrief,
    DeslopCheckInput,
    DeslopIssue,
    DeslopReport,
    ReferenceAnalysis,
    ReferenceList,
    ReferenceListInput,
    ReferenceResult,
    RuleEntry,
    ScreenScore,
    ScreenSpec,
    ScoreScreenInput,
)

__all__ = [
    "ActiveRules",
    "AnalyzeReferencesInput",
    "BriefInput",
    "DesignBrief",
    "DeslopCheckInput",
    "DeslopIssue",
    "DeslopReport",
    "ReferenceAnalysis",
    "ReferenceList",
    "ReferenceListInput",
    "ReferenceResult",
    "RuleEntry",
    "ScreenScore",
    "ScreenSpec",
    "ScoreScreenInput",
]
