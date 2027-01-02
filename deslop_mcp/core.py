"""Core logic for the deslop MCP server.

Implements the Brief -> Reference -> Deslop -> Score workflow (Sapientaste-style):

    create_design_brief -> analyze_references -> (generate UI) -> run_deslop_check -> score_screen

Tool results depend only on their own inputs; a small in-process session is kept
for `get_all_rules` and for accumulating context across calls in one workflow.
"""

from __future__ import annotations

import copy
import hashlib
import re
import threading
from collections import Counter
from dataclasses import dataclass, field

from . import analysis
from .knowledge import (
    CATEGORY_PROFILES,
    DEFAULT_RULES,
    screens_for,
    shared_constraints,
)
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
    ScoreScreenInput,
)

# ---------------------------------------------------------------------------
# Session state (lightweight, in-process, resets on restart)
# ---------------------------------------------------------------------------


@dataclass
class SessionState:
    rules: list[RuleEntry] = field(default_factory=list)
    style_profiles: list[str] = field(default_factory=list)
    context: str | None = None
    calls: Counter = field(default_factory=Counter)


_session = SessionState()
_session_lock = threading.Lock()


def reset_session() -> None:
    """Clear the in-process session (used by tests and on explicit reset)."""
    global _session
    with _session_lock:
        _session = SessionState()


def get_session() -> SessionState:
    with _session_lock:
        return copy.deepcopy(_session)


def _record_call(tool: str) -> None:
    with _session_lock:
        _session.calls[tool] += 1


def _note_context(context: str | None) -> None:
    if context and context.strip():
        with _session_lock:
            _session.context = context.strip()


def _rule_id(prefix: str, text: str) -> str:
    return f"{prefix}-{hashlib.sha256(text.encode('utf-8')).hexdigest()[:12]}"


def _add_rules(rules: list[RuleEntry]) -> None:
    with _session_lock:
        existing = {r.rule for r in _session.rules}
        for rule in rules:
            if rule.rule not in existing:
                _session.rules.append(rule)
                existing.add(rule.rule)


def _add_style_profile(name: str | None) -> None:
    if not name:
        return
    with _session_lock:
        if name not in _session.style_profiles:
            _session.style_profiles.append(name)


# ---------------------------------------------------------------------------
# Design brief
# ---------------------------------------------------------------------------


def _generate_app_name(idea: str, category: str) -> str:
    profile = CATEGORY_PROFILES.get(category, CATEGORY_PROFILES["default"])
    prefixes = profile.get("name_prefixes") or ["Nova"]
    suffixes = profile.get("name_suffixes") or ["Flow"]
    digest = hashlib.sha256(idea.strip().lower().encode("utf-8")).hexdigest()
    prefix = prefixes[int(digest[:4], 16) % len(prefixes)]
    suffix = suffixes[int(digest[4:8], 16) % len(suffixes)]
    return f"{prefix}{suffix}"


def create_design_brief(idea: str, context: str | None = None) -> DesignBrief:
    """Build a structured design brief from a one-sentence app idea."""
    inp = BriefInput(idea=idea, context=context)
    _record_call("create_design_brief")
    _note_context(inp.context)

    search_text = f"{inp.idea} {inp.context or ''}"
    category = analysis.resolve_category(None, search_text)
    profile = CATEGORY_PROFILES.get(category, CATEGORY_PROFILES["default"])

    constraints: list[str] = []
    for item in profile.get("constraints", []):
        if item not in constraints:
            constraints.append(item)
    for item in shared_constraints():
        if item not in constraints:
            constraints.append(item)

    brief = DesignBrief(
        app_name=_generate_app_name(inp.idea, category),
        tagline=profile["tagline"],
        category=category,
        category_label=profile["label"],
        target_audience=profile["audience"],
        user_goals=list(profile["user_goals"]),
        core_screens=screens_for(category),
        design_constraints=constraints[:9],
        recommended_style=profile["recommended_style"],
        reference_apps=list(profile["reference_apps"]),
        context=inp.context,
    )

    _add_rules(
        [
            RuleEntry(
                id=_rule_id("BRIEF", constraint),
                category="brief",
                rule=constraint,
                source="brief",
            )
            for constraint in brief.design_constraints
        ]
    )
    _add_style_profile(brief.recommended_style)
    return brief


