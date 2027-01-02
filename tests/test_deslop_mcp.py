"""Tests for the deslop MCP server core logic."""

from __future__ import annotations

import os
import socket
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import requests

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from deslop_mcp import analysis, core
from deslop_mcp.knowledge import CATEGORY_PROFILES, STYLE_PROFILES
from deslop_mcp.models import ScreenScore


class BriefTests(unittest.TestCase):
    def setUp(self) -> None:
        core.reset_session()

    def test_brief_for_expense_tracker(self) -> None:
        brief = core.create_design_brief("an expense tracker for freelancers")

        self.assertEqual(brief.category, "finance")
        self.assertEqual(brief.category_label, CATEGORY_PROFILES["finance"]["label"])
        self.assertTrue(brief.app_name)
        self.assertIn("freelancer", brief.target_audience.lower())
        self.assertGreaterEqual(len(brief.core_screens), 3)
        self.assertLessEqual(len(brief.core_screens), 5)
        for screen in brief.core_screens:
            self.assertTrue(screen.name)
            self.assertTrue(screen.primary_action)
        self.assertGreaterEqual(len(brief.design_constraints), 3)
        self.assertGreaterEqual(len(brief.reference_apps), 3)
        self.assertEqual(brief.recommended_style, CATEGORY_PROFILES["finance"]["recommended_style"])
        self.assertIn(brief.recommended_style, STYLE_PROFILES)

    def test_brief_is_deterministic(self) -> None:
        first = core.create_design_brief("a habit tracker")
        core.reset_session()
        second = core.create_design_brief("a habit tracker")
        self.assertEqual(first.app_name, second.app_name)
        self.assertEqual(first.category, "habits")

    def test_brief_rejects_empty_idea(self) -> None:
        with self.assertRaises(ValueError):
            core.create_design_brief("   ")

    def test_reference_list(self) -> None:
        result = core.generate_reference_list("habit tracker")
        self.assertEqual(result.category, "habits")
        self.assertGreaterEqual(len(result.apps), 3)
        self.assertLessEqual(len(result.apps), 5)
        self.assertTrue(result.why)

    def test_reference_list_rejects_blank_idea(self) -> None:
        with self.assertRaises(ValueError):
            core.generate_reference_list("   ")

    def test_reference_list_accepts_explicit_category(self) -> None:
        result = core.generate_reference_list("something unrelated", category="finance")
        self.assertEqual(result.category, "finance")
        self.assertEqual(result.apps, CATEGORY_PROFILES["finance"]["reference_apps"][:5])


class ReferenceTests(unittest.TestCase):
    def setUp(self) -> None:
        core.reset_session()

    def test_analyze_descriptions_offline(self) -> None:
        result = core.analyze_references(
            descriptions=[
                "Dark-first dashboard, rounded corners, bottom FAB, bold typography, one accent color, asymmetric grid"
            ]
        )
        self.assertEqual(len(result.results), 1)
        self.assertEqual(result.results[0].kind, "description")
        self.assertTrue(result.results[0].visual_keywords)
        self.assertTrue(result.inferred_constraints)
        self.assertTrue(result.style_profiles)
        self.assertIn("description", result.summary)
        self.assertFalse(any(r.kind == "knowledge_base" for r in result.results))

    def test_no_inputs_uses_knowledge_base(self) -> None:
        result = core.analyze_references()
        self.assertTrue(result.results)
        self.assertTrue(all(r.kind == "knowledge_base" for r in result.results))
        self.assertTrue(result.inferred_constraints)
        self.assertGreaterEqual(len(result.style_profiles), 1)

    def test_invalid_url_fails_gracefully_with_fallback(self) -> None:
        result = core.analyze_references(urls=["not a valid url :: ??", "ftp://example.com/file"])
        failed = [r for r in result.results if r.kind == "url" and r.status == "fetch_failed"]
        self.assertEqual(len(failed), 2)
        fallback = [r for r in result.results if r.status == "fallback"]
        self.assertTrue(fallback, "knowledge base fallback should be included when every URL fails")
        self.assertTrue(result.inferred_constraints)

    def test_explicit_category_resolves_style(self) -> None:
        result = core.analyze_references(descriptions=["Clean layout with lots of whitespace"], category="habits")
        self.assertEqual(result.style_profiles[0], CATEGORY_PROFILES["habits"]["recommended_style"])

    def test_mixed_sources_do_not_add_kb_fallback(self) -> None:
        with patch.dict(os.environ, {"DESLOP_ALLOW_PRIVATE_URLS": ""}):
            result = core.analyze_references(
                urls=["http://127.0.0.1:9/"],
                descriptions=["Dark dashboard, bottom navigation, bold typography, rounded corners"],
            )
        self.assertTrue(any(r.kind == "url" and r.status == "fetch_failed" for r in result.results))
        self.assertTrue(any(r.kind == "description" and r.status == "analyzed" for r in result.results))
        self.assertFalse(any(r.kind == "knowledge_base" for r in result.results))

    def test_description_typography_ignores_spacing_values(self) -> None:
        result = core.analyze_references(
            descriptions=["Bottom nav, 24px margins, 48px tall button, body 16px, titles 28px bold"]
        )
        first = result.results[0]
        self.assertIn("sizes: 16px, 28px", first.typography or "")

    def test_description_negated_accent_color_is_ignored(self) -> None:
        result = analysis.analyze_description("Dark layout, bold 28px titles, 16px body, no #6366f1 accent")
        self.assertNotIn("uses common default accent", result.notes or "")


