"""Pydantic models used for MCP tool inputs and outputs."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator


# ---------------------------------------------------------------------------
# Input models
# ---------------------------------------------------------------------------


class BriefInput(BaseModel):
    idea: str = Field(
        ...,
        description="One-sentence description of the mobile app idea, e.g. 'an expense tracker'.",
        min_length=2,
        max_length=500,
    )
    context: str | None = Field(
        default=None,
        description="Optional extra context (platform, audience, brand notes).",
        max_length=2000,
    )

    @field_validator("idea")
    @classmethod
    def _strip_idea(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("idea must contain at least 2 characters")
        return cleaned


class ReferenceListInput(BaseModel):
    idea: str = Field(..., description="App idea or category description.", min_length=2, max_length=500)
    category: str | None = Field(default=None, description="Optional category hint.", max_length=100)

    @field_validator("idea")
    @classmethod
    def _strip_idea(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("idea must contain at least 2 characters")
        return cleaned


class AnalyzeReferencesInput(BaseModel):
    urls: list[str] = Field(
        default_factory=list,
        description="Reference URLs to fetch and analyse for visual patterns.",
        max_length=20,
    )
    descriptions: list[str] = Field(
        default_factory=list,
        description="Text descriptions of reference apps/screens when URLs are unavailable.",
        max_length=20,
    )
    category: str | None = Field(default=None, description="Optional app category hint.", max_length=100)
    context: str | None = Field(default=None, description="Optional extra context.", max_length=2000)

    @field_validator("urls", "descriptions")
    @classmethod
    def _strip_entries(cls, values: list[str]) -> list[str]:
        cleaned: list[str] = []
        for value in values:
            value = value.strip()
            if value:
                cleaned.append(value)
        return cleaned


class DeslopCheckInput(BaseModel):
    screen_description: str = Field(
        ...,
        description="Description of the screen, its layout, colors, typography and controls.",
        min_length=2,
        max_length=8000,
    )
    code_snippet: str | None = Field(
        default=None,
        description="Optional UI code (HTML/CSS/JSX/SwiftUI/Flutter) to inspect.",
        max_length=30000,
    )
    context: str | None = Field(default=None, description="Optional extra context.", max_length=2000)

    @field_validator("screen_description")
    @classmethod
    def _strip_description(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("screen_description must contain at least 2 characters")
        return cleaned


class ScoreScreenInput(BaseModel):
    screen_description: str = Field(
        ...,
        description="Description of the screen, its layout, colors, typography and controls.",
        min_length=2,
        max_length=8000,
    )
    code_snippet: str | None = Field(
        default=None,
        description="Optional UI code (HTML/CSS/JSX/SwiftUI/Flutter) to inspect.",
        max_length=30000,
    )
    context: str | None = Field(default=None, description="Optional extra context.", max_length=2000)

    @field_validator("screen_description")
    @classmethod
    def _strip_description(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("screen_description must contain at least 2 characters")
        return cleaned


# ---------------------------------------------------------------------------
# Brief models
# ---------------------------------------------------------------------------


class ScreenSpec(BaseModel):
    name: str = Field(description="Screen name, e.g. 'Dashboard'.")
    purpose: str = Field(description="What the user accomplishes on this screen.")
    primary_action: str = Field(description="The single most important action on the screen.")
    key_elements: list[str] = Field(default_factory=list, description="Essential UI elements on the screen.")


class DesignBrief(BaseModel):
    app_name: str = Field(description="Generated product name.")
    tagline: str = Field(description="One-line product positioning.")
    category: str = Field(description="Internal category key, e.g. 'finance'.")
    category_label: str = Field(description="Human-readable category label.")
    target_audience: str = Field(description="Specific target persona.")
    user_goals: list[str] = Field(description="Top user goals the product serves.")
    core_screens: list[ScreenSpec] = Field(description="3-5 key screens with their primary action.")
    design_constraints: list[str] = Field(description="Suggested style guidelines for this product.")
    recommended_style: str = Field(description="Knowledge-base style profile that fits best.")
    reference_apps: list[str] = Field(description="3-5 popular apps to use as references next.")
    context: str | None = Field(default=None, description="Context supplied by the caller, if any.")


class ReferenceList(BaseModel):
    category: str = Field(description="Category key used for the suggestions, e.g. 'finance'.")
    apps: list[str] = Field(description="3-5 popular reference apps in this category.")
    why: str = Field(description="Why these apps are useful references.")


# ---------------------------------------------------------------------------
# Reference analysis models
# ---------------------------------------------------------------------------


class ReferenceResult(BaseModel):
    source: str = Field(description="URL, description label, or style profile name.")
    kind: Literal["url", "description", "knowledge_base"] = Field(description="Where the analysis came from.")
    status: Literal["analyzed", "fetch_failed", "fallback"] = Field(description="Result of the analysis.")
    visual_keywords: list[str] = Field(default_factory=list, description="Concrete visual patterns found.")
    spacing: str | None = Field(default=None, description="Spacing system inferred from the reference.")
    typography: str | None = Field(default=None, description="Typography patterns inferred.")
    color_usage: str | None = Field(default=None, description="Color usage patterns inferred.")
    button_placement: str | None = Field(default=None, description="Primary action placement inferred.")
    notes: str | None = Field(default=None, description="Extra observations or error details.")


class ReferenceAnalysis(BaseModel):
    results: list[ReferenceResult] = Field(description="Per-source analysis results.")
    inferred_constraints: list[str] = Field(description="Design constraints distilled from the references.")
    style_profiles: list[str] = Field(description="Style profiles considered or matched.")
    summary: str = Field(description="Short summary of the reference pass.")


# ---------------------------------------------------------------------------
# Deslop models
# ---------------------------------------------------------------------------


class DeslopIssue(BaseModel):
    trait: str = Field(description="AI-generic trait that was detected, e.g. 'symmetry'.")
    severity: Literal["low", "medium", "high"] = Field(description="How strongly this hurts the design.")
    evidence: str = Field(description="The phrase or code that triggered the finding.")
    fix: str = Field(description="Concrete, specific change to remove the trait.")


class DeslopReport(BaseModel):
    is_ai_generic: bool = Field(description="True when the screen still shows AI-generic traits.")
    slop_score: int = Field(ge=0, le=100, description="0 = clean and specific, 100 = maximally generic.")
    issues: list[DeslopIssue] = Field(default_factory=list, description="Detected AI-generic traits.")
    fixes: list[str] = Field(description="Ordered list of 'Deslop Fixes' to apply.")


# ---------------------------------------------------------------------------
# Scoring models
# ---------------------------------------------------------------------------


class ScreenScore(BaseModel):
    cognitive_load_score: int = Field(ge=1, le=10, description="10 = effortless to understand at a glance.")
    visual_clarity_score: int = Field(ge=1, le=10, description="10 = elements are distinct and readable.")
    thumb_friendly_score: int = Field(ge=1, le=10, description="10 = controls are reachable and large enough.")
    total_score: float = Field(ge=1, le=10, description="Average of the three scores.")
    improvements: list[str] = Field(
        description="Specific changes: evidence-based fixes first, then fixes ordered by weakest dimension."
    )
    strengths: list[str] = Field(default_factory=list, description="What already works well.")

    @model_validator(mode="after")
    def _total_matches_average(self) -> "ScreenScore":
        expected = round(
            (self.cognitive_load_score + self.visual_clarity_score + self.thumb_friendly_score) / 3, 1
        )
        if abs(self.total_score - expected) > 0.051:
            raise ValueError(f"total_score must equal the average of the three scores ({expected})")
        return self


# ---------------------------------------------------------------------------
# Rules models
# ---------------------------------------------------------------------------


class RuleEntry(BaseModel):
    id: str = Field(description="Stable rule identifier, e.g. 'COLOR-03'.")
    category: str = Field(
        description="Rule category: layout, typography, color, touch, hierarchy, content, states, motion — "
        "or the source group (brief, references, deslop) for session-added rules."
    )
    rule: str = Field(description="The constraint itself.")
    source: Literal["default", "brief", "references", "deslop"] = Field(description="Where the rule came from.")
    rationale: str | None = Field(default=None, description="Why the rule exists.")


class ActiveRules(BaseModel):
    rules: list[RuleEntry] = Field(description="All design constraints active in this session.")
    active_style_profiles: list[str] = Field(description="Style profiles adopted during the session.")
    context: str | None = Field(default=None, description="Latest context string stored in the session.")
    session_calls: dict[str, int] = Field(default_factory=dict, description="How many times each tool was called.")
