"""
Entry point for the CrewAI + Jira MCP QA Pipeline.
Usage: python main.py VWO-48
"""

import sys
import asyncio
from dotenv import load_dotenv
load_dotenv()

from qa_pipeline_agent import run_crew

if __name__ == "__main__":
    # Get ticket ID from command line or use default
    ticket_id = sys.argv[1] if len(sys.argv) > 1 else "VWO-48"
    asyncio.run(run_crew(ticket_id))