class ParsingTests(unittest.TestCase):
    def test_hex_normalization_handles_alpha_forms(self) -> None:
        self.assertEqual(analysis.normalize_hex("#abc"), "#aabbcc")
        self.assertEqual(analysis.normalize_hex("#abcd"), "#aabbcc")
        self.assertEqual(analysis.normalize_hex("#6366f1ff"), "#6366f1")

    def test_extract_hex_colors_includes_alpha_and_short_forms(self) -> None:
        colors = analysis.extract_hex_colors("background: #6366f1ff; accent #1234; text #fff")
        self.assertEqual(colors, ["#6366f1", "#112233", "#ffffff"])

    def test_hex_luminance_rejects_invalid_values(self) -> None:
        self.assertIsNone(analysis.hex_luminance("#12345"))
        self.assertIsNone(analysis.hex_luminance("not-a-color"))
        self.assertIsNotNone(analysis.hex_luminance("#0F1115"))

    def test_background_detection_survives_short_alpha_hex(self) -> None:
        self.assertTrue(analysis._background_is_dark("body { background: #1234; }"))

    def test_described_spacing_only_reads_spacing_phrases(self) -> None:
        values = analysis.extract_described_spacing("Titles 38px bold, body 15px, 16px margins, 12 px between cards")
        self.assertEqual(values, [16, 12])
        self.assertEqual(analysis.extract_described_spacing("font sizes 13px and 15px"), [])

    def test_described_spacing_matches_grid_phrasing(self) -> None:
        values = analysis.extract_described_spacing("8px grid, 4/8dp grid, 16pt grid")
        self.assertIn(8, values)
        self.assertIn(16, values)

    def test_described_font_sizes_handle_units_and_lists(self) -> None:
        self.assertEqual(analysis.extract_described_font_sizes("font sizes 13px and 15px"), [13, 15])
        self.assertEqual(analysis.extract_described_font_sizes("display grid with 16px padding"), [])
        self.assertEqual(analysis.extract_described_font_sizes("titles 2rem bold"), [32])

    def test_strip_negated_removes_only_negated_terms(self) -> None:
        cleaned = analysis.strip_negated("Flat surface, no gradients, no glass, no purple, instead of shadows")
        self.assertNotIn("gradient", cleaned.lower())
        self.assertNotIn("glass", cleaned.lower())
        self.assertNotIn("purple", cleaned.lower())
        self.assertNotIn("shadow", cleaned.lower())
        self.assertIn("flat surface", cleaned.lower())
        # A positive mention is preserved
        self.assertIn("gradient", analysis.strip_negated("Purple gradient hero").lower())

    def test_strip_negated_does_not_bridge_unrelated_phrases(self) -> None:
        cleaned = analysis.strip_negated("There is no doubt the gradient is too strong")
        self.assertIn("gradient", cleaned.lower())

    def test_strip_negated_handles_want_and_lists(self) -> None:
        self.assertNotIn("purple", analysis.strip_negated("I don't want a purple gradient").lower())
        cleaned = analysis.strip_negated("Avoid gradients and glass effects").lower()
        self.assertNotIn("gradient", cleaned)
        self.assertNotIn("glass", cleaned)

    def test_short_aliases_use_word_boundaries(self) -> None:
        from deslop_mcp.analysis import match_visual_cues

        self.assertNotIn("bottom primary action", match_visual_cues("fabric store"))
        self.assertIn("bottom primary action", match_visual_cues("add a fab at the bottom"))


