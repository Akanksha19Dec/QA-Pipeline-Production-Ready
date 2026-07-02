"""
CrewAI + Jira MCP: Production-Ready QA Pipeline
─────────────────────────────────────────────────────────────────────────────
Input  : A Jira ticket ID (e.g., VWO-1)
Output : output/test_plan.md
         output/test_cases.csv          (Zephyr Scale compatible)
         output/playwrightcode/...      (Strict architecture)

Pipeline:
  1. Jira Analyst       → fetches ticket via MCP, extracts requirements
  2. Test Plan Writer   → writes enterprise test plan (12 sections)
  3. Test Case Writer   → writes Zephyr-style CSV via custom tool
  4. Playwright Coder   → generates scripts into output/playwrightcode/
"""

from crewai import Agent, Task, Crew, Process
from crewai import LLM
from crewai.tools import BaseTool
from dotenv import load_dotenv
import datetime
import os
import csv
import json

load_dotenv()

# ── WORKAROUND: Disable cache_breakpoint (unsupported by Groq) ──
import crewai.llms.cache as _cache_module
_cache_module.mark_cache_breakpoint = lambda msg: msg

# Step 0 - Setup the Brain
llm = LLM(
    model="gpt-4o-mini",
    api_key=os.getenv("openAI"),
)

# ══════════════════════════════════════════════════════════════════
#  CUSTOM JIRA MCP TOOLS
# ══════════════════════════════════════════════════════════════════

class JiraGetIssue(BaseTool):
    name: str = "jira_get_issue"
    description: str = (
        "Get details of a specific Jira issue by its key. "
        "Required argument: issue_key (e.g., 'VWO-1'). "
        "Optional: fields (comma-separated list of fields to return)."
    )

    def _run(self, issue_key: str, fields: str = "") -> str:
        import asyncio
        from crewai.mcp import MCPClient
        from crewai.mcp.transports.stdio import StdioTransport

        transport = StdioTransport(
            command="uvx",
            args=["mcp-atlassian"],
            env={
                "JIRA_URL": os.getenv("JIRA_URL", ""),
                "JIRA_USERNAME": os.getenv("JIRA_EMAIL", ""),
                "JIRA_API_TOKEN": os.getenv("JIRA_API_TOKEN", ""),
                "PATH": os.environ.get("PATH", ""),
            },
        )
        client = MCPClient(transport, connect_timeout=120)

        async def fetch():
            async with client:
                args = {"issue_key": issue_key}
                if fields:
                    args["fields"] = fields
                return await client.call_tool("jira_get_issue", args)

        return asyncio.run(fetch())


class JiraSearch(BaseTool):
    name: str = "jira_search"
    description: str = (
        "Search Jira issues using JQL (Jira Query Language). "
        "Required argument: jql (e.g., 'key = VWO-1'). "
        "Optional: fields, limit (default 10)."
    )

    def _run(self, jql: str, fields: str = "", limit: int = 10) -> str:
        import asyncio
        from crewai.mcp import MCPClient
        from crewai.mcp.transports.stdio import StdioTransport

        transport = StdioTransport(
            command="uvx",
            args=["mcp-atlassian"],
            env={
                "JIRA_URL": os.getenv("JIRA_URL", ""),
                "JIRA_USERNAME": os.getenv("JIRA_EMAIL", ""),
                "JIRA_API_TOKEN": os.getenv("JIRA_API_TOKEN", ""),
                "PATH": os.environ.get("PATH", ""),
            },
        )
        client = MCPClient(transport, connect_timeout=120)

        async def search():
            async with client:
                args = {"jql": jql}
                if fields:
                    args["fields"] = fields
                if limit:
                    args["limit"] = limit
                return await client.call_tool("jira_search", args)

        return asyncio.run(search())


# ══════════════════════════════════════════════════════════════════
#  PRODUCTION TOOLS
# ══════════════════════════════════════════════════════════════════

