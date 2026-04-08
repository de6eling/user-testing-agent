"""Main orchestrator — creates and runs a browser-use Agent for usability testing."""

from __future__ import annotations

import asyncio

from browser_use import Agent, Browser, BrowserProfile, Tools, ActionResult
from pydantic import BaseModel

from .config import load_config, load_persona, load_task, resolve_start_url, build_llm
from .db import RunDB
from .hooks import RunHooks
from .prompts import build_system_prompt
from .reporter import generate_reports


VALID_FINDING_TYPES = {"confusion", "jargon", "missing-affordance", "misleading-ui", "dead-end"}
VALID_SEVERITIES = {"critical", "warning", "suggestion"}


class FindingParams(BaseModel):
    finding_type: str
    severity: str
    description: str


class PatienceResult(BaseModel):
    remaining: int
    budget: int
    message: str


def create_tools(run_db: RunDB, run_hooks: RunHooks) -> Tools:
    """Register custom actions for finding logging and patience checking."""
    tools = Tools()

    @tools.registry.action(
        "Log a usability finding when you encounter a UX problem. "
        "Types: confusion, jargon, missing-affordance, misleading-ui, dead-end. "
        "Severities: critical (blocked), warning (frustrated), suggestion (minor).",
        param_model=FindingParams,
    )
    async def log_finding(params: FindingParams) -> ActionResult:
        ft = params.finding_type
        sev = params.severity
        if ft not in VALID_FINDING_TYPES:
            return ActionResult(extracted_content=f"Invalid finding type: {ft}. Use one of: {', '.join(sorted(VALID_FINDING_TYPES))}")
        if sev not in VALID_SEVERITIES:
            return ActionResult(extracted_content=f"Invalid severity: {sev}. Use one of: {', '.join(sorted(VALID_SEVERITIES))}")

        run_db.log_finding(ft, sev, params.description)
        return ActionResult(
            extracted_content=f"Finding logged: [{sev}] {ft} — {params.description}"
        )

    @tools.registry.action(
        "Check your current patience level. Call this periodically to gauge your frustration.",
    )
    async def check_patience() -> ActionResult:
        msg = run_hooks.frustration_level()
        if msg:
            return ActionResult(extracted_content=msg)
        remaining = run_db.patience_remaining
        budget = run_db.patience_budget
        return ActionResult(
            extracted_content=f"Patience: {remaining}/{budget} — you're doing fine."
        )

    return tools


def build_browser(config: dict, cdp_url: str | None = None) -> Browser:
    """Create a browser-use Browser from config."""
    browser_config = config.get("browser", {})

    if cdp_url:
        profile = BrowserProfile(cdp_url=cdp_url, keep_alive=True)
    elif browser_config.get("cdp_url"):
        profile = BrowserProfile(
            cdp_url=browser_config["cdp_url"],
            keep_alive=True,
        )
    else:
        profile = BrowserProfile(
            headless=browser_config.get("headless", False),
            user_data_dir=browser_config.get("user_data_dir"),
            keep_alive=True,
        )

    return Browser(browser_profile=profile)


async def run_test(
    persona_name: str,
    task_name: str,
    url: str | None = None,
    base_url: str | None = None,
    llm_override: str | None = None,
    cdp_url: str | None = None,
) -> dict:
    """Execute a full usability test run. Returns the report data."""

    config = load_config()
    persona = load_persona(persona_name)
    task = load_task(task_name)

    start_url = resolve_start_url(task, config, url, base_url)
    patience_budget = persona.get("patience_budget", 20)

    # Initialize run database
    run_db = RunDB.create(persona_name, task_name, start_url, patience_budget)
    run_hooks = RunHooks(run_db)

    print(f"Run initialized: {run_db.run_id}")
    print(f"  Persona: {persona_name}")
    print(f"  Task: {task_name}")
    print(f"  URL: {start_url}")
    print(f"  Patience: {patience_budget}")
    print(f"  Database: {run_db.db_path}")
    print()

    # Build components
    llm = build_llm(config, llm_override)
    browser = build_browser(config, cdp_url)
    tools = create_tools(run_db, run_hooks)
    system_prompt = build_system_prompt(persona, task, patience_budget)

    # Create the agent
    agent = Agent(
        task=f"Navigate to {start_url} and complete this task: {task.get('description', '')}",
        llm=llm,
        browser=browser,
        tools=tools,
        use_vision=True,
        max_failures=5,
        override_system_message=system_prompt,
        initial_actions=[
            {"navigate": {"url": start_url}},
        ],
        register_should_stop_callback=run_hooks.should_stop,
    )

    # Run the test
    try:
        history = await agent.run(
            max_steps=patience_budget * 3,  # generous step limit; patience is the real constraint
            on_step_end=run_hooks.on_step_end,
        )
    except KeyboardInterrupt:
        print("\nTest interrupted by user.")
    except Exception as e:
        print(f"\nTest ended with error: {e}")
    finally:
        # Generate report regardless of how we stopped
        report_path = generate_reports(run_db)
        report_data = run_db.finalize()

        print()
        print(f"Run {run_db.run_id} finalized.")
        print(f"  Outcome: {report_data['outcome']}")
        print(f"  Steps: {report_data['total_steps']}, Clicks: {report_data['total_clicks']}")
        print(f"  Patience: {report_data['patience_remaining']}/{report_data['patience_budget']} ({report_data['patience_used_pct']}% used)")
        print(f"  Findings: {report_data['findings_count']}")
        print(f"  Report: {report_path}")

    return report_data


def run_test_sync(**kwargs) -> dict:
    """Synchronous wrapper for run_test."""
    return asyncio.run(run_test(**kwargs))