class UrlFetchTests(unittest.TestCase):
    def setUp(self) -> None:
        core.reset_session()

    @staticmethod
    def _serve(page: bytes):
        import http.server
        import threading

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802
                status = 404 if self.path == "/missing" else 200
                self.send_response(status)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(page)))
                self.end_headers()
                self.wfile.write(page)

            def log_message(self, *args):  # keep test output quiet
                pass

        server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        return server, port

    def test_analyze_url_with_local_http_server(self) -> None:
        page = (
            b"<!doctype html><html><head><title>Ref App</title>"
            b"<style>\n"
            b"  body { background: #0F1115; color: #F5F5F5; font-family: Inter, sans-serif; }\n"
            b"  .btn { background: #6366f1; border-radius: 12px; padding: 16px; font-weight: 700; }\n"
            b"  .bar { position: fixed; bottom: 0; }\n"
            b"  .hero { background: linear-gradient(180deg, #111111, #0F1115); }\n"
            b"</style></head>"
            b"<body><h1>Dark mode dashboard</h1>"
            b"<p>Bold typography, rounded corners, bottom navigation.</p></body></html>"
        )
        server, port = self._serve(page)
        try:
            with patch.dict(os.environ, {"DESLOP_ALLOW_PRIVATE_URLS": "1"}):
                result = core.analyze_references(urls=[f"http://127.0.0.1:{port}/"])
        finally:
            server.shutdown()
            server.server_close()

        first = result.results[0]
        self.assertEqual(first.kind, "url")
        self.assertEqual(first.status, "analyzed")
        self.assertIn("dark mode", first.visual_keywords)
        self.assertIn("rounded corners", first.visual_keywords)
        self.assertIn("bold typography", first.visual_keywords)
        self.assertIn("gradient", first.visual_keywords)
        self.assertIsNotNone(first.button_placement)
        self.assertIn("Inter", first.typography or "")
        self.assertIsNotNone(first.spacing)
        self.assertTrue(result.inferred_constraints)

    def test_http_error_is_reported_as_fetch_failed(self) -> None:
        server, port = self._serve(b"<html><body>not found</body></html>")
        try:
            with patch.dict(os.environ, {"DESLOP_ALLOW_PRIVATE_URLS": "1"}):
                result = core.analyze_references(urls=[f"http://127.0.0.1:{port}/missing"])
        finally:
            server.shutdown()
            server.server_close()

        first = result.results[0]
        self.assertEqual(first.status, "fetch_failed")
        self.assertIn("Could not fetch page", first.notes or "")

    def test_loopback_blocked_by_default(self) -> None:
        with patch.dict(os.environ, {"DESLOP_ALLOW_PRIVATE_URLS": ""}):
            result = core.analyze_references(urls=["http://127.0.0.1:9/"])
        first = result.results[0]
        self.assertEqual(first.status, "fetch_failed")
        self.assertIn("blocked", (first.notes or "").lower())
        self.assertIn("DESLOP_ALLOW_PRIVATE_URLS", first.notes or "")

    def test_client_rendered_empty_page_falls_back_to_knowledge_base(self) -> None:
        server, port = self._serve(b"<!doctype html><html><body><div id='root'></div></body></html>")
        try:
            with patch.dict(os.environ, {"DESLOP_ALLOW_PRIVATE_URLS": "1"}):
                result = core.analyze_references(urls=[f"http://127.0.0.1:{port}/"])
        finally:
            server.shutdown()
            server.server_close()

        self.assertEqual(result.results[0].status, "analyzed")
        self.assertTrue(any(r.kind == "knowledge_base" and r.status == "fallback" for r in result.results))


class _FakeResponse:
    def __init__(self, status: int, headers: dict[str, str] | None = None, body: bytes = b"", url: str = "https://example.com/"):
        self.status_code = status
        self.headers = headers or {}
        self._body = body
        self.url = url
        self.encoding = "utf-8"

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        return False

    def iter_content(self, chunk_size: int = 65536):
        if self._body:
            yield self._body

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code} Client Error: Not Found for url: {self.url}")


def _public_getaddrinfo(host, port, *args, **kwargs):
    address = "93.184.216.34" if host == "example.com" else host
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (address, port))]


