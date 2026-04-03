#!/usr/bin/env python3
"""
patience-check.py — Enforces the persona's patience budget (PreToolUse)
========================================================================

WHAT THIS DOES:
  BEFORE every browser action, checks the patience_remaining in the run's
  SQLite database. If patience is depleted, exits with code 2 to BLOCK
  the tool call. At low-patience thresholds, prints frustration signals
  to stdout that the agent sees.

WHEN DOES IT RUN:
  PreToolUse, matched on mcp__claude-in-chrome__* tools.

HOW IT'S CALLED:
  python3 $CLAUDE_PROJECT_DIR/scripts/patience-check.py

  Receives JSON on stdin with tool_name, tool_input.
  Reads RUN_ID and DB path from runs/.active_run.

PATIENCE COST TABLE:
  click       = 1
  navigate    = 1
  type        = 1
  scroll      = 0
  screenshot  = 0
  read_page   = 0
  tab         = 0
  find        = 0
  other       = 0

DOES THIS EVER BLOCK ANYTHING:
  YES. PreToolUse exit code 2 blocks the tool from executing.
  When patience is depleted, the tool call is prevented.
"""

import json
import os
import sqlite3
import sys
from pathlib import Path

# Deterministic cost per action type.
# These map to the action_type values produced by log-action.py's classify_action().
PATIENCE_COSTS = {
    "click": 1,
    "navigate": 1,
    "type": 1,
    "scroll": 0,
    "screenshot": 0,
    "read_page": 0,
    "tab": 0,
    "find": 0,
    "zoom": 0,
    "hover": 0,
    "wait": 0,
    "other": 0,
}


def classify_action(tool_name: str, tool_input: dict) -> str:
    """Derive a human-readable action type from the tool name.
    Must stay in sync with log-action.py's classify_action()."""
    name = tool_name.lower()
    if "navigate" in name:
        return "navigate"
    if "computer" in name:
        action = tool_input.get("action", "")
        if action in ("left_click", "right_click", "double_click", "triple_click"):
            return "click"
        if action in ("type", "key"):
            return "type"
        if action == "scroll":
            return "scroll"
        if action == "screenshot":
            return "screenshot"
        if action == "zoom":
            return "zoom"
        if action == "hover":
            return "hover"
        if action == "wait":
            return "wait"
        return action or "other"
    if "form_input" in name:
        return "type"
    if "find" in name:
        return "find"
    if "read_page" in name or "get_page_text" in name:
        return "read_page"
    if "tabs" in name:
        return "tab"
    return "other"


def load_active_run() -> tuple:
    """Read run_id and db_path from the .active_run state file."""
    project_dir = os.environ.get("CLAUDE_PROJECT_DIR", "")
    if not project_dir:
        return None, None
    active_run_file = Path(project_dir) / "runs" / ".active_run"
    if not active_run_file.exists():
        return None, None
    try:
        with open(active_run_file) as f:
            data = json.load(f)
        return data.get("run_id"), data.get("db_path")
    except (json.JSONDecodeError, OSError):
        return None, None


def main():
    try:
        input_data = json.load(sys.stdin)
    except (json.JSONDecodeError, Exception):
        input_data = {}

    run_id, db_path = load_active_run()

    if not db_path or not run_id:
        sys.exit(0)

    db_path = Path(db_path)
    if not db_path.exists():
        sys.exit(0)

    # Determine what this action will cost
    tool_name = input_data.get("tool_name", "")
    tool_input = input_data.get("tool_input", {})
    action_type = classify_action(tool_name, tool_input)
    cost = PATIENCE_COSTS.get(action_type, 0)

    conn = sqlite3.connect(str(db_path))
    cursor = conn.cursor()

    cursor.execute(
        "SELECT patience_budget, patience_remaining FROM run_meta WHERE run_id = ?",
        (run_id,),
    )
    row = cursor.fetchone()
    conn.close()

    if not row:
        sys.exit(0)

    budget, remaining = row

    if budget <= 0:
        sys.exit(0)

    # Block if patience is already depleted
    if remaining <= 0:
        print(
            "PATIENCE DEPLETED. You have completely lost patience with this task. "
            "You MUST stop now. State where you are, what you were trying to do, "
            "and what frustrated you. Then stop immediately.",
            file=sys.stderr,
        )
        sys.exit(2)

    # Block if this action would deplete patience
    if cost > 0 and remaining - cost < 0:
        print(
            "PATIENCE DEPLETED. This action would exhaust your last patience. "
            "You MUST stop now. State where you are, what you were trying to do, "
            "and what frustrated you. Then stop immediately.",
            file=sys.stderr,
        )
        sys.exit(2)

    ratio = remaining / budget

    # Strong frustration signal
    if ratio <= 0.15:
        print(
            f"[Frustration: HIGH — {remaining}/{budget} patience left] "
            f"You are very frustrated. You're seriously considering giving up. "
            f"If you don't find what you're looking for in the next click or two, "
            f"you'll abandon this task."
        )
        sys.exit(0)

    # Mild frustration signal
    if ratio <= 0.30:
        print(
            f"[Frustration: MODERATE — {remaining}/{budget} patience left] "
            f"You're getting impatient. This is taking longer than expected. "
            f"You start looking for shortcuts or considering giving up."
        )
        sys.exit(0)

    # Still comfortable — no output
    sys.exit(0)


if __name__ == "__main__":
    main()
