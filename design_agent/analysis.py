"""Reference analysis helpers: URL fetching, visual-cue extraction, knowledge-base fallback."""

from __future__ import annotations

import html as html_lib
import re
from collections import Counter
from urllib.parse import urlparse

import requests

from .knowledge import CATEGORY_PROFILES, STYLE_PROFILES
from .models import ReferenceResult

# ---------------------------------------------------------------------------
# Visual cue dictionary (English + a few Russian aliases)
# ---------------------------------------------------------------------------

VISUAL_CUES: dict[str, tuple[str, ...]] = {
    "dark mode": ("dark mode", "dark theme", "dark ui", "black background", "тёмная тема", "темная тема", "тёмный фон"),
    "light mode": ("light mode", "light theme", "white background", "светлая тема"),
    "minimal / lots of whitespace": ("minimal", "whitespace", "clean layout", "airy", "spacious", "минимализм", "много воздуха"),
    "bold typography": ("bold typography", "bold type", "bold headline", "large headline", "heavy weight", "крупный шрифт", "жирный шрифт"),
    "rounded corners": ("rounded corner", "rounded corners", "rounded buttons", "pill button", "corner radius", "скруглён", "скруглен"),
    "sharp corners": ("sharp corners", "square corners", "no radius", "0 radius", "острые углы"),
    "high contrast": ("high contrast", "high-contrast", "stark contrast", "контраст"),
    "muted palette": ("muted palette", "muted colors", "muted colours", "desaturated", "earthy", "приглушён", "приглушен"),
    "single accent color": ("accent color", "one accent", "single accent", "accent colour", "акцентн"),
    "bottom navigation": ("bottom nav", "bottom navigation", "bottom tab", "tab bar at bottom", "нижняя навигация", "нижнее меню"),
    "bottom primary action": ("bottom button", "bottom cta", "sticky bottom", "button at the bottom", "fab", "floating action", "кнопка снизу"),
    "asymmetric layout": ("asymmetric", "bento", "masonry", "editorial grid", "асимметр"),
    "card grid": ("card grid", "cards", "card-based", "tiles", "карточк"),
    "flat design": ("flat design", "no shadows", "flat ui", "плоский"),
    "depth via borders": ("hairline border", "1px border", "borders instead of shadows", "dividers", "обводк"),
    "gradient": ("gradient", "градиент"),
    "glassmorphism": ("glassmorphism", "frosted glass", "glass effect", "backdrop blur", "стекл", "блюр"),
    "neubrutalism": ("neubrutalism", "neo-brutalism", "brutalist", "thick border", "hard shadow", "необрутал"),
    "serif display": ("serif", "editorial type", "с засечками"),
    "sans-serif": ("sans-serif", "sans serif", "grotesk", "inter font", "sf pro", "roboto"),
}

# Constraints implied by detected visual cues
KEYWORD_CONSTRAINTS: dict[str, str] = {
    "dark mode": "Use a dark-first palette with 3 surface tones and no pure #000",
    "light mode": "Use a warm off-white canvas (#F7F7F5) instead of pure white; body text >= 4.5:1 contrast",
    "minimal / lots of whitespace": "Generous whitespace: 20-24 px screen margins and 24-32 px between sections",
    "bold typography": "Strong type contrast: 28-32 px bold section titles against 13-15 px body text",
    "rounded corners": "Consistent corner radius on interactive elements (12-16 px)",
    "sharp corners": "0-4 px radii throughout; no mixed sharp/rounded language",
    "high contrast": "Body text >= 4.5:1 and UI components >= 3:1 contrast",
    "muted palette": "Muted desaturated surfaces; accent reserved for interactive state",
    "single accent color": "One accent color for primary actions and active states only",
    "bottom navigation": "Bottom navigation bar for top-level destinations; thumb-zone only",
    "bottom primary action": "Sticky bottom primary button >= 48 px tall above the safe area",
    "asymmetric layout": "Asymmetric grid (e.g. 2:1 spans) instead of equal card rows",
    "card grid": "Limit cards to distinct tappable items; no nested cards",
    "flat design": "Flat surfaces with 1 px hairline borders instead of shadows",
    "depth via borders": "Use 1 px borders and surface steps for depth; no glows",
    "gradient": "Avoid decorative gradients; if needed, keep to a single hue and low contrast",
    "glassmorphism": "Replace glass blur with opaque elevated surfaces",
    "neubrutalism": "Thick 2-3 px borders and hard offset shadows; no soft blur",
    "serif display": "Editorial serif for display headings paired with a neutral sans for UI",
    "sans-serif": "Neutral grotesk/sans UI font; max 2 weights",
}