class MockedFetchTests(unittest.TestCase):
    """URL fetching edge cases with requests + DNS mocked out (no network needed)."""

    def setUp(self) -> None:
        core.reset_session()

    def _analyze(self, side_effect):
        with patch.dict(os.environ, {"DESLOP_ALLOW_PRIVATE_URLS": ""}), patch(
            "deslop_mcp.analysis.socket.getaddrinfo", side_effect=_public_getaddrinfo
        ), patch("deslop_mcp.analysis.requests.get", side_effect=side_effect):
            return analysis.analyze_url("https://example.com/")

    def test_redirect_to_private_host_is_blocked_on_second_hop(self) -> None:
        responses = [
            _FakeResponse(302, {"location": "http://169.254.169.254/latest/meta-data/"}),
            _FakeResponse(200, {"content-type": "text/html"}, b"<html>internal</html>"),
        ]
        calls: list[str] = []

        def fake_get(url, **kwargs):
            calls.append(url)
            return responses.pop(0)

        result = self._analyze(fake_get)
        self.assertEqual(result.status, "fetch_failed")
        self.assertIn("blocked", (result.notes or "").lower())
        self.assertEqual(calls, ["https://example.com/"])

    def test_redirect_loop_is_capped(self) -> None:
        calls: list[str] = []

        def fake_get(url, **kwargs):
            calls.append(url)
            return _FakeResponse(302, {"location": "/next"})

        result = self._analyze(fake_get)
        self.assertEqual(result.status, "fetch_failed")
        self.assertIn("redirect", (result.notes or "").lower())
        self.assertEqual(len(calls), analysis.MAX_REDIRECTS + 1)

    def test_redirect_to_public_page_is_followed(self) -> None:
        responses = [
            _FakeResponse(302, {"location": "/final"}),
            _FakeResponse(
                200,
                {"content-type": "text/html; charset=utf-8"},
                b"<html><head><title>Final</title></head><body><h1>Dark mode dashboard</h1></body></html>",
                url="https://example.com/final",
            ),
        ]

        def fake_get(url, **kwargs):
            return responses.pop(0)

        result = self._analyze(fake_get)
        self.assertEqual(result.status, "analyzed")
        self.assertIn("Final URL: https://example.com/final", result.notes or "")

    def test_credentials_are_redacted_from_error_notes(self) -> None:
        def fake_get(url, **kwargs):
            raise requests.ConnectionError("Max retries exceeded for url: http://user:secret@example.com/x")

        result = self._analyze(fake_get)
        self.assertEqual(result.status, "fetch_failed")
        self.assertNotIn("secret", result.notes or "")
        self.assertIn("Could not fetch page", result.notes or "")

    def test_media_query_only_dark_mode(self) -> None:
        html = (
            b"<html><head><title>Site</title><style>"
            b"@media (prefers-color-scheme: dark) { .card { color: #eee; } }"
            b"</style></head><body><h1>Dashboard</h1></body></html>"
        )
        result = self._analyze(lambda url, **kwargs: _FakeResponse(200, {"content-type": "text/html"}, html))
        self.assertIn("dark mode", result.visual_keywords)

    def test_floating_label_does_not_count_as_fab(self) -> None:
        html = b"<html><body><label class='floating'>Email</label><p>Fabric store</p></body></html>"
        result = self._analyze(lambda url, **kwargs: _FakeResponse(200, {"content-type": "text/html"}, html))
        self.assertIsNone(result.button_placement)

    def test_final_url_credentials_are_redacted(self) -> None:
        html = b"<html><head><title>Page</title></head><body><h1>Dark mode dashboard</h1></body></html>"
        result = self._analyze(
            lambda url, **kwargs: _FakeResponse(
                200, {"content-type": "text/html"}, html, url="https://user:secret@example.com/final"
            )
        )
        self.assertEqual(result.status, "analyzed")
        self.assertNotIn("secret", result.notes or "")
        self.assertIn("https://example.com/final", result.notes or "")

    def test_backdrop_filter_none_is_not_glass(self) -> None:
        html = (
            b"<html><head><title>Site</title><style>.x { backdrop-filter: none; }</style></head>"
            b"<body><h1>Dashboard</h1></body></html>"
        )
        result = self._analyze(lambda url, **kwargs: _FakeResponse(200, {"content-type": "text/html"}, html))
        self.assertNotIn("glassmorphism", result.visual_keywords)
        self.assertNotIn("backdrop blur", (result.color_usage or "").lower())


