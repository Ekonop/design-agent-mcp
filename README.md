<div align="center">

# deslop-mcp


<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/architecture-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/architecture-light.svg" />
    <img src="docs/assets/architecture-dark.svg" width="900" alt="A local Design Critic and Guide MCP server that walks coding agents through Brief, Reference, Deslop, and Score for mobile UI work." />
  </picture>
  <br />
  <sub>Generated from <a href="diagrams/architecture.motion"><code>diagrams/architecture.motion</code></a> using <a href="https://github.com/Ekonop/readme-motion">readme-motion</a>.</sub>
</p>

**A local Design Critic and Guide for mobile app UI — an MCP server with the loop built in: Brief → Reference → Deslop → Score.**

[![tests](https://github.com/Ekonop/deslop-mcp/actions/workflows/tests.yml/badge.svg)](https://github.com/Ekonop/deslop-mcp/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![MCP](https://img.shields.io/badge/MCP-stdio-38bdf8.svg)](#connect-your-ai-agent)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776ab.svg)](pyproject.toml)

</div>

<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/pipeline-dark.svg" />
  <source media="(prefers-color-scheme: light)" srcset="docs/assets/pipeline-light.svg" />
  <img src="docs/assets/pipeline-dark.svg" width="1100" alt="An app idea moves through a structured brief, a reference pass, a deslop check and a scored review, turning one sentence into a merge-ready mobile UI." />
</picture>

</div>

`deslop-mcp` turns the design-critique workflow into six MCP tools your coding agent
(Claude Code, Cursor, Codex, …) can call over stdio:

- **`create_design_brief`** — one sentence in, a structured JSON brief out: product name,
  persona, 3–5 key screens with their primary actions, constraints, a recommended style and
  reference apps.
- **`generate_reference_list`** — 3–5 popular apps to study for the category.
- **`analyze_references`** — fetches URLs (or reads descriptions), extracts spacing, typography,
  color usage, button placement and visual keywords, and distills concrete constraints; falls
  back to a built-in style knowledge base (Apple HIG, Material Design 3, Bento Grids, …) when
  no references are given or nothing could be analysed.
- **`run_deslop_check`** — catches the "AI-generic" tells: centered symmetry, indigo/purple
  defaults, bland gradients, off-grid spacing (8 px vs 16 px mix-ups), missing hierarchy,
  card-everything, glass, glow, emoji/marketing copy, pure black/white — with a concrete fix
  for each.
- **`score_screen`** — scores cognitive load, visual clarity and thumb-friendliness (1–10),
  returns the average and targeted improvements.
- **`get_all_rules`** — every design constraint active in the session (defaults + what the
  earlier calls added).

Everything is deterministic, offline-first, and runs locally: no API keys, no network needed for the
knowledge base (network access happens only when you pass `urls` to `analyze_references`), and logs
go to stderr so stdout stays a clean MCP stream.

## Install

Listed in the [official MCP Registry](https://registry.modelcontextprotocol.io)
as `io.github.Ekonop/deslop-mcp`. Clients that support MCPB bundles can install
[`deslop-mcp.mcpb`](https://github.com/Ekonop/deslop-mcp/releases/latest) directly
(one file; dependencies are resolved by uv on first launch). Otherwise clone
and run from source:

<!-- mcp-name: io.github.Ekonop/deslop-mcp -->

## Quick start

```bash
git clone https://github.com/Ekonop/deslop-mcp.git
cd deslop-mcp
python3 -m venv .venv
.venv/bin/pip install "mcp>=2.4" pydantic requests
.venv/bin/python server.py                       # starts the stdio MCP server
```

Try the full loop without a host app:

```bash
.venv/bin/python examples/run_workflow.py
```

## Connect your AI agent

The server speaks MCP over **stdio**. Any `mcpServers`-style client works — point it at the
virtualenv Python and `server.py`:

```json
{
  "mcpServers": {
    "deslop": {
      "command": "/absolute/path/to/deslop-mcp/.venv/bin/python",
      "args": ["/absolute/path/to/deslop-mcp/server.py"]
    }
  }
}
```

Claude Code:

```bash
claude mcp add deslop -- /absolute/path/to/deslop-mcp/.venv/bin/python /absolute/path/to/deslop-mcp/server.py
```

Environment variables:

- `DESLOP_LOG_LEVEL` — log verbosity (default `INFO`).
- `DESLOP_LOG_FILE` — optional path to mirror interaction logs into a file.
- `DESLOP_ALLOW_PRIVATE_URLS` — URL fetching rejects hosts that resolve to non-public
  addresses (loopback, private, link-local) by default; set to `1` to allow local references
  (used by the URL tests).

## Recommended workflow

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/loop-dark.svg" />
  <source media="(prefers-color-scheme: light)" srcset="docs/assets/loop-light.svg" />
  <img src="docs/assets/loop-dark.svg" width="680" alt="The AI coding agent calls the deslop MCP server over stdio: create a brief, analyse references, write the UI, then run the deslop check and score the screen." />
</picture>

1. **Brief** — `create_design_brief("an expense tracker")`
2. **References** — `generate_reference_list(...)` (optional; the brief already lists apps) then
   `analyze_references(urls=[...], descriptions=[...])`
3. **Generate UI code** with your coding agent
4. **Deslop** — `run_deslop_check(screen_description, code_snippet)`
5. **Score** — `score_screen(screen_description, code_snippet)`
6. **Rules** — `get_all_rules()` to see everything active in the session

The server keeps a light in-process session (context string, accumulated rules and style
profiles, call counts) for `get_all_rules`. Every other tool is stateless in its inputs: its
result depends only on its own arguments. `create_design_brief`, `analyze_references`,
`run_deslop_check` and `score_screen` accept an optional `context` string that is remembered in
the session.

## Tools at a glance

| Tool | Inputs | Output highlights |
|---|---|---|
| `create_design_brief` | `idea`, `context?` | app_name, tagline, category (key) + category_label, target_audience, user_goals, core_screens (3–5, each with `primary_action`), design_constraints, recommended_style, reference_apps |
| `generate_reference_list` | `idea`, `category?` | category, apps (3–5), why |
| `analyze_references` | `urls?`, `descriptions?`, `category?`, `context?` | per-source visual keywords, spacing, typography, color usage, button placement; inferred_constraints; style_profiles; summary |
| `run_deslop_check` | `screen_description`, `code_snippet?`, `context?` | is_ai_generic, slop_score (0–100), issues (trait, severity, evidence, fix), fixes |
| `score_screen` | `screen_description`, `code_snippet?`, `context?` | cognitive_load_score, visual_clarity_score, thumb_friendly_score (1–10), total_score, improvements, strengths |
| `get_all_rules` | — | rules (defaults + session), active_style_profiles, context, session_calls |

All inputs are validated with Pydantic; failures come back as clean MCP tool errors, not crashes.

## Knowledge base, built in

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/kb-dark.svg" />
  <source media="(prefers-color-scheme: light)" srcset="docs/assets/kb-light.svg" />
  <img src="docs/assets/kb-dark.svg" width="820" alt="The bundled knowledge base ships 65 reference app suggestions, 52 screen templates, 17 default rules, 13 category profiles and 6 style profiles, all local with no network needed." />
</picture>

- **17 default rules** across layout, typography, color, touch, hierarchy, content, states and
  motion (4/8 px spacing grid, one accent color, AA contrast, 44/48 px touch targets, one
  primary action, no AI gradients, …).
- **6 style profiles**: Apple Human Interface Guidelines, Material Design 3, Bento Grids,
  Linear Dark Minimalism, Swiss / International Typographic, Neo-Brutalism.
- **13 category profiles**: finance, habits, fitness, tasks, notes, meditation, food, travel,
  learning, health, journal, social, and a general default — each with persona, user goals,
  4 screen templates (with primary actions), constraints, a recommended style and 5 reference
  apps.
- **AI-default color table** used by the deslop check: `#6366F1`, `#8B5CF6`, `#A855F7`,
  `#7C3AED`, `#4F46E5`, `#667EEA`, `#764BA2`, `#3B82F6`, `#2563EB`, `#EC4899`.

## Project layout

```text
.
├── server.py                    # MCP entry point: 6 tools over stdio
├── deslop_mcp/
│   ├── models.py                # Pydantic input/output models for every tool
│   ├── knowledge.py             # default rules, style profiles, category profiles
│   ├── analysis.py              # URL fetching, visual-cue extraction, KB fallback
│   └── core.py                  # tool logic: brief, references, deslop, scoring, rules
├── diagrams/                    # readme-motion specs for the figures above
├── docs/assets/                 # generated dark/light SVG pairs
├── examples/run_workflow.py     # drives the full workflow over stdio
├── tests/
│   ├── test_deslop_mcp.py     # unit tests + offline URL fetch test (local HTTP server)
│   └── test_server_stdio.py     # integration test: launches server.py via stdio
└── .github/workflows/tests.yml  # CI: unittest on Python 3.11 and 3.13
```

The README figures are generated with
[readme-motion](https://github.com/Ekonop/readme-motion) from the specs in `diagrams/`:

```bash
readme-motion render diagrams/pipeline.motion --out docs/assets --snippet
readme-motion check docs/assets
```

## Tests

```bash
.venv/bin/python -m unittest discover -s tests -v
```

55 tests cover briefs (determinism, validation, screen count), references (descriptions,
knowledge-base fallback, URL extraction/404/redirect validation/credential redaction against a
local HTTP server or mocked HTTP, blocked loopback, client-rendered empty pages), parsing helpers
(hex with alpha, spacing vs font-size, negation), deslop (sloppy vs clean screens, negated
mentions, code-only snippets), scoring bounds/averaging, session rules/context/dedupe, and a real
MCP stdio roundtrip that launches `server.py` and calls every tool.

## Limitations

- The critique is **heuristic and deterministic** (regex + weighted rules over the description
  and code you pass); there is no LLM inside the server and no screenshot or pixel analysis.
- URL analysis reads raw HTML and inline CSS only — heavily client-rendered pages (JS SPAs)
  reveal little. Failed fetches are reported per URL; when nothing could be analysed, the
  knowledge-base style profiles are included as a fallback. Hosts resolving to non-public
  addresses (loopback, private, link-local) are blocked by default — set
  `DESLOP_ALLOW_PRIVATE_URLS=1` to allow local references.
- URL fetching is sequential with an 8 s per-request timeout. Host validation resolves the
  hostname just before the request, so DNS rebinding is not defended against — only pass URLs
  you trust.
- Scores are estimates based on cues in the text/code (mentions of bottom-anchored actions,
  contrast, touch-target sizes), not measurements of a rendered screen.
- Session state for `get_all_rules` lives in the server process and resets on restart.

## License

[MIT](LICENSE) © 2026 Ekonop
