<p align="center">
  <a href="https://github.com/nitinriaan/vizarc">
    <img src="assets/social/vizarc-banner-white-1920x600.png" alt="VizArc - Architecture, Visualized" width="760">
  </a>
</p>

<p align="center">
  <a href="#path-1-install-as-an-ai-agent-skill-claude-code-google-antigravity-openai-codex"><img src="https://img.shields.io/badge/Agent%20Skill-Claude%20%7C%20Antigravity%20%7C%20Codex-purple.svg" alt="Agent Skill"/></a>
  <a href="https://www.python.org/downloads/"><img src="https://img.shields.io/badge/python-3.12+-blue.svg" alt="Python 3.12+"/></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-yellow.svg" alt="License: MIT"/></a>
  <a href=".github/workflows/vizarc-diagram.yml"><img src="https://img.shields.io/badge/GitHub%20Action-PR%20Diagrams-black?logo=github" alt="GitHub Action"/></a>
  <a href="https://vizarc.streamlit.app/"><img src="https://img.shields.io/badge/Live%20Demo-Streamlit-FF4B4B?logo=streamlit&logoColor=white" alt="Streamlit Demo"/></a>
</p>

<p align="center">
  <strong>The "Pandoc & Archify of Software Architecture"</strong><br/>
  Compile any codebase, prompt, or plan into a single <strong>Canonical Architecture IR</strong>, then deterministically render an <strong>Interactive Dual-View HTML Explainer</strong>, <strong>Vector SVG</strong>, <strong>D2</strong>, <strong>Structurizr C4</strong>, <strong>Mermaid</strong>, <strong>PlantUML</strong>, <strong>Graphviz</strong>, <strong>Excalidraw</strong>, and <strong>ASCII</strong> in one pass.
</p>

<p align="center">
  <a href="https://github.com/nitinriaan/vizarc/raw/main/assets/demo/vizarc-demo.mp4">
    <img src="assets/demo/vizarc-demo-preview.gif" alt="VizArc Demo Walkthrough — One Canonical IR to Nine Deterministic Outputs" width="840"/>
  </a><br/>
  <sub>
    🎬 <a href="https://github.com/nitinriaan/vizarc/raw/main/assets/demo/vizarc-demo.mp4"><strong>Watch Full 1080p Demo Video (MP4)</strong></a> ·
    📁 <a href="assets/demo/vizarc-demo.mp4"><code>assets/demo/vizarc-demo.mp4</code></a>
  </sub>
</p>

---

## 🚀 Why VizArc?

Instead of letting an LLM hallucinate diagram syntax separately for every format, VizArc uses a **Universal Compiler Pattern**:

* **Single Source of Truth**: Analyze a system once into a typed, validated **Canonical Architecture Model (JSON IR)**—authored directly by your AI coding agent (zero extra API keys) or via `vizarc scan` / `vizarc generate`.
* **Persistent SHA-256 Knowledge Graph (`.vizarc/`)**: Incremental local Python AST + SQL DDL + Markdown/config graph with Label Propagation community clustering—zero paid services or vector DBs. Re-parses only modified files, saves agent tokens via `vizarc query`, and rotates IR snapshots for automatic `vizarc compare --latest` diffs.
* **Deterministic Multi-Format Compilation**: 9 adapters compile the same IR into interactive HTML, vector SVG, and declarative formats with zero extra LLM calls.
* **42+ Offline Cloud & Stack Icons**: Embedded inline SVG glyphs for AWS, GCP, Azure, Kubernetes, databases, and queues—works 100% offline in both HTML and standalone `.svg` exports.
* **Static & Visual QA**: Built-in graph linting + SVG bounding-box collision checks (`vizarc validate`), headless browser verification (`vizarc browser-check`), cycle/coupling diagnostics (`vizarc diagnose`), and interactive Before/Delta/After visual diffs (`vizarc compare --format html`).

---

## 🏛️ Compiler Pipeline