class DeslopTests(unittest.TestCase):
    def setUp(self) -> None:
        core.reset_session()

    def test_detects_generic_ai_screen(self) -> None:
        report = core.run_deslop_check(
            "A centered hero layout with a purple-blue gradient background, symmetrical cards, "
            "default indigo buttons, soft glow and no clear hierarchy. 🚀",
            ".hero { text-align: center; background: linear-gradient(135deg, #6366f1, #8b5cf6); } "
            ".card { padding: 13px; margin: 18px; border-radius: 16px; box-shadow: 0 8px 32px rgba(0,0,0,.4); }",
        )
        traits = {issue.trait for issue in report.issues}
        self.assertIn("symmetry", traits)
        self.assertIn("bland gradient", traits)
        self.assertIn("generic AI colors", traits)
        self.assertIn("inconsistent spacing", traits)
        self.assertIn("lack of visual hierarchy", traits)
        self.assertTrue(report.is_ai_generic)
        self.assertGreater(report.slop_score, 30)
        self.assertTrue(report.fixes)
        self.assertEqual(len(report.fixes), len(report.issues))
        severities = [issue.severity for issue in report.issues]
        order = {"high": 0, "medium": 1, "low": 2}
        self.assertEqual(severities, sorted(severities, key=lambda s: order[s]))

    def test_clean_screen_passes(self) -> None:
        report = core.run_deslop_check(
            "Compact revenue dashboard with left-aligned section titles (28px bold), body 16px. "
            "Asymmetric 2:1 grid: revenue chart spans 2 columns, summary column 1. "
            "Warm amber accent #FF5733 used only for the primary action; near-black surface #0F1115 "
            "with hairline 1px borders; 16px margins and 24px section spacing; bottom-anchored action."
        )
        self.assertFalse(report.is_ai_generic, msg=f"unexpected issues: {[i.trait for i in report.issues]}")
        self.assertEqual(report.slop_score, 0)
        self.assertEqual(len(report.fixes), 1)

    def test_negated_mentions_are_not_flagged(self) -> None:
        report = core.run_deslop_check(
            "Flat near-black surface #0F1115, bold 28px titles, 15px body, asymmetric 2:1 grid, "
            "16px margins, no gradients, no glass, no purple, hairline borders instead of shadows, no emoji."
        )
        traits = [issue.trait for issue in report.issues]
        self.assertEqual(traits, [], msg=f"unexpected issues: {traits}")
        self.assertFalse(report.is_ai_generic)

    def test_font_sizes_are_not_treated_as_spacing(self) -> None:
        report = core.run_deslop_check(
            "Titles 38px bold, body 15px, 16px margins, 12px gaps, one amber accent #FF5733, "
            "near-black surface #0F1115, bottom-anchored action."
        )
        traits = {issue.trait for issue in report.issues}
        self.assertNotIn("inconsistent spacing", traits)
        self.assertFalse(report.is_ai_generic, msg=f"unexpected issues: {traits}")

    def test_code_snippet_only(self) -> None:
        report = core.run_deslop_check(
            "Settings screen",
            "<div class='card'>...</div><div class='card'>...</div><div class='card'>...</div><div class='card'>...</div>",
        )
        traits = {issue.trait for issue in report.issues}
        self.assertIn("cards everywhere", traits)

    def test_code_only_centered_layout_is_detected(self) -> None:
        report = core.run_deslop_check(
            "Settings page with bold 28px title and 16px body",
            ".hero { text-align: center; } .wrap { justify-content: center; }",
        )
        traits = {issue.trait for issue in report.issues}
        self.assertIn("symmetry", traits)

    def test_two_column_equal_grid_triggers_symmetry(self) -> None:
        report = core.run_deslop_check(
            "Dashboard with bold 28px titles, 16px body, 16px margins",
            ".row { grid-template-columns: 1fr 1fr; }",
        )
        traits = {issue.trait for issue in report.issues}
        self.assertIn("symmetry", traits)

    def test_alpha_hex_colors_are_detected_as_ai_defaults(self) -> None:
        report = core.run_deslop_check("Dashboard with bold titles and 16px body, #6366f1ff buttons")
        traits = {issue.trait for issue in report.issues}
        self.assertIn("generic AI colors", traits)

    def test_backdrop_filter_none_is_not_glass_in_code(self) -> None:
        report = core.run_deslop_check(
            "Settings screen with bold 28px titles and 16px body",
            ".x { backdrop-filter: none; }",
        )
        traits = {issue.trait for issue in report.issues}
        self.assertNotIn("glassmorphism", traits)


