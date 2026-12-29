"""Tests for the Design Agent MCP server core logic."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from design_agent import core
from design_agent.knowledge import CATEGORY_PROFILES


class BriefTests(unittest.TestCase):
    def setUp(self) -> None:
        core.reset_session()

    def test_brief_for_expense_tracker(self) -> None:
        brief = core.create_design_brief("an expense tracker for freelancers")

        self.assertEqual(brief.category, CATEGORY_PROFILES["finance"]["label"])
        self.assertTrue(brief.app_name)
        self.assertIn("freelancer", brief.target_audience.lower())
        self.assertGreaterEqual(len(brief.core_screens), 3)
        self.assertLessEqual(len(brief.core_screens), 5)
        for screen in brief.core_screens:
            self.assertTrue(screen.name)
            self.assertTrue(screen.primary_action)
        self.assertGreaterEqual(len(brief.design_constraints), 3)
        self.assertGreaterEqual(len(brief.reference_apps), 3)
        self.assertIn(brief.recommended_style, CATEGORY_PROFILES["finance"]["recommended_style"])

    def test_brief_is_deterministic(self) -> None:
        first = core.create_design_brief("a habit tracker")
        core.reset_session()
        second = core.create_design_brief("a habit tracker")
        self.assertEqual(first.app_name, second.app_name)
        self.assertEqual(first.category, CATEGORY_PROFILES["habits"]["label"])

    def test_brief_rejects_empty_idea(self) -> None:
        with self.assertRaises(ValueError):
            core.create_design_brief("   ")

    def test_reference_list(self) -> None:
        result = core.generate_reference_list("habit tracker")
        self.assertEqual(result.category, "habits")
        self.assertGreaterEqual(len(result.apps), 3)
        self.assertLessEqual(len(result.apps), 5)
        self.assertTrue(result.why)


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


class UrlFetchTests(unittest.TestCase):
    def setUp(self) -> None:
        core.reset_session()

    def test_analyze_url_with_local_http_server(self) -> None:
        import http.server
        import threading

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

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802
                self.send_response(200)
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
        try:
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

    def test_code_snippet_only(self) -> None:
        report = core.run_deslop_check(
            "Settings screen",
            "<div class='card'>...</div><div class='card'>...</div><div class='card'>...</div><div class='card'>...</div>",
        )
        traits = {issue.trait for issue in report.issues}
        self.assertIn("cards everywhere", traits)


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


if __name__ == "__main__":
    unittest.main()
