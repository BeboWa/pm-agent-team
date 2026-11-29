"""Run the AI Opportunity agent.

Usage:
  python -m agents.ai_opportunity.run examples/company_dossier_sample.json
  python -m agents.ai_opportunity.run examples/company_dossier_sample.json outputs/diagnostic_report.md
"""
from __future__ import annotations
import json
import sys
from pathlib import Path

from shared.agent import run_agent, read_optional
from agents.diagnostic.metrics import compute_metrics
from .ai_math import ai_scenarios
from .prompt import SYSTEM_PROMPT


def run(dossier_path: str, diagnostic_path: str | None = None) -> str:
    dossier = json.loads(Path(dossier_path).read_text())
    msg = (
        "## Company dossier\n\n```json\n" + json.dumps(dossier, indent=2) + "\n```\n\n"
        "## Computed metrics (use exactly as given)\n\n```json\n" + json.dumps(compute_metrics(dossier), indent=2) + "\n```\n\n"
        "## Computed AI scenario math (use exactly as given)\n\n```json\n" + json.dumps(ai_scenarios(dossier), indent=2) + "\n```"
    )
    diag = read_optional(diagnostic_path)
    if diag:
        msg += "\n\n## Company Diagnostic report (context)\n\n" + diag
    return run_agent(SYSTEM_PROMPT, msg, "ai_opportunity_report.md", max_tokens=9000)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("Usage: python -m agents.ai_opportunity.run <company_dossier.json> [diagnostic_report.md]")
    run(*sys.argv[1:3])
