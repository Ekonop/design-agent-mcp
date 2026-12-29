"""Reference analysis helpers: URL fetching, visual-cue extraction, knowledge-base fallback."""

from __future__ import annotations

import html as html_lib
import ipaddress
import os
import re
import socket
import time
from collections import Counter
from typing import Literal
from urllib.parse import urljoin, urlparse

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

# Default indigo / purple / blue / pink values that make a UI look AI-generated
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

# Valid CSS hex color lengths: 3/4 (with alpha) and 6/8 (with alpha); longest first.
_HEX_BODY = r"(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{4}|[0-9a-fA-F]{3})"
HEX_COLOR_RE = re.compile(r"#(" + _HEX_BODY + r")\b")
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
    r"position\s*:\s*(?:fixed|sticky)[^}{]{0,240}?\bbottom\b"
    r"|\bbottom-(?:nav|bar|sheet|tab)\b"
    r"|\bfab\b"
    r"|\bfloating[-_ ]action\b"
    r"|\bfixed\s+bottom\b",
    re.IGNORECASE,
)
EMOJI_RE = re.compile(
    "[" "\U0001F300-\U0001FAFF" "\U00002700-\U000027BF" "\U0001F000-\U0001F2FF" "\u2600-\u26FF" "]"
)

# Spacing values explicitly labelled as spacing in prose ("16px margins", "padding of 12px", "8px gaps")
_DESCRIBED_SPACING_RE = re.compile(
    r"(?:margins?|paddings?|gaps?|spacing|insets?|grids?)\s*(?:of|is|are|:|=)?\s*(\d+(?:\.\d+)?)\s*(?:px|pt|dp)\b"
    r"|(\d+(?:\.\d+)?)\s*(?:px|pt|dp)\s+(?:\w+\s+){0,2}?(?:margins?|paddings?|gaps?|spacing|insets?|grids?)\b"
    r"|(\d+(?:\.\d+)?)\s*(?:px|pt|dp)\s+between\b",
    re.IGNORECASE,
)

# Font sizes explicitly tied to type words in prose ("titles (28px bold)", "body 16px", "16px body")
_FONT_SIZE_WORDS = r"(?:fonts?|text|type|titles?|headings?|subtitles?|captions?|labels?|body)"
_SIZE_TOKEN = r"\d+(?:\.\d+)?\s*(?:px|pt|dp|rem)\b"
_DESCRIBED_FONT_SIZE_RE = re.compile(
    rf"\b{_FONT_SIZE_WORDS}\b[^.;\n]{{0,24}}?{_SIZE_TOKEN}(?:\s*(?:and|/)\s*{_SIZE_TOKEN})*"
    rf"|{_SIZE_TOKEN}\s+(?:\w+\s+){{0,1}}{_FONT_SIZE_WORDS}\b",
    re.IGNORECASE,
)
_FONT_SIZE_TOKEN_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(px|pt|dp|rem)\b", re.IGNORECASE)

# Negation-aware matching: phrases like "no gradients" / "instead of shadows" must not read as a trait.
_NEGATABLE_TERMS = (
    r"gradients?|градиент\w*|glassmorphism|glass|frosted|backdrop[-\s]?blur|blur|"
    r"shadows?|glows?|glowing|purple|indigo|violet|lavender|pink|"
    r"symmetr(?:y|ical|ically|ic)|centered|centred|"
    r"bold|heavy|serifs?|sans(?:[-\s]serif)?|"
    r"pure\s+black|pure\s+white|black|white|emojis?|cards?|accents?(?:\s+colou?rs?)?"
)
_NEGATION_PREFIX = (
    r"(?:does|do)\s+not\s+(?:use|add|want)|doesn'?t\s+(?:use|add|want)|don'?t\s+(?:use|add|want)|"
    r"never\s+(?:use|add)|instead\s+of|rather\s+than|free\s+of|without|avoid(?:s|ing)?|zero|no|not"
)
_NEGATED_RE = re.compile(
    r"\b(?:" + _NEGATION_PREFIX + r")\b(?:\W+[\w-]+){0,1}?\W+(?:" + _NEGATABLE_TERMS + r")\b"
    r"(?:\s+(?:and|or)\s+(?:\w+\s+){0,1}(?:" + _NEGATABLE_TERMS + r")\b)*",
    re.IGNORECASE,
)

MAX_HTML_BYTES = 600_000
MAX_REDIRECTS = 5
REQUEST_HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; DesignAgentMCP/1.0; +local)",
    "Accept": "text/html,application/xhtml+xml,text/css;q=0.9,*/*;q=0.5",
}

ALLOW_PRIVATE_URLS_ENV = "DESIGN_AGENT_ALLOW_PRIVATE_URLS"


class BlockedUrlError(Exception):
    """Raised when a URL target is disallowed before any network request is made."""


# ---------------------------------------------------------------------------
# Low-level extraction helpers
# ---------------------------------------------------------------------------