def generate_reference_list(idea: str, category: str | None = None) -> ReferenceList:
    """Suggest 3-5 popular apps in the category of an idea, as future references."""
    inp = ReferenceListInput(idea=idea, category=category)
    _record_call("generate_reference_list")
    resolved = analysis.resolve_category(inp.category, inp.idea)
    profile = CATEGORY_PROFILES[resolved]
    return ReferenceList(
        category=resolved,
        apps=list(profile["reference_apps"])[:5],
        why=(
            f"These popular apps for \"{profile['label']}\" are strong references because they show "
            "the spacing rhythm, typography, color usage and button placement expected next. "
            "Run analyze_references on their URLs or on text descriptions of their screens to distill "
            "concrete constraints for this project."
        ),
    )


# ---------------------------------------------------------------------------
# Reference analysis
# ---------------------------------------------------------------------------


def _has_evidence(result: ReferenceResult) -> bool:
    """True when an analysed result actually extracted at least one pattern."""
    return bool(
        result.visual_keywords
        or result.spacing
        or result.typography
        or result.color_usage
        or result.button_placement
    )


def analyze_references(
    urls: list[str] | None = None,
    descriptions: list[str] | None = None,
    category: str | None = None,
    context: str | None = None,
) -> ReferenceAnalysis:
    """Analyse reference apps (URLs or descriptions) and distill design constraints."""
    inp = AnalyzeReferencesInput(urls=urls or [], descriptions=descriptions or [], category=category, context=context)
    _record_call("analyze_references")
    _note_context(inp.context)

    search_text = " ".join(inp.urls + inp.descriptions + ([inp.category] if inp.category else []))
    resolved_category = analysis.resolve_category(inp.category, search_text)

    results: list[ReferenceResult] = []
    for url in inp.urls:
        results.append(analysis.analyze_url(url))
    for i, description in enumerate(inp.descriptions):
        results.append(analysis.analyze_description(description, i + 1))

    succeeded = [
        r
        for r in results
        if r.status == "analyzed"
        and r.kind != "knowledge_base"
        and (r.kind != "url" or _has_evidence(r))
    ]
    recommended = CATEGORY_PROFILES[resolved_category].get("recommended_style")

    kb_results: list[ReferenceResult] = []
    if not inp.urls and not inp.descriptions:
        kb_results = analysis.knowledge_base_results(resolved_category, "analyzed")
        results.extend(kb_results)
    elif not succeeded:
        kb_results = analysis.knowledge_base_results(resolved_category, "fallback")
        results.extend(kb_results)

    style_profiles: list[str] = []
    if recommended:
        style_profiles.append(recommended)
    for result in results:
        if result.kind == "knowledge_base" and result.source not in style_profiles:
            style_profiles.append(result.source)

    inferred = analysis.infer_constraints(results)
    if recommended:
        for extra in analysis.profile_constraints([recommended]):
            if extra not in inferred:
                inferred.append(extra)
    inferred = inferred[:10]

    fetched = sum(1 for r in results if r.kind == "url" and r.status == "analyzed")
    failed = sum(1 for r in results if r.kind == "url" and r.status == "fetch_failed")
    description_count = sum(1 for r in results if r.kind == "description")
    kb_count = sum(1 for r in results if r.kind == "knowledge_base")

    summary = (
        f"Analysed {fetched} URL(s); {failed} fetch failure(s); "
        f"{description_count} text description(s); {kb_count} knowledge-base suggestion(s); "
        f"{len(inferred)} constraint(s) distilled."
    )
    if failed and not fetched and not description_count:
        summary += " No URL could be fetched or analysed — knowledge-base style suggestions are included as fallback."

    _add_rules(
        [
            RuleEntry(
                id=_rule_id("REF", constraint),
                category="references",
                rule=constraint,
                source="references",
            )
            for constraint in inferred
        ]
    )
    for name in style_profiles:
        _add_style_profile(name)

    return ReferenceAnalysis(
        results=results,
        inferred_constraints=inferred,
        style_profiles=style_profiles,
        summary=summary,
    )


# ---------------------------------------------------------------------------
# Deslop (anti-AI check)
# ---------------------------------------------------------------------------