class ScoringTests(unittest.TestCase):
    def setUp(self) -> None:
        core.reset_session()

    def test_score_bounds_and_average(self) -> None:
        result = core.score_screen(
            "Home screen with a bold title 28px, one primary action pinned at the bottom (48px tall), "
            "bottom tab bar, high contrast, one accent color #FF5733, thumb-reachable controls."
        )
        for value in (result.cognitive_load_score, result.visual_clarity_score, result.thumb_friendly_score):
            self.assertGreaterEqual(value, 1)
            self.assertLessEqual(value, 10)
        expected = round(
            (result.cognitive_load_score + result.visual_clarity_score + result.thumb_friendly_score) / 3, 1
        )
        self.assertEqual(result.total_score, expected)
        self.assertTrue(result.improvements)
        self.assertGreaterEqual(result.total_score, 8.0)

    def test_weak_screen_gets_improvements(self) -> None:
        result = core.score_screen(
            "A cluttered screen with too many buttons and a gradient; tiny text and small targets in the top right header only."
        )
        self.assertLess(result.total_score, 8.0)
        self.assertGreaterEqual(len(result.improvements), 2)
        self.assertLessEqual(len(result.improvements), 5)

    def test_score_with_code_snippet_uses_font_sizes(self) -> None:
        description = "Settings screen with high contrast text and a bottom tab bar"
        without_code = core.score_screen(description)
        with_code = core.score_screen(
            description,
            ".title { font-size: 28px; } .body { font-size: 16px; } .hint { font-size: 11px; }",
        )
        self.assertGreater(with_code.cognitive_load_score, without_code.cognitive_load_score)
        self.assertGreater(with_code.visual_clarity_score, without_code.visual_clarity_score)
        expected = round(
            (with_code.cognitive_load_score + with_code.visual_clarity_score + with_code.thumb_friendly_score) / 3, 1
        )
        self.assertEqual(with_code.total_score, expected)

    def test_negated_mentions_do_not_penalize_score(self) -> None:
        result = core.score_screen(
            "Flat surface, no gradient, no glass, high contrast text, bold 28px title, bottom tab bar, "
            "one accent color #FF5733, 16px margins"
        )
        self.assertGreaterEqual(result.visual_clarity_score, 7)
        joined = " ".join(result.improvements).lower()
        self.assertNotIn("gradient", joined)
        self.assertNotIn("glass", joined)

    def test_total_score_validator_rejects_mismatch(self) -> None:
        with self.assertRaises(ValueError):
            ScreenScore(
                cognitive_load_score=5,
                visual_clarity_score=5,
                thumb_friendly_score=5,
                total_score=1.0,
                improvements=["x"],
            )


class RulesTests(unittest.TestCase):
    def setUp(self) -> None:
        core.reset_session()

    def test_defaults_present(self) -> None:
        rules = core.get_all_rules()
        ids = {rule.id for rule in rules.rules}
        self.assertIn("TOUCH-01", ids)
        self.assertIn("COLOR-03", ids)
        self.assertGreater(len(rules.rules), 10)

    def test_session_accumulates(self) -> None:
        core.create_design_brief("an expense tracker")
        core.run_deslop_check(
            "Centered hero with purple gradient #6366f1 and #8b5cf6, no hierarchy"
        )
        rules = core.get_all_rules()
        sources = {rule.source for rule in rules.rules}
        self.assertIn("default", sources)
        self.assertIn("brief", sources)
        self.assertIn("deslop", sources)
        self.assertGreaterEqual(rules.session_calls.get("create_design_brief", 0), 1)
        self.assertGreaterEqual(rules.session_calls.get("run_deslop_check", 0), 1)
        self.assertTrue(rules.active_style_profiles)

    def test_context_and_dedupe(self) -> None:
        core.create_design_brief("an expense tracker", context="iOS 18, dark mode")
        first = core.get_all_rules()
        self.assertEqual(first.context, "iOS 18, dark mode")
        count = len(first.rules)

        core.create_design_brief("an expense tracker", context="iOS 18, dark mode")
        second = core.get_all_rules()
        self.assertEqual(len(second.rules), count, "repeated calls must not duplicate rules")
        self.assertEqual(len({rule.id for rule in second.rules}), count)

    def test_references_add_rules_and_context(self) -> None:
        core.analyze_references(
            descriptions=["Dark dashboard with bottom navigation and bold typography"],
            context="tablet first",
        )
        rules = core.get_all_rules()
        self.assertTrue(any(rule.source == "references" for rule in rules.rules))
        self.assertEqual(rules.context, "tablet first")


