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
import sqlite3
import sys
from pathlib import Path

from common import classify_action, PATIENCE_COSTS, load_active_run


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