_GRADIENT_RE = analysis.GRADIENT_RE
_SHADOW_RE = analysis.SHADOW_RE
_BACKDROP_RE = analysis.BACKDROP_RE
_EMOJI_RE = analysis.EMOJI_RE
_SPACING_DECL_RE = analysis.SPACING_DECL_RE
_FONT_SIZE_RE = analysis.FONT_SIZE_RE
_SYMMETRY_RE = re.compile(
    r"\bsymmetr|center|centre|equal (?:cards|tiles|columns|boxes|elements|cells)"
    r"|50\s*/\s*50|uniform|по\s*центру|\bсимметр|равномерн",
    re.IGNORECASE,
)
_HIERARCHY_WORDS_RE = re.compile(
    r"\b(?:titles?|headings?|subtitle|captions?|fonts?|weights?|sizes?|scale|h[1-6]|hierarchy|headlines?|text\s*size|bold)\b",
    re.IGNORECASE,
)
_NO_HIERARCHY_RE = re.compile(
    r"(?:no|without|lacking|missing)\s+(?:clear\s+)?(?:visual\s+)?hierarchy|no\s+hierarchy",
    re.IGNORECASE,
)
_TOUCH_TARGET_RE = re.compile(
    r"touch target|tap target|large tap|big button|(?:≥\s*)?(?:44|48|56|60)\s*(?:px|pt|dp)\b",
    re.IGNORECASE,
)
_CENTER_CODE_RE = re.compile(r"text-align\s*:\s*center|justify-content\s*:\s*center", re.IGNORECASE)
_EQUAL_GRID_RE = re.compile(
    r"grid-template-columns\s*:\s*(?:repeat\s*\(\s*[2-9]\s*,\s*(?:1fr|fr|auto)|(?:1fr(?:\s+1fr)+))",
    re.IGNORECASE,
)
_GENERIC_COPY_RE = re.compile(
    r"lorem\s*ipsum|get started|welcome to|unlock the power|supercharge|seamlessly|"
    r"elevate your|next-level|one-stop|all-in-one|cutting-edge|boost your|transform your",
    re.IGNORECASE,
)
_AI_DEFAULT_COLORS = analysis.AI_DEFAULT_COLORS

_SEVERITY_WEIGHT = {"low": 8, "medium": 15, "high": 25}


def _size_in_px(size: str, unit: str) -> float | None:
    try:
        value = float(size)
    except ValueError:
        return None
    unit = unit.lower()
    if unit == "rem":
        value *= 16
    elif unit == "pt":
        value *= 1.333
    return value


_FUNC_CALL_RE = re.compile(r"\b[a-z-]+\([^()]*\)", re.IGNORECASE)
_SHADOW_LENGTH_RE = re.compile(r"(-?\d+(?:\.\d+)?)(px|rem|em|pt)?\b", re.IGNORECASE)


def _extract_shadow_blur_radii(declaration: str) -> list[int]:
    """Return blur-radius values (in px) from a CSS box-shadow value."""
    # Remove color/function calls (e.g. rgba(...), var(...)) and hex colors so commas/digits inside them don't confuse layer parsing.
    stripped = declaration
    while True:
        updated = _FUNC_CALL_RE.sub(" ", stripped)
        if updated == stripped:
            break
        stripped = updated
    stripped = analysis.HEX_COLOR_RE.sub(" ", stripped)

    blurs: list[int] = []
    for layer in stripped.split(","):
        cleaned = re.sub(r"\binset\b", " ", layer, flags=re.IGNORECASE).strip()
        if not cleaned or cleaned.lower() in {"none", "initial", "unset", "inherit"}:
            continue
        lengths: list[float] = []
        for raw_num, unit in _SHADOW_LENGTH_RE.findall(cleaned):
            if unit:
                px = _size_in_px(raw_num, unit if unit.lower() != "em" else "rem")
                if px is not None:
                    lengths.append(px)
            else:
                try:
                    lengths.append(float(raw_num))
                except ValueError:
                    continue
        if len(lengths) >= 3:
            blurs.append(round(abs(lengths[2])))
    return blurs


def _is_light_mode(desc: str) -> bool:
    """True when the description explicitly specifies a light theme without mentioning dark mode."""
    lower = desc.lower()
    if re.search(r"\bdark\s+(?:mode|theme|surface|ui|background)\b", lower):
        return False
    return bool(re.search(r"\blight\s+(?:mode|theme|surface|background)\b|\boff-white\b|\bwhite\s+background\b", lower))