class RegressionTests(unittest.TestCase):
    def setUp(self) -> None:
        core.reset_session()

    def test_extract_hex_colors_dedupe_false_preserves_frequency(self) -> None:
        text = "#111111 #222222 #222222 #222222 #333333"
        colors = analysis.extract_hex_colors(text, dedupe=False)
        self.assertEqual(colors.count("#222222"), 3)
        self.assertEqual(colors[0], "#111111")

    def test_analyze_url_ranks_most_frequent_color_first(self) -> None:
        html = (
            "<html><head><style>"
            ".a{color:#111111;background:#222222;border-color:#222222}"
            ".b{color:#222222;fill:#222222;stroke:#333333}"
            "</style></head><body><p>hi</p></body></html>"
        )
        with patch.object(analysis, "_fetch_page", return_value=("https://example.com", html)):
            result = analysis.analyze_url("https://example.com")
        self.assertIsNotNone(result.color_usage)
        self.assertIn("#222222", result.color_usage or "")
        # #222222 appears 4 times vs #111111 once, so #222222 must precede #111111.
        self.assertLess((result.color_usage or "").index("#222222"), (result.color_usage or "").index("#111111"))

    def test_get_session_returns_isolated_snapshot(self) -> None:
        core.create_design_brief("an expense tracker", context="original context")
        snap = core.get_session()
        snap.context = "mutated"
        snap.rules.clear()
        snap.calls["fake"] = 99
        fresh = core.get_session()
        self.assertEqual(fresh.context, "original context")
        self.assertTrue(fresh.rules)
        self.assertNotIn("fake", fresh.calls)

    def test_hard_offset_shadow_is_not_flagged_as_glow(self) -> None:
        report = core.run_deslop_check(
            "Brutalist card with hard offset shadow, title 28px, body 15px, 16px margins.",
            code_snippet=".card { box-shadow: 0 16px 0 0 #141414; font-size: 28px; padding: 16px; }",
        )
        traits = {issue.trait for issue in report.issues}
        self.assertNotIn("glow / soft shadows", traits)

    def test_large_blur_shadow_is_still_flagged(self) -> None:
        report = core.run_deslop_check(
            "Dark card with title 28px, body 15px, 16px margins.",
            code_snippet=".card { box-shadow: 0 4px 24px rgba(0, 0, 0, 0.35); }",
        )
        traits = {issue.trait for issue in report.issues}
        self.assertIn("glow / soft shadows", traits)

    def test_light_mode_gradient_fix_suggests_off_white(self) -> None:
        report = core.run_deslop_check(
            "Light mode dashboard with a full-screen purple gradient, title 28px, body 15px."
        )
        gradient_issues = [i for i in report.issues if i.trait == "bland gradient"]
        self.assertEqual(len(gradient_issues), 1)
        self.assertIn("#F7F7F5", gradient_issues[0].fix)
        self.assertNotIn("#0F1115", gradient_issues[0].fix)

        scored = core.score_screen("Light mode dashboard with a gradient background, title 28px, body 15px.")
        self.assertTrue(any("#F7F7F5" in item for item in scored.improvements))

    def test_described_font_sizes_count_as_hierarchy(self) -> None:
        report = core.run_deslop_check(
            "Clean flat screen with 16px margins, title 28px, body 15px, caption 12px, one primary action."
        )
        traits = {issue.trait for issue in report.issues}
        self.assertNotIn("lack of visual hierarchy", traits)

    def test_prose_action_verbs_do_not_inflate_cta_count(self) -> None:
        base = core.score_screen(
            "Minimal notes screen with title 28px and body 15px."
        )
        prose = core.score_screen(
            "Minimal notes screen with title 28px and body 15px. Users add save submit continue done notes."
        )
        self.assertEqual(prose.cognitive_load_score, base.cognitive_load_score)


if __name__ == "__main__":
    unittest.main()