def normalize_hex(value: str) -> str:
    """Normalize #rgb, #rgba, #rrggbb and #rrggbbaa to lowercase #rrggbb (alpha dropped)."""
    value = value.lower().lstrip("#")
    if len(value) == 8:
        value = value[:6]
    elif len(value) == 4:
        value = value[:3]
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


def hex_luminance(color: str) -> float | None:
    """Perceived brightness 0-255 of a hex color, or None when the value is not a valid color."""
    color = normalize_hex(color)
    if len(color) != 7:
        return None
    try:
        r, g, b = (int(color[i : i + 2], 16) for i in (1, 3, 5))
    except ValueError:
        return None
    return 0.299 * r + 0.587 * g + 0.114 * b


def extract_px_values(text: str) -> list[int]:
    values: list[int] = []
    for match in PX_VALUE_RE.finditer(text or ""):
        try:
            values.append(round(float(match.group(1))))
        except ValueError:
            continue
    return values


def extract_described_spacing(text: str) -> list[int]:
    """Spacing values explicitly labelled as margin/padding/gap/spacing in prose (never font sizes)."""
    values: list[int] = []
    for g1, g2, g3 in _DESCRIBED_SPACING_RE.findall(text or ""):
        raw = g1 or g2 or g3
        if raw:
            values.append(round(float(raw)))
    return [v for v in values if 3 <= v <= 64]


def _font_size_to_px(number: str, unit: str) -> float | None:
    try:
        value = float(number)
    except ValueError:
        return None
    unit = unit.lower()
    if unit == "rem":
        value *= 16
    elif unit == "pt":
        value *= 1.333
    return value


def extract_described_font_sizes(text: str) -> list[int]:
    """Font sizes tied to type words in prose ("titles (28px bold)", "body 16px and 18px")."""
    values: list[int] = []
    for chunk in _DESCRIBED_FONT_SIZE_RE.findall(text or ""):
        for number, unit in _FONT_SIZE_TOKEN_RE.findall(chunk):
            value = _font_size_to_px(number, unit)
            if value is not None and 8 <= value <= 96:
                values.append(round(value))
    return values


def strip_negated(text: str) -> str:
    """Remove negated trait mentions ("no gradients", "instead of shadows") before cue matching."""
    return _NEGATED_RE.sub(" ", text or "")


def _alias_matches(alias: str, lower: str) -> bool:
    """Short alphanumeric aliases ("fab", "no radius") must match whole words, not substrings."""
    if len(alias) <= 4 and alias.isalnum():
        return re.search(rf"\b{re.escape(alias)}\b", lower) is not None
    return alias in lower


def match_visual_cues(text: str) -> list[str]:
    """Return canonical visual-cue labels matched in free text."""
    lower = (text or "").lower()
    found: list[str] = []
    for label, aliases in VISUAL_CUES.items():
        if any(_alias_matches(alias.lower(), lower) for alias in aliases):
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
        r"background(?:-color)?\s*:\s*#(" + _HEX_BODY + r")\b",
        html,
        flags=re.IGNORECASE,
    )
    if not bgs:
        return None
    luminances = [lum for bg in bgs if (lum := hex_luminance("#" + bg)) is not None]
    if not luminances:
        return None
    dark = sum(1 for lum in luminances if lum < 90)
    return dark * 2 >= len(luminances)


def _extract_meta(html: str) -> str:
    """Collect description / og / theme-color meta content, regardless of attribute order."""
    parts: list[str] = []
    for tag in re.findall(r"<meta\b[^>]*>", html, flags=re.IGNORECASE):
        attrs: dict[str, str] = {}
        for name, dq, sq, bare in re.findall(
            r"""([\w:-]+)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'>]+))""", tag
        ):
            attrs[name.lower()] = dq or sq or bare
        key = (attrs.get("name") or attrs.get("property") or "").lower()
        if key in ("description", "og:title", "og:description", "theme-color") and attrs.get("content"):
            parts.append(attrs["content"])
    return " ".join(parts)


def _redact_credentials(text: str) -> str:
    """Strip userinfo (user:pass@) from any URLs embedded in an error message."""
    return re.sub(r"(https?://)[^/\s@]+@", r"\1", text or "")


# ---------------------------------------------------------------------------
# URL analysis
# ---------------------------------------------------------------------------


def _normalize_url(url: str) -> str:
    url = url.strip()
    if "://" not in url:
        url = "https://" + url
    return url


def _allow_private_urls() -> bool:
    return os.getenv(ALLOW_PRIVATE_URLS_ENV, "").strip().lower() in {"1", "true", "yes", "on"}


def _is_blocked_ip(address: str) -> bool:
    """True for loopback, private, link-local and other non-public addresses."""
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return True
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return not ip.is_global or ip.is_multicast