def run_deslop_check(
    screen_description: str,
    code_snippet: str | None = None,
    context: str | None = None,
) -> DeslopReport:
    """Detect 'AI-generic' traits and suggest fixes."""
    inp = DeslopCheckInput(screen_description=screen_description, code_snippet=code_snippet, context=context)
    _record_call("run_deslop_check")
    _note_context(inp.context)

    # Negated mentions ("no gradients", "instead of shadows") must not read as traits.
    desc = analysis.strip_negated(inp.screen_description)
    code = inp.code_snippet or ""
    combined = f"{desc}\n{code}".lower()
    issues: list[DeslopIssue] = []

    colors = analysis.extract_hex_colors(f"{desc} {code}")

    # 1. Overly symmetrical layouts
    symmetry_hits = _SYMMETRY_RE.findall(desc)
    center_code_hits = len(_CENTER_CODE_RE.findall(code)) if code else 0
    equal_grid = bool(_EQUAL_GRID_RE.search(code)) if code else False
    if symmetry_hits or equal_grid or center_code_hits >= 2:
        is_strong = bool(equal_grid) or center_code_hits >= 2
        first_match = _SYMMETRY_RE.search(desc)
        evidence = first_match.group(0) if first_match else ("equal-width grid columns" if equal_grid else "centered alignment in code")
        if re.search(r"dashboard|chart|summary|kpi|metric", desc, re.IGNORECASE):
            fix = "Use an asymmetric 2:1 grid for the dashboard (main chart spans 2 columns, stats column 1). Left-align section headings; center at most one hero element."
        else:
            fix = "Break the symmetry: mix tile sizes (e.g. 2:1 spans), left-align headings, and center at most one hero element."
        issues.append(
            DeslopIssue(
                trait="symmetry",
                severity="medium" if is_strong else "low",
                evidence=evidence[:120],
                fix=fix,
            )
        )

    # 2. Generic 'AI' gradients / colours
    gradient_in_code = bool(_GRADIENT_RE.search(code)) if code else False
    gradient_in_desc = bool(re.search(r"gradient|градиент", desc, re.IGNORECASE))
    if gradient_in_code or gradient_in_desc:
        hit = re.search(_GRADIENT_RE, code) if gradient_in_code else re.search(r"gradient|градиент", desc, re.IGNORECASE)
        light_mode = _is_light_mode(desc)
        gradient_fix = (
            "Replace the full-screen purple/blue gradient with a flat off-white surface (#F7F7F5) plus a single accent. If a gradient is needed, confine it to a subtle same-hue tint (e.g. #FFFFFF to #F2F2EF)."
            if light_mode
            else "Replace the full-screen purple/blue gradient with a flat near-black surface (#0F1115) plus a single accent. If a gradient is needed, confine it to a subtle same-hue vignette (e.g. #17141F to #0F1115)."
        )
        issues.append(
            DeslopIssue(
                trait="bland gradient",
                severity="medium",
                evidence=(hit.group(0) if hit else "gradient")[:80],
                fix=gradient_fix,
            )
        )

    ai_color_hits = [color for color in colors if color in _AI_DEFAULT_COLORS]
    generic_word_hits = [w for w in ("indigo", "violet", "purple", "lavender", "periwinkle", "lilac") if w in combined]
    if ai_color_hits or generic_word_hits:
        evidence = ", ".join(ai_color_hits[:4] + generic_word_hits[:3])
        issues.append(
            DeslopIssue(
                trait="generic AI colors",
                severity="high" if len(ai_color_hits) >= 2 else "medium",
                evidence=evidence[:120],
                fix="Move away from the default indigo/purple accent. Use a distinctive, context-specific accent (e.g. warm amber #FF5733, teal #0E7C66, or slate-green) and reserve semantic colors for status only.",
            )
        )

    # 3. Inconsistent spacing (code declarations + spacing values explicitly named in prose)
    code_spacing: list[int] = []
    if code:
        for declaration in _SPACING_DECL_RE.findall(code):
            code_spacing.extend(v for v in analysis.extract_px_values(declaration) if 3 <= v <= 64)
    desc_spacing = analysis.extract_described_spacing(desc)
    all_spacing = sorted(set(code_spacing + desc_spacing))
    off_grid = [v for v in all_spacing if v % 4 != 0]
    if off_grid or len(all_spacing) >= 6:
        mixed = 8 in all_spacing and 16 in all_spacing and len(all_spacing) >= 3
        evidence = f"spacing values: {', '.join(f'{v}px' for v in all_spacing[:8])}"
        if mixed:
            evidence += " — mixed 8px and 16px steps in the same screen"
        issues.append(
            DeslopIssue(
                trait="inconsistent spacing",
                severity="medium" if off_grid else "low",
                evidence=evidence[:200],
                fix="Round all spacing to the 4/8 px grid (4/8/12/16/24/32). Keep 16-20 px side margins, 12 px between elements, 24-32 px between sections, and avoid mixing 8px and 16px for the same level of spacing.",
            )
        )

    # 4. Lack of visual hierarchy
    code_sizes = {
        round(value)
        for size, unit in _FONT_SIZE_RE.findall(code)
        if (value := _size_in_px(size, unit)) and 8 <= value <= 96
    }
    desc_sizes = {v for v in analysis.extract_described_font_sizes(desc) if 8 <= v <= 96}
    distinct_sizes = sorted(code_sizes | desc_sizes)
    hierarchy_words = _HIERARCHY_WORDS_RE.findall(desc)
    no_hierarchy_explicit = bool(_NO_HIERARCHY_RE.search(desc))
    same_size = bool(re.search(r"same size|uniform text|all text|identical (?:font|sizes|text)|everything sized the same", desc, re.IGNORECASE))
    if same_size or no_hierarchy_explicit or (not distinct_sizes and not hierarchy_words):
        issues.append(
            DeslopIssue(
                trait="lack of visual hierarchy",
                severity="medium",
                evidence="no detectable type scale, no hierarchy cues" if not distinct_sizes else "uniform text sizes",
                fix="Create a 3-step type hierarchy: 28-32 px bold title, 15-16 px body, 12-13 px muted captions. Exactly one primary action, visually dominant.",
            )
        )

    # 5. Cards everywhere
    card_hits = len(re.findall(r"\bcards?\b", desc, re.IGNORECASE)) + (
        len(re.findall(r"\bcard\b", code.lower())) if code else 0
    )
    if card_hits >= 4:
        issues.append(
            DeslopIssue(
                trait="cards everywhere",
                severity="medium" if card_hits >= 6 else "low",
                evidence=f"{card_hits} card mention(s)",
                fix="Remove card wrappers from secondary sections; separate with 16-24 px spacing, a surface tint, or a hairline divider. Keep cards only for distinct tappable items.",
            )
        )

    # 6. Glass/blur
    if code and analysis.count_backdrop_filters(code) > 0:
        glass_hits = True
    else:
        glass_hits = bool(re.search(r"glass|frosted|\bblur\b|backdrop-filter", desc, re.IGNORECASE))
    if glass_hits:
        issues.append(
            DeslopIssue(
                trait="glassmorphism",
                severity="low",
                evidence="glass / backdrop-blur detected",
                fix="Replace glass blur with fully opaque elevated surfaces (solid #1A1D24 with a 1 px border); mobile needs readable contrast, not frosted effects.",
            )
        )

    # 7. Glows / soft shadows
    shadow_declarations = _SHADOW_RE.findall(code) if code else []
    shadow_blurs: list[int] = []
    for declaration in shadow_declarations:
        shadow_blurs.extend(_extract_shadow_blur_radii(declaration))
    has_glow_word = bool(re.search(r"\bglow\b|soft shadow|ambient shadow", desc, re.IGNORECASE))
    glow_mention = has_glow_word or bool(re.search(r"drop shadow|shadow", desc, re.IGNORECASE))
    if any(v >= 16 for v in shadow_blurs) or has_glow_word or (glow_mention and not shadow_declarations):
        issues.append(
            DeslopIssue(
                trait="glow / soft shadows",
                severity="low",
                evidence="large blur shadow or glow detected",
                fix="Replace large-blur glows with a 1 px border and a surface step; if depth is needed, use a 2-3 px low-opacity offset shadow with no blur.",
            )
        )

    # 8. Emoji / marketing copy
    emoji_hit = bool(_EMOJI_RE.search(desc)) or bool(code and _EMOJI_RE.search(code))
    copy_hit = bool(_GENERIC_COPY_RE.search(desc)) or bool(code and _GENERIC_COPY_RE.search(code))
    if copy_hit or emoji_hit:
        issues.append(
            DeslopIssue(
                trait="generic copy / emoji",
                severity="medium" if copy_hit else "low",
                evidence="marketing filler, placeholder or emoji found",
                fix="Replace marketing filler and emoji with concrete, specific copy: name the screen, name the data ('3 expenses this week'), name the action ('Save expense').",
            )
        )

    # 9. Pure black/white
    pure_black = any(c in ("#000000", "#000") for c in colors) or bool(re.search(r"pure\s+black|black\s+background|#000\b", desc, re.IGNORECASE))
    pure_white = any(c in ("#ffffff", "#fff") for c in colors) or bool(
        re.search(r"pure\s+white|white\s+background|#fff\b", desc, re.IGNORECASE)
    )
    if pure_black or pure_white:
        issues.append(
            DeslopIssue(
                trait="pure black / pure white",
                severity="low",
                evidence="pure #000 or pure #fff detected",
                fix="Use a warm near-black (#0F1115) and a warm off-white (#F7F7F5) instead of pure black/white; build depth from surface steps and borders.",
            )
        )

    # Score
    issues.sort(key=lambda issue: -_SEVERITY_WEIGHT[issue.severity])
    slop_score = min(100, sum(_SEVERITY_WEIGHT[issue.severity] for issue in issues))
    is_ai_generic = slop_score >= 15
    fixes = [issue.fix for issue in issues]
    if not fixes:
        fixes = ["No obvious AI-generic traits detected. Keep spacing, hierarchy and accent intentional."]

    _add_rules(
        [
            RuleEntry(id=_rule_id("SLOP", issue.fix), category="deslop", rule=issue.fix, source="deslop")
            for issue in issues
            if issue.severity in ("medium", "high")
        ]
    )

    return DeslopReport(
        is_ai_generic=is_ai_generic,
        slop_score=slop_score,
        issues=issues,
        fixes=fixes,
    )