```text
  Agent (Claude / Antigravity / Codex)  ─┐
  Codebase Scan / Prompt / 13 Presets    ├─▶  [Canonical Architecture IR (JSON)]
                                         ┘                    │
         ┌──────────┬──────────┬──────────┬──────────┬────────┴─────────┬──────────┬──────────┐
         ▼          ▼          ▼          ▼          ▼                  ▼          ▼          ▼
     [HTML UI]   [SVG]       [D2]    [Mermaid]  [C4 DSL]          [PlantUML]   [DOT]    [Excalidraw / ASCII]
```

---

## 🎨 Supported Rendering Engines

| Format | Best For | Output |
| :--- | :--- | :--- |
| **Interactive HTML** | Dual-view canvas + one-page explainer, flow animation, link tracing | `.html` |
| **Pure Vector SVG** | READMEs, technical RFCs, slides with cloud badges & protocol colors | `.svg` |
| **D2 Lang** | Declarative system architecture and container grouping | `.d2` |
| **Structurizr C4** | Enterprise C4 models with official AWS, GCP, Azure & K8s themes | `.dsl` |
| **Mermaid.js** | GitHub/GitLab markdown, PRs, Notion | `.mmd` |
| **PlantUML** | Enterprise UML component and sequence diagrams | `.puml` |
| **Graphviz (DOT)** | Automated dependency graphs and high-density trees | `.dot` |
| **Excalidraw** | Native Excalidraw v2 JSON scene for whiteboard collaboration | `.excalidraw` |
| **ASCII** | Terminal output and inline code documentation | `.txt` |

---

## 🌟 Flagship Features

* **Dual-View Interactive HTML**: Zero-dependency offline file with pan/zoom, animated edge flow (`M`), Live Flow Route Player with narrative captions, LR/TB layout flip (`O`), upstream/downstream path tracing, live minimap, node inspector drawer, and one-click `.svg` / `.png` / **`.webm` Story Video** / PDF (`Ctrl+P`) export—paired with an executive **One-Page Explainer** (ADRs, interactive transaction stepper, service catalog, protocol matrix). Shortcuts: `1` Canvas, `2` Explainer, `/` Search, `D` Theme, `R` Reset, `F` Fullscreen.
* **Standalone Vector SVG**: Crisp Sugiyama-layered vector diagrams with embedded AWS/GCP/Azure/K8s badges and color-coded protocol connectors (`HTTPS`, `SQL`, `Kafka`, `Redis`).
* **13 Offline Production Presets**: `ecommerce-platform`, `serverless-aws`, `rag-system`, `microservices-gke`, `fullstack-nextjs`, `event-streaming-kafka`, `monolith-aws`, `k8s-platform`, `event-driven-aws`, `data-lakehouse`, `ml-pipeline`, `iot-platform`, `web3-blockchain`.

---

## 🚀 Quick Start

**Prerequisites:** **Python 3.12+** and **Git**

### Path 1: Install as an AI Agent Skill (Claude Code, Google Antigravity, Codex, Cursor, Copilot, OpenCode)
*(Recommended — works across all your repositories with **zero external API keys**; the agent authors the Canonical IR and `vizarc compile` renders deterministically offline.)*

#### 1A. Claude Code Marketplace Install *(No Repo Clone Needed)*
Install the `vizarc` CLI engine, then add VizArc directly inside Claude Code:
```bash
pip install git+https://github.com/nitinriaan/vizarc.git
```
In Claude Code:
```text
/plugin marketplace add nitinriaan/vizarc
/plugin install vizarc@vizarc
```

#### 1B. Multi-Platform Install via `vizarc install-skill` (Claude Code, Antigravity, Codex, Cursor, Copilot, OpenCode)
```bash
git clone https://github.com/nitinriaan/vizarc.git
cd vizarc
pip install -e .
vizarc install-skill --platform all --scope global
```

Or install selectively for a single platform:
```bash
vizarc install-skill --platform claude       # -> ~/.claude/skills/vizarc/
vizarc install-skill --platform antigravity  # -> ~/.gemini/antigravity/skills/vizarc/
vizarc install-skill --platform codex        # -> ~/.codex/skills/vizarc/
vizarc install-skill --platform cursor       # -> ~/.cursor/skills/vizarc/
vizarc install-skill --platform copilot      # -> ~/.copilot/skills/vizarc/
vizarc install-skill --platform opencode     # -> ~/.config/opencode/skills/vizarc/
```