class ZephyrCSVWriter(BaseTool):
    """Writes test cases to a Zephyr Scale compatible CSV."""
    name: str = "zephyr_csv_writer"
    description: str = (
        "Writes test cases to output/test_cases.csv in Zephyr Scale CSV import format. "
        "Argument 'payload' must be a JSON string representing a LIST of test-case objects. "
        "Do NOT wrap the JSON in markdown code blocks or backticks. Send only raw JSON. "
        "Each test-case object must contain: "
        "Name (str), Objective (str), Precondition (str), Priority (str), "
        "Status (str), Labels (str), Component (str), IssueKey (str), "
        "Steps (list of dicts). Each step dict must have: StepNumber (int), "
        "Description (str), ExpectedResult (str), TestData (str). "
        "Example payload: [{\"Name\":\"TC-001\",\"Objective\":\"Verify login\",...}]"
    )

    def _run(self, payload: str) -> str:
        import re
        # Strip markdown code fences if the LLM wrapped JSON in them
        payload = re.sub(r'^```(?:json)?\s*', '', payload.strip())
        payload = re.sub(r'\s*```$', '', payload)
        # Try to find the first `[` and last `]` to extract just the JSON array
        start = payload.find('[')
        end = payload.rfind(']')
        if start != -1 and end != -1:
            payload = payload[start:end+1]
        try:
            data = json.loads(payload)
        except json.JSONDecodeError:
            # Fallback: try fixing trailing commas before array/object close
            fixed = re.sub(r',\s*([\]}])', r'\1', payload)
            data = json.loads(fixed)
        filepath = "output/test_cases.csv"
        os.makedirs("output", exist_ok=True)

        fieldnames = [
            "Issue Key", "Name", "Objective", "Precondition",
            "Priority", "Status", "Labels", "Component",
            "Step Number", "Step Description", "Expected Result", "Test Data"
        ]

        with open(filepath, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            for tc in data:
                steps = tc.get("Steps", [])
                if not steps:
                    steps = [{}]
                for step in steps:
                    writer.writerow({
                        "Issue Key": tc.get("IssueKey", ""),
                        "Name": tc.get("Name", ""),
                        "Objective": tc.get("Objective", ""),
                        "Precondition": tc.get("Precondition", ""),
                        "Priority": tc.get("Priority", ""),
                        "Status": tc.get("Status", "Draft"),
                        "Labels": tc.get("Labels", ""),
                        "Component": tc.get("Component", ""),
                        "Step Number": step.get("StepNumber", ""),
                        "Step Description": step.get("Description", ""),
                        "Expected Result": step.get("ExpectedResult", ""),
                        "Test Data": step.get("TestData", ""),
                    })

        return f"Successfully wrote {len(data)} test cases to {filepath}"


class PlaywrightFileWriter(BaseTool):
    """Writes Playwright TypeScript files to output/playwrightcode/."""
    name: str = "playwright_file_writer"
    description: str = (
        "Write a Playwright TypeScript file to a specific path under output/playwrightcode/. "
        "Arguments: filename (str) — relative path, e.g. 'pages/LoginPage.ts' or 'tests/login.spec.ts'; "
        "content (str) — complete TypeScript source code. "
        "Parent directories are created automatically. "
        "Always use this tool to emit Playwright artifacts."
    )

    def _run(self, filename: str, content: str) -> str:
        base_dir = "output/playwrightcode"
        filepath = os.path.join(base_dir, filename)
        os.makedirs(os.path.dirname(filepath), exist_ok=True)
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(content)
        return f"Wrote Playwright file: {filepath} ({len(content)} chars)"


# ══════════════════════════════════════════════════════════════════
#  LOAD SKILL FILES
# ══════════════════════════════════════════════════════════════════

def _load_skill(path: str) -> str:
    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    except Exception as e:
        return f"[Could not load skill file {path}: {e}]"

QA_TEST_PLAN_SKILL       = _load_skill("skills/qa-test-plan/SKILL.md")
QA_TEST_PLAN_TEMPLATE    = _load_skill("skills/qa-test-plan/templates/Test Plan - Template.docx.md")
QA_TEST_PLAN_ASSETS      = _load_skill("skills/qa-test-plan/assets/ceredentials.md")
PLAYWRIGHT_E2E_SKILL     = _load_skill("skills/playwrite-e2e/playwright-e2e.SKILL.md")

TEST_PLAN_TEMPLATE = (
    "=== SKILL INSTRUCTIONS ===\n\n" + QA_TEST_PLAN_SKILL +
    "\n\n=== TEMPLATE FILE ===\n\n" + QA_TEST_PLAN_TEMPLATE +
    "\n\n=== ASSETS / CREDENTIALS ===\n\n" + QA_TEST_PLAN_ASSETS
)


# ══════════════════════════════════════════════════════════════════
#  AGENTS
# ══════════════════════════════════════════════════════════════════
def create_agents(mcp_tools: list, ticket_id: str):
    """Create all four agents with MCP tools and return them."""

    # ── Agent 1: Jira Ticket Analyst ──────────────────────────────
    jira_analyst = Agent(
        role="Senior QA Analyst",
        goal=(
            f"Fetch Jira ticket {ticket_id} using the available Jira tools, "
            "then extract ALL testable requirements, acceptance criteria, "
            "edge cases, and risks."
        ),
        backstory=(
            "You are a senior QA analyst with 15+ years of experience. "
            "You have access to Jira through MCP tools. "
            "Your job is to fetch the ticket details and perform "
            "a thorough analysis of what needs to be tested. "
            "You identify functional requirements, acceptance criteria, "
            "edge cases, boundary conditions, and risks. "
            "IMPORTANT: Use the Jira tools to fetch the ticket first, "
            "then analyze what you receive."
        ),
        tools=mcp_tools,
        llm=llm,
        verbose=True,
        allow_delegation=False,
        max_iter=10,
    )

    # ── Agent 2: Test Plan Writer ─────────────────────────────────
    test_plan_writer = Agent(
        role="Test Plan Documentation Specialist",
        goal=(
            "Create a comprehensive, professional test plan document "
            "following the instructions and format defined in skills/qa-test-plan/SKILL.md."
        ),
        backstory=(
            f"You are a certified ISTQB test planning expert. "
            f"You write detailed test plans that teams can immediately execute. "
            f"You MUST follow the EXACT structure, style rules, and conventions from the "
            f"Test Plan Creator skill loaded below. Do not invent your own sections or omit any.\n\n"
            f"{TEST_PLAN_TEMPLATE}\n\n"
            f"Today's date is {datetime.date.today().strftime('%B %d, %Y')}. "
            f"Use professional markdown formatting."
        ),
        llm=llm,
        verbose=True,
        allow_delegation=False,
        max_iter=10,
    )

    # ── Agent 3: Test Case Writer (Zephyr CSV) ────────────────────
    test_case_writer = Agent(
        role="Test Case Design Specialist",
        goal=(
            "Design detailed, executable test cases covering positive, "
            "negative, edge, and boundary scenarios and persist them "
            "as a Zephyr Scale compatible CSV."
        ),
        backstory=(
            "You are a QA engineer who specializes in test case design. "
            "You write test cases that are so clear and detailed that "
            "anyone — even a junior tester — can execute them without "
            "asking questions. You ALWAYS emit test cases via the "
            "zephyr_csv_writer tool. Each test case includes: Name, "
            "Objective, Preconditions, Step-by-step instructions, "
            "Expected Results, Test Data, and Priority. You always cover: "
            "happy path, negative scenarios, edge cases, boundary values, "
            "UI validations, API validations, and error handling."
        ),
        tools=[ZephyrCSVWriter()],
        llm=llm,
        verbose=True,
        allow_delegation=False,
        max_iter=10,
    )

    # ── Agent 4: Playwright Script Generator ──────────────────────
    playwright_coder = Agent(
        role="Playwright Automation Engineer",
        goal=(
            "Generate production-ready Playwright test scripts in "
            "TypeScript organized under output/playwrightcode/ following the "
            "Playwright E2E Testing Skill conventions."
        ),
        backstory=(
            "You are a senior SDET who writes clean, maintainable "
            "Playwright tests in TypeScript. You emit files using the "
            "playwright_file_writer tool. You MUST follow the EXACT "
            "conventions, patterns, selector priority, fixture patterns, "
            "anti-patterns, and project structure defined in the "
            "Playwright E2E Testing Skill below. Do not deviate from these rules.\n\n"
            f"{PLAYWRIGHT_E2E_SKILL}\n\n"
            "You generate COMPLETE, RUNNABLE TypeScript files with NO placeholders or TODOs."
        ),
        tools=[PlaywrightFileWriter()],
        llm=llm,
        verbose=True,
        allow_delegation=False,
        max_iter=10,
    )

    return jira_analyst, test_plan_writer, test_case_writer, playwright_coder


# ══════════════════════════════════════════════════════════════════
#  TASKS
# ══════════════════════════════════════════════════════════════════

def create_tasks(agents: tuple, ticket_id: str):
    """Create all four tasks and wire them together."""

    jira_analyst, test_plan_writer, test_case_writer, playwright_coder = agents

    # ── Task 1: Fetch & Analyze Jira Ticket ───────────────────────
    analysis_task = Task(
        description=(
            f"Fetch Jira ticket **{ticket_id}** using the available Jira MCP tools.\n\n"
            "Look for a tool that can get issue details — it might be called "
            "something like 'jira_get_issue' or 'get_issue' or similar.\n\n"
            f"Pass the ticket ID '{ticket_id}' to fetch the full details.\n\n"
            "After fetching, provide a DETAILED analysis:\n"
            "1. Summary of the ticket (what the feature/bug is about)\n"
            "2. ALL testable requirements extracted from the ticket\n"
            "3. Acceptance criteria (explicit and implicit)\n"
            "4. Potential edge cases and boundary conditions\n"
            "5. Risks and dependencies\n"
            "6. Suggested testing types (functional, regression, performance, etc.)\n\n"
            "Be thorough — all other agents depend on your analysis."
        ),
        expected_output=(
            "A detailed analysis report containing: ticket summary, "
            "testable requirements list, acceptance criteria, edge cases, "
            "risks, and recommended testing types."
        ),
        agent=jira_analyst,
    )

    # ── Task 2: Write Test Plan ───────────────────────────────────
    test_plan_task = Task(
        description=(
            f"Based on the Jira ticket analysis, create a COMPLETE test plan "
            f"for {ticket_id}.\n\n"
            "You MUST follow the EXACT structure and style rules defined in "
            "skills/qa-test-plan/SKILL.md (loaded into your backstory). "
            "Include all sections from the skill, realistic risk assessments, "
            "and a proper test schedule.\n\n"
            "- Do NOT invent sections that are not in the skill file\n"
            "- Do NOT omit any sections from the skill file\n"
            "- High-level test scenarios (NOT detailed test cases)\n"
            "- Realistic risk assessment with 3-5 risks\n"
            "- Proper test schedule with phases\n"
            f"- Use today's date: {datetime.date.today().strftime('%B %d, %Y')}\n\n"
            "Format everything in clean, professional markdown."
        ),
        expected_output=(
            "A complete, professional test plan document in markdown format "
            "following the exact structure and style rules from skills/qa-test-plan/SKILL.md."
        ),
        agent=test_plan_writer,
        context=[analysis_task],
        output_file="output/test_plan.md",
    )

    # ── Task 3: Write Zephyr CSV Test Cases ───────────────────────
    test_cases_task = Task(
        description=(
            f"Based on the ticket analysis and test plan, create DETAILED "
            f"test cases for {ticket_id}.\n\n"
            "You MUST use the **zephyr_csv_writer** tool to persist the test cases. "
            "Construct a JSON list payload and invoke the tool.\n\n"
            "Generate at least 12-15 test cases covering:\n"
            "- Happy path / positive scenarios (3-4 cases)\n"
            "- Negative scenarios / invalid inputs (3-4 cases)\n"
            "- Edge cases / boundary values (2-3 cases)\n"
            "- UI/UX validations (2-3 cases)\n"
            "- API validations if applicable (1-2 cases)\n"
            "- Performance/load considerations (1 case)\n\n"
            "Each test case object MUST have:\n"
            "- Name: concise test case name (e.g., 'TC-VWO1-001 Verify SSO Login')\n"
            "- Objective: one sentence stating what is verified\n"
            "- Precondition: setup required before execution\n"
            "- Priority: P0 (Blocker), P1 (Critical), P2 (Major), P3 (Minor)\n"
            "- Status: Draft\n"
            "- Labels: comma-separated tags (e.g., 'SSO,Login,Regression')\n"
            "- Component: module name (e.g., 'Authentication')\n"
            "- IssueKey: the Jira ticket ID\n"
            "- Steps: list of step objects with StepNumber, Description, ExpectedResult, TestData\n\n"
            "Ensure test data is SPECIFIC (not generic) and expected results are PRECISE."
        ),
        expected_output=(
            "A JSON payload successfully written via zephyr_csv_writer to output/test_cases.csv"
        ),
        agent=test_case_writer,
        context=[analysis_task, test_plan_task],
    )

    # ── Task 4: Generate Playwright Scripts ───────────────────────
    playwright_task = Task(
        description=(
            f"Based on the test cases, generate Playwright automation "
            f"scripts in TypeScript for {ticket_id}.\n\n"
            "You MUST use the **playwright_file_writer** tool to emit EVERY file. "
            "Do NOT output code in markdown blocks — write files directly.\n\n"
            "You MUST follow the EXACT conventions from skills/playwrite-e2e/playwright-e2e.SKILL.md "
            "(loaded into your backstory): selector priority order, POM structure, fixture patterns, "
            "anti-patterns, assertions, and project layout.\n\n"
            "Create the following files under output/playwrightcode/:\n"
            "1. pages/<Feature>Page.ts — Page Object Model with locators and methods\n"
            "2. tests/<feature>.spec.ts — Test specs grouped with test.describe()\n"
            "3. utils/helpers.ts — Shared utilities (if needed)\n"
            "4. fixtures/test-data.ts — Test data / constants\n"
            "5. playwright.config.ts — Basic Playwright configuration\n\n"
            "Follow these rules:\n"
            "- Use TypeScript with: import {{ test, expect }} from '@playwright/test';\n"
            "- Obey the selector priority from the skill (getByRole > getByLabel > getByPlaceholder > getByText > getByTestId > CSS/XPath)\n"
            "- Group tests logically: Positive Scenarios, Negative Scenarios, Edge Cases\n"
            "- Include test.beforeEach() for common setup\n"
            "- Use proper assertions: toBeVisible(), toHaveText(), toHaveURL()\n"
            "- Add comments explaining test logic\n"
            "- Generate COMPLETE, RUNNABLE code — no placeholders or TODOs"
        ),
        expected_output=(
            "Multiple TypeScript files written via playwright_file_writer to "
            "output/playwrightcode/ covering pages, tests, utils, fixtures, and config, "
            "following the exact conventions from skills/playwrite-e2e/playwright-e2e.SKILL.md."
        ),
        agent=playwright_coder,
        context=[analysis_task, test_cases_task],
    )

    return analysis_task, test_plan_task, test_cases_task, playwright_task


# ══════════════════════════════════════════════════════════════════
#  CREW ORCHESTRATION
# ══════════════════════════════════════════════════════════════════

async def run_crew(ticket_id: str):
    """
    Main function: Connect to Jira MCP → Create Crew → Run Pipeline.
    """
    print(f"\nTarget Jira Ticket: {ticket_id}")
    print("=" * 60)

    # Create output directories
    os.makedirs("output", exist_ok=True)
    os.makedirs("output/playwrightcode/pages", exist_ok=True)
    os.makedirs("output/playwrightcode/tests", exist_ok=True)
    os.makedirs("output/playwrightcode/utils", exist_ok=True)
    os.makedirs("output/playwrightcode/fixtures", exist_ok=True)

    # ── Create simple custom Jira tools ─
    print("Setting up Jira MCP tools...")
    jira_tools = [JiraGetIssue(), JiraSearch()]
    print(f"Ready with {len(jira_tools)} tool(s): {[t.name for t in jira_tools]}\n")

    # ── Create Agents (inject tools into Agent 1) ───────────────
    agents = create_agents(jira_tools, ticket_id)

    # ── Create Tasks (wired sequentially) ─────────────────────
    tasks = create_tasks(agents, ticket_id)

    # ── Assemble the Crew ─────────────────────────────────────
    crew = Crew(
        agents=list(agents),
        tasks=list(tasks),
        process=Process.sequential,
        verbose=True,
    )

    # ── Run! ──────────────────────────────────────────────────
    print(f"\nStarting QA Pipeline for {ticket_id}")
    print("=" * 60)

    result = await crew.kickoff_async()

    print("\n" + "=" * 60)
    print("QA PIPELINE COMPLETE!")
    print("=" * 60)
    print(f"\nGenerated files in ./output/:")
    print(f"   test_plan.md        — Enterprise test plan")
    print(f"   test_cases.csv      — Zephyr Scale test cases")
    print(f"   playwrightcode/     — TypeScript automation suite")
    print(f"      pages/           — Page Object Models")
    print(f"      tests/           — Spec files")
    print(f"      utils/           — Shared utilities")
    print(f"      fixtures/        — Test data & constants")
    print()

    return result