# Default indigo / purple / blue values that make a UI look AI-generated
AI_DEFAULT_COLORS: dict[str, str] = {
    "#6366f1": "Indigo-500 (default AI accent)",
    "#8b5cf6": "Violet-500 (default AI accent)",
    "#a855f7": "Purple-500 (default AI accent)",
    "#7c3aed": "Violet-600 (default AI accent)",
    "#4f46e5": "Indigo-600 (default AI accent)",
    "#667eea": "Indigo-400 (classic AI gradient start)",
    "#764ba2": "Purple-500 (classic AI gradient end)",
    "#3b82f6": "Blue-500 (framework default blue)",
    "#2563eb": "Blue-600 (framework default blue)",
    "#ec4899": "Pink-500",
}

HEX_COLOR_RE = re.compile(r"#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b")
PX_VALUE_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:px|pt|dp)\b", re.IGNORECASE)
GRADIENT_RE = re.compile(r"(?:linear|radial|conic)-gradient", re.IGNORECASE)
SHADOW_RE = re.compile(r"box-shadow\s*:\s*([^;}{]+)", re.IGNORECASE)
RADIUS_RE = re.compile(r"border-radius\s*:\s*([^;}{]+)", re.IGNORECASE)
FONT_FAMILY_RE = re.compile(r"font-family\s*:\s*([^;}{]+)", re.IGNORECASE)
FONT_SIZE_RE = re.compile(r"font-size\s*:\s*([0-9.]+)\s*(px|rem|pt)", re.IGNORECASE)
FONT_WEIGHT_RE = re.compile(r"font-weight\s*:\s*(\d{3}|bold|normal)", re.IGNORECASE)
SPACING_DECL_RE = re.compile(
    r"(?:padding|padding-(?:top|right|bottom|left)|margin|margin-(?:top|right|bottom|left)|gap|row-gap|column-gap)\s*:\s*([^;}{]+)",
    re.IGNORECASE,
)
BACKDROP_RE = re.compile(r"backdrop-filter\s*:\s*([^;}{]+)", re.IGNORECASE)
FIXED_BOTTOM_RE = re.compile(
    r"position\s*:\s*fixed[^}{]{0,240}bottom|bottom[-_\w]*\s*[:=]|(?:fixed|sticky)[\w-]*bottom|bottom-(?:nav|bar|sheet|tab)|fab|floating[-_]action",
    re.IGNORECASE,
)
EMOJI_RE = re.compile(
    "[" "\U0001F300-\U0001FAFF" "\U00002700-\U000027BF" "\U0001F000-\U0001F2FF" "\u2600-\u26FF" "]"
)

MAX_HTML_BYTES = 600_000
REQUEST_HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; DesignAgentMCP/1.0; +local)",
    "Accept": "text/html,application/xhtml+xml,text/css;q=0.9,*/*;q=0.5",
}


# ---------------------------------------------------------------------------
# Low-level extraction helpers
# ---------------------------------------------------------------------------


def normalize_hex(value: str) -> str:
    value = value.lower().lstrip("#")
    if len(value) == 3:
        value = "".join(ch * 2 for ch in value)
    return "#" + value


def extract_hex_colors(text: str) -> list[str]:
    """Normalized hex colors in order of first appearance (deduplicated)."""
    seen: list[str] = []
    for match in HEX_COLOR_RE.finditer(text or ""):
        color = normalize_hex(match.group(1))
        if color not in seen:
            seen.append(color)
    return seen


def hex_luminance(color: str) -> float:
    """Perceived brightness 0-255 of a #rrggbb color."""
    color = normalize_hex(color)
    r, g, b = (int(color[i : i + 2], 16) for i in (1, 3, 5))
    return 0.299 * r + 0.587 * g + 0.114 * b


def extract_px_values(text: str) -> list[int]:
    values: list[int] = []
    for match in PX_VALUE_RE.finditer(text or ""):
        try:
            values.append(round(float(match.group(1))))
        except ValueError:
            continue
    return values


def match_visual_cues(text: str) -> list[str]:
    """Return canonical visual-cue labels matched in free text."""
    lower = (text or "").lower()
    found: list[str] = []
    for label, aliases in VISUAL_CUES.items():
        if any(alias in lower for alias in aliases):
            found.append(label)
    return found


