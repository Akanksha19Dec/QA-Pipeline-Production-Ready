<div align="center">
  <h1>🤖 QA Pipeline Production Ready</h1>
  <p>
    <strong>AI-Powered Multi-Agent QA Pipeline</strong><br>
    <em>Jira → Test Plan → Test Cases → Playwright Automation — Automatically</em>
  </p>

  <!-- Badges -->
  <p>
    <a href="#"><img src="https://img.shields.io/badge/python-3.12+-blue?logo=python&logoColor=white" alt="Python 3.12+"></a>
    <a href="#"><img src="https://img.shields.io/badge/crewai-1.15.1-purple" alt="CrewAI"></a>
    <a href="#"><img src="https://img.shields.io/badge/Jira-MCP-0052CC?logo=jira" alt="Jira MCP"></a>
    <a href="#"><img src="https://img.shields.io/badge/license-MIT-green" alt="License MIT"></a>
    <a href="#"><img src="https://img.shields.io/badge/PRs-welcome-brightgreen" alt="PRs Welcome"></a>
  </p>
</div>

---

## 🚀 What It Does

Drop in a **Jira ticket ID** and this pipeline automates the entire QA workflow end-to-end:

| Step | Agent | Output |
|------|-------|--------|
| 1 | **Jira Analyst** | Fetches ticket, extracts requirements, edge cases, risks |
| 2 | **Test Plan Writer** | Enterprise-grade test plan (13 sections) → `output/test_plan.md` |
| 3 | **Test Case Writer** | Zephyr Scale-compatible CSV → `output/test_cases.csv` |
| 4 | **Playwright Coder** | TypeScript POM automation suite → `output/playwrightcode/` |

## 🧠 Architecture

```
┌──────────────────────────────────────────────────────────┐
│                   python main.py VWO-48                  │
└──────────────────────┬───────────────────────────────────┘
                       │
┌──────────────────────▼───────────────────────────────────┐
│                    CrewAI (Sequential)                    │
│                                                           │
│  ┌──────────────┐   ┌──────────────┐   ┌─────────────┐  │
│  │ Jira Analyst │──▶│Test Plan     │──▶│Test Case    │  │
│  │ (MCP → Jira) │   │Writer        │   │Writer       │  │
│  └──────────────┘   └──────────────┘   └──────┬──────┘  │
│                                                │         │
│                                         ┌──────▼──────┐  │
│                                         │Playwright   │  │
│                                         │Coder        │  │
│                                         └─────────────┘  │
└──────────────────────────────────────────────────────────┘
```

### Tech Stack

- **[CrewAI](https://github.com/joaomdmoura/crewai)** — Multi-agent orchestration framework
- **GPT-4o-mini** — LLM powering all 4 agents
- **[MCP-Atlassian](https://github.com/sooperset/mcp-atlassian)** — Jira integration via Model Context Protocol (StdioTransport)
- **Zephyr Scale** — CSV format compatible with Zephyr test management
- **Playwright + TypeScript** — POM-based automation suite

## ⚡ Quick Start

### Prerequisites

- Python 3.12+
- `uvx` on PATH (for MCP transport)

### 1. Clone & Setup

```bash
git clone https://github.com/Akanksha19Dec/QA-Pipeline-Production-Ready.git
cd QA-Pipeline-Production-Ready

# Create virtual environment
uv venv .venv
source .venv/bin/activate  # or .venv\Scripts\activate on Windows

# Install dependencies
pip install crewai python-dotenv
```

### 2. Configure `.env`

```env
openAI=sk-...                     # OpenAI API key
JIRA_URL=https://your-domain.atlassian.net
JIRA_EMAIL=your-email@example.com
JIRA_API_TOKEN=your-jira-api-token
```

### 3. Run

```bash
python main.py VWO-48
```

That's it. The pipeline fetches the ticket, analyzes it, and writes everything to `output/`.

## 📦 Output Structure

```
output/
├── test_plan.md              # Enterprise test plan (markdown)
├── test_cases.csv            # Zephyr Scale CSV (step-level)
└── playwrightcode/
    ├── pages/                # Page Object Models
    ├── tests/                # Playwright spec files
    ├── utils/                # Shared utilities
    ├── fixtures/             # Test data & constants
    └── playwright.config.ts  # Playwright config
```

## 🧩 Agents Breakdown

| Agent | Role | Tools |
|-------|------|-------|
| **Jira Analyst** | Fetches ticket, extracts requirements & risks | `jira_get_issue`, `jira_search` (MCP) |
| **Test Plan Writer** | Writes 13-section enterprise test plan | Skill-based markdown generation |
| **Test Case Writer** | Generates 12-15 Zephyr-compatible test cases | `zephyr_csv_writer` |
| **Playwright Coder** | Creates TypeScript POM automation suite | `playwright_file_writer` |

## ⚙️ Customization

- **Change the LLM** — Edit `qa_pipeline_agent.py` → `LLM(model="your-model", ...)`
- **Modify test plan format** — Edit `skills/qa-test-plan/SKILL.md`
- **Tweak Playwright conventions** — Edit `skills/playwrite-e2e/playwright-e2e.SKILL.md`
- **Add more agents** — Extend `create_agents()` and `create_tasks()` in the pipeline

## 📄 License

MIT — use freely, contribute openly.
