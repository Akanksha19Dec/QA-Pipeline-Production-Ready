# AGENTS.md — CrewAI QA Pipeline

## What this repo is
A CrewAI multi-agent pipeline that takes a Jira ticket ID and generates:
- `output/test_plan.md` — enterprise test plan (12 sections)
- `output/test_cases.csv` — Zephyr Scale compatible CSV
- `output/playwrightcode/` — TypeScript Playwright suite (POM, specs, config)

## Entry point
```bash
python main.py <TICKET_ID>
```
Example: `python main.py VWO-48`

## Environment requirements
- `.env` file in repo root with these keys:
  - `openAI` — OpenAI API key (used by `gpt-4o-mini`, hardcoded in `qa_pipeline_agent.py`)
  - `JIRA_URL` — e.g. `https://akanksha6984.atlassian.net`
  - `JIRA_EMAIL` — Jira username/email
  - `JIRA_API_TOKEN` — Jira API token
- `dotenv` loads `.env` automatically in both `main.py` and `qa_pipeline_agent.py`.

## Dependencies
There is **no `requirements.txt`, `pyproject.toml`, or lockfile**. The code depends on:
- `crewai`
- `python-dotenv`
- `uvx` (must be on PATH — used to spawn `mcp-atlassian` via StdioTransport)

Install manually before running:
```bash
pip install crewai python-dotenv
```

## Architecture quirks
- **MCP transport**: Jira tools (`JiraGetIssue`, `JiraSearch`) spawn `uvx mcp-atlassian` via `StdioTransport` with a 120-second connect timeout. Each tool call creates a new `MCPClient` and runs its own `asyncio.run()`.
- **Groq workaround**: `crewai.llms.cache.mark_cache_breakpoint` is monkey-patched to a no-op in `qa_pipeline_agent.py` because the Groq backend does not support it. Do not remove this even though the active LLM is OpenAI.
- **LLM is hardcoded**: `gpt-4o-mini` with API key read from `os.getenv("openAI")`. Changing models requires editing `qa_pipeline_agent.py`.

## Output conventions
- The crew writes `output/test_plan.md` via `Task(output_file=...)`.
- Test cases are emitted via the custom `ZephyrCSVWriter` tool to `output/test_cases.csv`.
- Playwright code is emitted via the custom `PlaywrightFileWriter` tool under `output/playwrightcode/`.
- Pre-create subdirs: `pages/`, `tests/`, `utils/`, `fixtures/` inside `output/playwrightcode/`. The crew expects these paths.

## Skills / conventions (read before modifying)
- `skills/qa-test-plan/SKILL.md` — test plan format and style rules used by the Test Plan Writer agent. The agent backstory now loads this file at runtime and must follow it exactly (no invented or omitted sections).
- `skills/qa-test-plan/templates/Test Plan - Template.docx.md` — reference template also loaded into the Test Plan Writer backstory.
- `skills/qa-test-plan/assets/ceredentials.md` — project metadata also loaded into the Test Plan Writer backstory.
- `skills/playwrite-e2e/playwright-e2e.SKILL.md` — Playwright POM structure, selector priority, fixture patterns, and anti-patterns used by the Playwright Coder agent. The agent backstory now loads this file at runtime and must obey every convention (selector hierarchy, BasePage class, fixtures, anti-patterns, etc.).

## Testing / verification
- There is **no test suite, linter, formatter, or type checker** in this repo.
- Verification is manual: run the pipeline with a real Jira ticket and inspect `output/`.