# ---------------------------------------------------------------------------
# Scoring
# ---------------------------------------------------------------------------


def score_screen(
    screen_description: str,
    code_snippet: str | None = None,
    context: str | None = None,
) -> ScreenScore:
    """Score a screen for cognitive load, visual clarity and thumb-friendliness."""
    inp = ScoreScreenInput(screen_description=screen_description, code_snippet=code_snippet, context=context)
    _record_call("score_screen")
    _note_context(inp.context)

    desc = analysis.strip_negated(inp.screen_description)
    code = inp.code_snippet or ""
    combined = f"{desc}\n{code}".lower()
    desc_lower = desc.lower()
    colors = analysis.extract_hex_colors(f"{desc} {code}")
    cues = analysis.match_visual_cues(combined)

    distinct_font_sizes = sorted(
        {
            round(value)
            for size, unit in _FONT_SIZE_RE.findall(code)
            if (value := _size_in_px(size, unit)) and 8 <= value <= 96
        }
    )
    tiny_fonts = [v for v in distinct_font_sizes if v < 13]
    hierarchy_words = len(_HIERARCHY_WORDS_RE.findall(desc_lower))
    no_hierarchy_explicit = bool(_NO_HIERARCHY_RE.search(desc_lower))
    has_hierarchy = len(distinct_font_sizes) >= 2 or (hierarchy_words >= 1 and not no_hierarchy_explicit)

    # Cognitive load
    cog = 7
    if has_hierarchy:
        cog += 1
    if re.search(r"\b(primary action|one primary|single primary|main action)\b", desc_lower):
        cog += 1
    clause_count = len(re.findall(r"[,;.]|\band\b", desc_lower))
    if clause_count > 10:
        cog -= 2
    elif clause_count > 6:
        cog -= 1
    cta_count = len(
        re.findall(
            r"\b(?:buttons?|ctas?|get started)\b|\b(?:add|save|submit|continue|done)\s+(?:button|cta|action)\b",
            desc_lower,
        )
    )
    if cta_count >= 4:
        cog -= 1
    if re.search(r"cluttered|busy|crowded|dense|wall of text|tons of|too many", desc_lower):
        cog -= 1
    cog = max(1, min(10, cog))

    # Visual clarity
    vis = 7
    if "high contrast" in cues or "high-contrast" in desc_lower:
        vis += 1
    if re.search(r"low contrast|gray on gray|muted contrast|too light|hard to read", desc_lower):
        vis -= 2
    if len(set(colors)) >= 6:
        vis -= 1
    if "single accent color" in cues or "accent" in desc_lower:
        vis += 1
    if "gradient" in cues:
        vis -= 1
    if "glassmorphism" in cues or "glass" in desc_lower:
        vis -= 1
    if has_hierarchy:
        vis += 1
    else:
        vis -= 1
    if tiny_fonts:
        vis -= 1
    if len(set(colors)) <= 2:
        vis += 1
    vis = max(1, min(10, vis))

    # Thumb-friendliness
    thumb = 7
    if re.search(r"\b(?:bottom|thumb|fab|tab bar|sticky|bottom nav|bottom sheet)\b", desc_lower):
        thumb += 2
    if _TOUCH_TARGET_RE.search(desc_lower):
        thumb += 1
    if re.search(r"top right|top-right|header action|in the header|icon-only|tiny icons", desc_lower):
        thumb -= 1
    if re.search(r"tiny|small tap|small button|small targets", desc_lower):
        thumb -= 1
    if "one-handed" in desc_lower or "one hand" in desc_lower or "thumb zone" in desc_lower:
        thumb += 1
    thumb = max(1, min(10, thumb))

    total = round((cog + vis + thumb) / 3, 1)

    # Improvements: evidence-based fixes first, then weakest dimension first
    dims = [("cognitive load", cog), ("visual clarity", vis), ("thumb-friendliness", thumb)]
    dims.sort(key=lambda item: item[1])
    improvements: list[str] = []
    if "gradient" in cues:
        if _is_light_mode(desc):
            improvements.append("Replace the decorative gradient with a flat off-white surface (#F7F7F5) plus a single accent.")
        else:
            improvements.append("Replace the decorative gradient with a flat near-black surface (#0F1115) plus a single accent.")
    if "glassmorphism" in cues or "glass" in desc_lower:
        improvements.append("Replace glass blur with an opaque elevated surface and a 1 px border.")
    if _EMOJI_RE.search(desc):
        improvements.append("Remove emoji decorations; use meaning-carrying words, icons or shapes.")
    for name, score in dims:
        if score >= 9:
            continue
        if name == "cognitive load":
            improvements.append("Give the screen one primary action, visually dominant, and cap secondary controls at 3 — move the rest behind a 'More' sheet.")
        elif name == "visual clarity":
            improvements.append("Build a 3-step type hierarchy (bold title, readable body, muted caption); use one accent color and surface tones with 1 px borders.")
        else:
            improvements.append("Move the primary action into a bottom-anchored control >= 48 px tall, between the thumb zone and the safe area; keep every row at >= 44-48 px.")
        if len(improvements) >= 5:
            break
    if not improvements:
        improvements = [
            "Scores are strong; do a final pass at 320 px width and 130% text size, and verify the loading, empty and error states."
        ]
    improvements = improvements[:5]

    strengths: list[str] = []
    if thumb >= 8:
        strengths.append("Bottom-anchored, thumb-reachable controls")
    if vis >= 8:
        strengths.append("Clear visual hierarchy and restrained color")
    if "high contrast" in cues or "high-contrast" in desc_lower:
        strengths.append("High-contrast palette")
    if "single accent color" in cues or "accent" in desc_lower:
        strengths.append("Single accent color, meaningfully used")
    if "minimal / lots of whitespace" in cues or "whitespace" in desc_lower:
        strengths.append("Generous whitespace")
    if cog >= 8:
        strengths.append("Focused, single-purpose screen")
    strengths = strengths[:6]

    return ScreenScore(
        cognitive_load_score=cog,
        visual_clarity_score=vis,
        thumb_friendly_score=thumb,
        total_score=total,
        improvements=improvements,
        strengths=strengths,
    )


# ---------------------------------------------------------------------------
# Rules
# ---------------------------------------------------------------------------


def get_all_rules() -> ActiveRules:
    """Return the full set of design constraints currently active in the session."""
    _record_call("get_all_rules")
    with _session_lock:
        session_rules = list(_session.rules)
        style_profiles = list(_session.style_profiles)
        context = _session.context
        session_calls = dict(sorted(_session.calls.items()))
    rules = list(DEFAULT_RULES) + session_rules

    seen_ids: set[str] = set()
    seen_texts: set[str] = set()
    unique: list[RuleEntry] = []
    for rule in rules:
        if rule.id in seen_ids or rule.rule in seen_texts:
            continue
        seen_ids.add(rule.id)
        seen_texts.add(rule.rule)
        unique.append(rule)

    return ActiveRules(
        rules=unique,
        active_style_profiles=style_profiles,
        context=context,
        session_calls=session_calls,
    )