def _validate_url_target(url: str) -> None:
    """Reject non-http(s) URLs and hosts resolving to non-public addresses.

    Every redirect hop is validated again by ``_fetch_page``. Set
    ``DESIGN_AGENT_ALLOW_PRIVATE_URLS=1`` to allow loopback / private hosts (local testing).
    """
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise BlockedUrlError("URL must be an absolute http(s) address")
    host = parsed.hostname
    if not host:
        raise BlockedUrlError("URL has no host")
    try:
        port = parsed.port
    except ValueError as exc:
        raise BlockedUrlError("URL has an invalid port") from exc
    if _allow_private_urls():
        return
    port = port or (443 if parsed.scheme == "https" else 80)
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except (OSError, UnicodeError) as exc:
        raise BlockedUrlError(f"could not resolve host {host!r}") from exc
    addresses = {str(info[4][0]).split("%")[0] for info in infos}
    for address in addresses:
        if _is_blocked_ip(address):
            raise BlockedUrlError(
                f"host {host!r} resolves to a non-public address ({address}); "
                f"set {ALLOW_PRIVATE_URLS_ENV}=1 to allow local references"
            )


def _fetch_page(url: str, timeout: float, deadline: float | None = None) -> tuple[str, str]:
    """Fetch a URL with a size cap, validating every redirect hop against non-public addresses.

    ``deadline`` (a ``time.monotonic()`` value) caps the whole redirect chain, not just one hop.
    """
    current = url
    for _hop in range(MAX_REDIRECTS + 1):
        _validate_url_target(current)
        hop_timeout = timeout
        if deadline is not None:
            remaining = deadline - time.monotonic()
            if remaining <= 0.1:
                raise BlockedUrlError("URL fetch time budget exhausted")
            hop_timeout = min(timeout, remaining)
        with requests.get(
            current, headers=REQUEST_HEADERS, timeout=hop_timeout, stream=True, allow_redirects=False
        ) as resp:
            if resp.status_code in (301, 302, 303, 307, 308):
                location = resp.headers.get("location")
                if not location:
                    raise requests.HTTPError(f"redirect without Location header ({resp.status_code})")
                current = urljoin(current, location)
                continue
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
            match = re.search(r"""charset\s*=\s*["']?([\w-]+)""", content_type)
            encoding = match.group(1) if match else (resp.encoding or "utf-8")
            try:
                text = raw.decode(encoding, errors="replace")
            except LookupError:
                text = raw.decode("utf-8", errors="replace")
            return str(resp.url), text
    raise BlockedUrlError(f"too many redirects (max {MAX_REDIRECTS})")


def analyze_url(url: str, timeout: float = 8.0, deadline: float | None = None) -> ReferenceResult:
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
        final_url, html = _fetch_page(normalized, timeout, deadline)
    except BlockedUrlError as exc:
        return ReferenceResult(
            source=url,
            kind="url",
            status="fetch_failed",
            notes=f"URL blocked: {exc}. Use a text description of the app instead.",
        )
    except requests.RequestException as exc:
        return ReferenceResult(
            source=url,
            kind="url",
            status="fetch_failed",
            notes=f"Could not fetch page ({type(exc).__name__}: {_redact_credentials(str(exc))}). Use a text description of the app instead.",
        )
    except Exception as exc:  # defensive: never crash the tool on a page
        return ReferenceResult(
            source=url,
            kind="url",
            status="fetch_failed",
            notes=f"Could not analyse page ({type(exc).__name__}: {_redact_credentials(str(exc))}). Use a text description instead.",
        )

    text = _strip_html(html)
    title = ""
    title_match = re.search(r"<title[^>]*>(.*?)</title>", html, flags=re.IGNORECASE | re.DOTALL)
    if title_match:
        title = re.sub(r"\s+", " ", html_lib.unescape(title_match.group(1))).strip()[:120]
    meta = _extract_meta(html)

    # Colors & theme
    color_counts = Counter(extract_hex_colors(html))
    top_colors = [color for color, _ in color_counts.most_common(6)]
    bg_dark = _background_is_dark(html)
    dark_mode = bool(bg_dark) if bg_dark is not None else _media_query_dark(html)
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
    keywords = match_visual_cues(strip_negated(cue_text))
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
    clean = strip_negated(description)
    label = description.strip()[:70] + ("..." if len(description.strip()) > 70 else "")
    keywords = match_visual_cues(clean)
    colors = extract_hex_colors(clean)
    spacing_values = extract_described_spacing(clean)
    font_sizes = extract_described_font_sizes(clean)

    spacing = None
    if spacing_values:
        distinct = sorted(set(spacing_values))
        spacing = "explicit values: " + ", ".join(f"{v}px" for v in distinct[:6])

    typography_parts: list[str] = []
    lower = clean.lower()
    if any(word in lower for word in ("bold", "heavy", "жирн", "крупн")):
        typography_parts.append("bold/heavy headings")
    if "serif" in lower or "засечк" in lower:
        typography_parts.append("serif display")
    if any(word in lower for word in ("sans", "grotesk", "inter", "roboto", "sf pro")):
        typography_parts.append("sans-serif UI")
    if font_sizes:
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
    status: Literal["analyzed", "fetch_failed", "fallback"] = "analyzed",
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
    """Distil concrete constraints from analysis results, preserving order (the caller caps the list)."""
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
    return constraints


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
