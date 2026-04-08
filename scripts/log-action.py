#!/usr/bin/env python3
"""
log-action.py — Records every browser action to the run's SQLite database
=========================================================================

WHAT THIS DOES:
  Every time the user-tester agent interacts with the browser (click, type,
  navigate, scroll, screenshot), this hook captures the action, the agent's
  reasoning, and a reference to the screenshot. It writes a row to the run's
  SQLite database.

WHEN DOES IT RUN:
  PostToolUse, matched on mcp__claude-in-chrome__* tools.

HOW IT'S CALLED:
  python3 $CLAUDE_PROJECT_DIR/scripts/log-action.py

  Receives JSON on stdin with tool_name, tool_input, tool_response.
  Reads RUN_DB_PATH and RUN_ID from environment (set by init-run.py).

DOES THIS EVER BLOCK ANYTHING:
  No. Always exits 0. Logging should never interrupt the test.
"""

import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

from common import classify_action, PATIENCE_COSTS, load_active_run


def extract_reasoning(tool_input: dict) -> str:
    """Pull out any reasoning/description the agent provided."""
    for key in ("reasoning", "description", "prompt", "text"):
        if key in tool_input and tool_input[key]:
            return str(tool_input[key])[:2000]
    return ""


def summarize_response(tool_response) -> str:
    """Create a truncated summary of the tool response."""
    if isinstance(tool_response, dict):
        s = json.dumps(tool_response)
    elif isinstance(tool_response, str):
        s = tool_response
    else:
        s = str(tool_response)
    return s[:2000] + ("..." if len(s) > 2000 else "")


def main():
    try:
        input_data = json.load(sys.stdin)
    except json.JSONDecodeError:
        sys.exit(0)

    run_id, db_path = load_active_run()

    if not db_path or not run_id:
        # No active run — skip logging
        sys.exit(0)

    db_path = Path(db_path)
    if not db_path.exists():
        sys.exit(0)

    tool_name = input_data.get("tool_name", "")
    tool_input = input_data.get("tool_input", {})
    tool_response = input_data.get("tool_response", "")

    action_type = classify_action(tool_name, tool_input)
    reasoning = extract_reasoning(tool_input)

    conn = sqlite3.connect(str(db_path))
    cursor = conn.cursor()

    # Get current step count
    cursor.execute(
        "SELECT COALESCE(MAX(step_number), 0) FROM actions WHERE run_id = ?",
        (run_id,),
    )
    step_number = cursor.fetchone()[0] + 1

    # Get current patience
    cursor.execute(
        "SELECT patience_remaining FROM run_meta WHERE run_id = ?",
        (run_id,),
    )
    row = cursor.fetchone()
    patience_remaining = row[0] if row else None

    patience_cost = PATIENCE_COSTS.get(action_type, 0)

    if patience_remaining is not None:
        patience_remaining = max(0, patience_remaining - patience_cost)

    cursor.execute(
        """INSERT INTO actions
           (run_id, step_number, timestamp, tool_name, action_type, target_element,
            reasoning, tool_input, tool_response_summary,
            patience_cost, patience_remaining)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            run_id,
            step_number,
            datetime.now(timezone.utc).isoformat(),
            tool_name,
            action_type,
            str(tool_input.get("coordinate", tool_input.get("selector", ""))),
            reasoning,
            json.dumps(tool_input)[:5000],
            summarize_response(tool_response),
            patience_cost,
            patience_remaining,
        ),
    )

    # Update run_meta counters
    cursor.execute(
        """UPDATE run_meta
           SET total_steps = ?,
               total_clicks = total_clicks + ?,
               patience_remaining = ?
           WHERE run_id = ?""",
        (
            step_number,
            1 if action_type == "click" else 0,
            patience_remaining,
            run_id,
        ),
    )

    conn.commit()
    conn.close()

    sys.exit(0)


if __name__ == "__main__":
    main()