| Platform | Project-Local Path (Auto-Discovered) | User-Global Path | Alternative / Plugin |
| :--- | :--- | :--- | :--- |
| **Claude Code** | `.claude/skills/vizarc/SKILL.md` | `~/.claude/skills/vizarc/SKILL.md` | `claude --plugin-dir /path/to/vizarc` |
| **Google Antigravity** | `.agent/skills/vizarc/SKILL.md` | `~/.gemini/antigravity/skills/vizarc/SKILL.md` | Also supports `.agents/skills/vizarc/` |
| **OpenAI Codex** | `.agents/skills/vizarc/SKILL.md` | `~/.codex/skills/vizarc/SKILL.md` | Invoke via `$vizarc` or prompt |
| **Cursor / Copilot / OpenCode** | `.agents/skills/vizarc/SKILL.md` | `~/.cursor/`, `~/.copilot/`, `~/.config/opencode/` | `vizarc install-skill --scope project` |

#### 2. Verify Installation
```bash
# Validate YAML frontmatter, metadata constraints, and relative links across platforms
python shared/scripts/validate_skills.py

# Check Python dependencies, presets, and installed global skills
vizarc doctor

# Smoke-test offline IR compilation, layout QA & browser rendering
vizarc template ecommerce-platform --format html -o test_arch.html
vizarc validate test_arch.html
vizarc browser-check test_arch.html
```

Open any repository in Claude Code, Antigravity, or Codex and ask:
> *"Use VizArc to visualize this codebase's architecture into `architecture.html`."*

---

### Path 2: Full Standalone CLI (Terminal & CI)
If you want to run VizArc directly from the command line or CI pipelines without an AI coding agent:

1. **Install the CLI** (after cloning the repo):
   ```bash
   pip install -e .
   ```
2. **(Optional) Configure an LLM API Key** (`GEMINI_API_KEY` from [Google AI Studio](https://aistudio.google.com/), or `OPENAI_API_KEY` / `ANTHROPIC_API_KEY`) for AI-powered `vizarc generate` and `vizarc scan`:
   ```bash
   cp .env.example .env
   # Edit .env and paste: GEMINI_API_KEY=your_key_here
   ```
   *(Note: `vizarc compile`, `vizarc scan .` offline mode, `vizarc template`, `vizarc validate`, `vizarc compare`, and `vizarc diagnose` all work 100% offline with no API key.)*

---

## 💻 CLI Usage

### Compile Agent-Authored IR (Zero API Key)
```bash
vizarc compile arch_ir.json --format html --strict -o architecture.html
vizarc compile arch_ir.json --format svg --orientation horizontal -o architecture.svg
vizarc compile arch_ir.json --format all -o ./vizarc_out
```

### Render Presets (100% Offline)
```bash
vizarc templates
vizarc template ecommerce-platform --format html -o ecommerce.html
vizarc template serverless-aws --format svg -o serverless.svg
vizarc template microservices-gke --format all -o ./gke_export
```

### Generate, Scan, Query, Diagnose, QA & Visual Diff
```bash
vizarc generate "Microservices payment platform with Stripe, Kafka, and Postgres" --format all --output ./dist
vizarc scan . --format all --report GRAPH_REPORT.md --output ./architecture_docs
vizarc query "engine"
vizarc diagnose .
vizarc validate architecture.html
vizarc browser-check architecture.html
vizarc compare --latest --format html -o architecture_diff.html
```

---

## 🌐 Live Demo (Streamlit Studio)

Try the interactive browser demo without installing locally:
👉 **[VizArc - Architecture Studio · Streamlit](https://vizarc.streamlit.app/)**

Or run the demo UI locally:
```bash
pip install -e ".[studio]"
streamlit run app.py
```

---

## 🤖 GitHub Action: Automated PR Diagram Comments

VizArc includes `.github/workflows/vizarc-diagram.yml`. Add a `vizarc` code block in a Pull Request description to auto-generate and post diagrams as a PR comment:

````markdown
```vizarc
Microservices architecture with API Gateway, Auth Service, Order Service, and PostgreSQL database
```
````