def _strip_html(html: str) -> str:
    cleaned = re.sub(r"<(script|style|noscript)[^>]*>.*?</\1>", " ", html, flags=re.IGNORECASE | re.DOTALL)
    cleaned = re.sub(r"<[^>]+>", " ", cleaned)
    cleaned = html_lib.unescape(cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def _media_query_dark(html: str) -> bool:
    return bool(re.search(r"prefers-color-scheme\s*:\s*dark", html, re.IGNORECASE))


def _background_is_dark(html: str) -> bool | None:
    bgs = re.findall(
        r"background(?:-color)?\s*:\s*(#[0-9a-fA-F]{3,6})",
        html,
        flags=re.IGNORECASE,
    )
    if not bgs:
        return None
    dark = sum(1 for bg in bgs if hex_luminance(bg) < 90)
    return dark * 2 >= len(bgs)


# ---------------------------------------------------------------------------
# URL analysis
# ---------------------------------------------------------------------------


def _normalize_url(url: str) -> str:
    url = url.strip()
    if "://" not in url:
        url = "https://" + url
    return url


def _fetch_page(url: str, timeout: float) -> tuple[str, str]:
    """Fetch a URL with a size cap. Returns (final_url, text)."""
    with requests.get(url, headers=REQUEST_HEADERS, timeout=timeout, stream=True, allow_redirects=True) as resp:
        resp.raise_for_status()
        chunks: list[bytes] = []
        total = 0
        for chunk in resp.iter_content(chunk_size=65536):
            if not chunk:
                continue
            chunks.append(chunk)
            total += len(chunk)
            if total >= MAX_HTML_BYTES:
                break
        raw = b"".join(chunks)
        content_type = resp.headers.get("content-type", "")
        match = re.search(r"charset=([\w-]+)", content_type)
        encoding = match.group(1) if match else (resp.encoding or "utf-8")
        try:
            text = raw.decode(encoding, errors="replace")
        except LookupError:
            text = raw.decode("utf-8", errors="replace")
        return str(resp.url), text


def analyze_url(url: str, timeout: float = 8.0) -> ReferenceResult:
    """Fetch a URL and extract concrete UI patterns from its HTML/CSS."""
    normalized = _normalize_url(url)
    parsed = urlparse(normalized)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return ReferenceResult(
            source=url,
            kind="url",
            status="fetch_failed",
            notes="Invalid URL. Expected an http(s) address, e.g. https://example.com.",
        )

    try:
        final_url, html = _fetch_page(normalized, timeout)
    except requests.RequestException as exc:
        return ReferenceResult(
            source=url,
            kind="url",
            status="fetch_failed",
            notes=f"Could not fetch page ({type(exc).__name__}: {exc}). Use a text description of the app instead.",
        )
    except Exception as exc:  # defensive: never crash the tool on a page
        return ReferenceResult(
            source=url,
            kind="url",
            status="fetch_failed",
            notes=f"Could not analyse page ({type(exc).__name__}: {exc}). Use a text description instead.",
        )

    text = _strip_html(html)
    title = ""
    title_match = re.search(r"<title[^>]*>(.*?)</title>", html, flags=re.IGNORECASE | re.DOTALL)
    if title_match:
        title = re.sub(r"\s+", " ", html_lib.unescape(title_match.group(1))).strip()[:120]
    meta = " ".join(
        re.findall(
            r'<meta[^>]+(?:name|property)=["\'](?:description|og:title|og:description|theme-color)["\'][^>]+content=["\']([^"\']+)["\']',
            html,
            flags=re.IGNORECASE,
        )
    )

    # Colors & theme
    color_counts = Counter(extract_hex_colors(html))
    top_colors = [color for color, _ in color_counts.most_common(6)]
    bg_dark = _background_is_dark(html)
    dark_mode = _media_query_dark(html) or bool(bg_dark)
    gradients = len(GRADIENT_RE.findall(html))
    glass = len(BACKDROP_RE.findall(html))
    shadows = SHADOW_RE.findall(html)

    # Radius
    radii: list[int] = []
    for decl in RADIUS_RE.findall(html):
        radii.extend(extract_px_values(decl))
    if radii:
        rounded_px = max(radii)
        if rounded_px >= 8:
            radius_text = f"rounded corners (~{rounded_px} px max radius)"
        else:
            radius_text = f"mostly sharp corners (~{rounded_px} px radius)"
    else:
        radius_text = None

    # Typography
    families = []
    for decl in FONT_FAMILY_RE.findall(html):
        first = decl.split(",")[0].strip().strip("'\"")
        if first and first.lower() not in ("inherit", "initial", "unset") and first not in families:
            families.append(first)
    weights = [w.lower() for w in FONT_WEIGHT_RE.findall(html)]
    bold_weights = any(w in ("bold",) or (w.isdigit() and int(w) >= 600) for w in weights)
    font_sizes = []
    for size, unit in FONT_SIZE_RE.findall(html):
        try:
            value = float(size)
        except ValueError:
            continue
        if unit.lower() == "rem":
            value *= 16
        elif unit.lower() == "pt":
            value *= 1.333
        if 8 <= value <= 96:
            font_sizes.append(round(value))
    typography_parts: list[str] = []
    if families:
        typography_parts.append("fonts: " + ", ".join(families[:3]))
    if font_sizes:
        distinct_sizes = sorted(set(font_sizes))
        typography_parts.append("sizes: " + ", ".join(f"{s}px" for s in distinct_sizes[:6]))
    if bold_weights:
        typography_parts.append("bold weights (600+) detected")
    typography = "; ".join(typography_parts) or None

    # Spacing
    spacing_values: list[int] = []
    for decl in SPACING_DECL_RE.findall(html):
        spacing_values.extend(extract_px_values(decl))
    spacing_values = [v for v in spacing_values if 2 <= v <= 96]
    spacing = None
    if spacing_values:
        most_common = Counter(spacing_values).most_common(4)
        spacing = "gap/padding values: " + ", ".join(f"{v}px" for v, _ in most_common)

    # Button placement
    button_placement = None
    if FIXED_BOTTOM_RE.search(html):
        button_placement = "fixed/sticky bottom actions or FAB detected (thumb-zone primary action)"

    # Visual keywords
    cue_text = " ".join([title, meta, text[:8000], " ".join(top_colors), " ".join(families[:3])])
    keywords = match_visual_cues(cue_text)
    if dark_mode and "dark mode" not in keywords:
        keywords.append("dark mode")
    if radius_text and "rounded" in radius_text and "rounded corners" not in keywords:
        keywords.append("rounded corners")
    if radius_text and "sharp" in radius_text and "sharp corners" not in keywords:
        keywords.append("sharp corners")
    if gradients and "gradient" not in keywords:
        keywords.append("gradient")
    if glass and "glassmorphism" not in keywords:
        keywords.append("glassmorphism")
    if bold_weights and "bold typography" not in keywords:
        keywords.append("bold typography")
    if button_placement and "bottom primary action" not in keywords:
        keywords.append("bottom primary action")

    color_usage_parts: list[str] = []
    if dark_mode:
        color_usage_parts.append("dark surfaces")
    elif bg_dark is False:
        color_usage_parts.append("light surfaces")
    if top_colors:
        color_usage_parts.append("hex colors: " + ", ".join(top_colors[:5]))
    if gradients:
        color_usage_parts.append(f"{gradients} gradient(s)")
    if glass:
        color_usage_parts.append(f"{glass} backdrop blur(s)")
    if shadows:
        color_usage_parts.append(f"{len(shadows)} box-shadow declaration(s)")
    color_usage = "; ".join(color_usage_parts) or None

    notes_parts = [f"Final URL: {final_url}"]
    if title:
        notes_parts.append(f"Title: {title}")
    if not text:
        notes_parts.append("Page body is mostly client-rendered; extracted patterns come from markup and inline styles.")

    return ReferenceResult(
        source=url,
        kind="url",
        status="analyzed",
        visual_keywords=keywords[:10],
        spacing=spacing,
        typography=typography,
        color_usage=color_usage,
        button_placement=button_placement,
        notes=". ".join(notes_parts),
    )


# ---------------------------------------------------------------------------
# Description analysis
# ---------------------------------------------------------------------------


def analyze_description(description: str, index: int = 1) -> ReferenceResult:
    """Extract UI patterns from a free-text description of a reference app/screen."""
    label = description.strip()[:70] + ("..." if len(description.strip()) > 70 else "")
    keywords = match_visual_cues(description)
    colors = extract_hex_colors(description)
    px_values = extract_px_values(description)

    spacing = None
    if px_values:
        distinct = sorted(set(px_values))
        spacing = "explicit values: " + ", ".join(f"{v}px" for v in distinct[:6])

    typography_parts: list[str] = []
    lower = description.lower()
    if any(word in lower for word in ("bold", "heavy", "жирн", "крупн")):
        typography_parts.append("bold/heavy headings")
    if "serif" in lower or "засечк" in lower:
        typography_parts.append("serif display")
    if any(word in lower for word in ("sans", "grotesk", "inter", "roboto", "sf pro")):
        typography_parts.append("sans-serif UI")
    if re.search(r"\d+\s*(?:px|pt|dp)", lower):
        font_sizes = [int(v) for v in re.findall(r"(\d+)\s*(?:px|pt|dp)", lower)]
        typography_parts.append("sizes: " + ", ".join(f"{v}px" for v in sorted(set(font_sizes))[:6]))
    typography = "; ".join(typography_parts) or None

    color_parts: list[str] = []
    if any(cue in keywords for cue in ("dark mode", "light mode", "muted palette", "high contrast", "single accent color", "gradient", "glassmorphism")):
        color_parts.append("; ".join(k for k in keywords if k in ("dark mode", "light mode", "muted palette", "high contrast", "single accent color", "gradient", "glassmorphism")))
    if colors:
        color_parts.append("hex colors: " + ", ".join(colors[:5]))
    color_usage = "; ".join(color_parts) or None

    button_placement = None
    if any(cue in keywords for cue in ("bottom primary action", "bottom navigation")):
        button_placement = "bottom thumb zone (bottom button / tab bar / FAB)"
    elif any(word in lower for word in ("top right", "top-right", "header action", "in the header")):
        button_placement = "top-right header action"
    elif "center" in lower or "centered" in lower or "по центру" in lower:
        button_placement = "centered"

    notes_parts = []
    if EMOJI_RE.search(description):
        notes_parts.append("contains emoji")
    if colors:
        ai_hits = [c for c in colors if c in AI_DEFAULT_COLORS]
        if ai_hits:
            notes_parts.append("uses common default accent(s): " + ", ".join(ai_hits))

    return ReferenceResult(
        source=label or f"description {index}",
        kind="description",
        status="analyzed",
        visual_keywords=keywords,
        spacing=spacing,
        typography=typography,
        color_usage=color_usage,
        button_placement=button_placement,
        notes="; ".join(notes_parts) or None,
    )


# ---------------------------------------------------------------------------
# Knowledge base
# ---------------------------------------------------------------------------


def knowledge_base_results(
    category: str,
    status: str = "analyzed",
    limit: int = 3,
) -> list[ReferenceResult]:
    """Return style-profile suggestions for a category (no network needed)."""
    profile = CATEGORY_PROFILES.get(category, CATEGORY_PROFILES["default"])
    ordered: list[str] = []
    recommended = profile.get("recommended_style")
    if recommended in STYLE_PROFILES:
        ordered.append(recommended)
    for name, style in STYLE_PROFILES.items():
        if category in style.get("best_for", []) and name not in ordered:
            ordered.append(name)
    for common in ("Apple Human Interface Guidelines", "Material Design 3"):
        if common not in ordered:
            ordered.append(common)

    results: list[ReferenceResult] = []
    for name in ordered[:limit]:
        style = STYLE_PROFILES[name]
        results.append(
            ReferenceResult(
                source=name,
                kind="knowledge_base",
                status=status,
                visual_keywords=list(style["keywords"]),
                spacing=style["spacing"],
                typography=style["typography"],
                color_usage=style["color_usage"],
                button_placement=style["button_placement"],
                notes=style["description"],
            )
        )
    return results


def profile_constraints(profile_names: list[str]) -> list[str]:
    constraints: list[str] = []
    for name in profile_names:
        style = STYLE_PROFILES.get(name)
        if not style:
            continue
        for item in style.get("constraints", []):
            if item not in constraints:
                constraints.append(item)
    return constraints


def infer_constraints(results: list[ReferenceResult]) -> list[str]:
    """Distil concrete constraints from analysis results, preserving order."""
    constraints: list[str] = []
    for result in results:
        if result.kind == "knowledge_base":
            for item in profile_constraints([result.source]):
                if item not in constraints:
                    constraints.append(item)
        for keyword in result.visual_keywords:
            constraint = KEYWORD_CONSTRAINTS.get(keyword)
            if constraint and constraint not in constraints:
                constraints.append(constraint)
    return constraints[:10]


# ---------------------------------------------------------------------------
# Category detection
# ---------------------------------------------------------------------------


def match_category(text: str) -> str:
    """Pick the best-matching category key for free text."""
    lower = (text or "").lower()
    scores: dict[str, int] = {}
    for key, profile in CATEGORY_PROFILES.items():
        if key == "default":
            continue
        hits = 0
        if key in lower:
            hits += 2
        for keyword in profile.get("keywords", []):
            if keyword and keyword in lower:
                hits += 1
        if hits:
            scores[key] = hits
    if not scores:
        return "default"
    return max(scores, key=lambda key: scores[key])


def resolve_category(explicit: str | None, text: str) -> str:
    """Resolve an explicit category hint against the knowledge base, else detect from text."""
    if explicit:
        raw = explicit.strip().lower()
        if raw in CATEGORY_PROFILES:
            return raw
        detected = match_category(raw)
        if detected != "default":
            return detected
    return match_category(text)
