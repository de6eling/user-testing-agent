#!/usr/bin/env python3
"""
log-finding.py — Records a usability finding to the run's SQLite database
=========================================================================

WHAT THIS DOES:
  When the user-tester agent encounters a usability issue (confusion, jargon,
  missing affordance, dead end, etc.), it calls this script to log it.

HOW IT'S CALLED:
  python3 scripts/log-finding.py --type <finding_type> --severity <severity> --description "<text>"

  Optional: --step <step_number> (defaults to the current max step)

  Finding types: confusion, jargon, missing-affordance, misleading-ui, dead-end
  Severities: critical, warning, suggestion
"""

import argparse
import json
import os
import sqlite3
import sys
from pathlib import Path


VALID_TYPES = {"confusion", "jargon", "missing-affordance", "misleading-ui", "dead-end"}
VALID_SEVERITIES = {"critical", "warning", "suggestion"}


def load_active_run() -> tuple:
    """Read run_id and db_path from the .active_run state file."""
    project_dir = Path(__file__).parent.parent
    active_run_file = project_dir / "runs" / ".active_run"
    if not active_run_file.exists():
        return None, None
    try:
        with open(active_run_file) as f:
            data = json.load(f)
        return data.get("run_id"), data.get("db_path")
    except (json.JSONDecodeError, OSError):
        return None, None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--type", required=True, choices=sorted(VALID_TYPES),
                        help="Type of finding")
    parser.add_argument("--severity", required=True, choices=sorted(VALID_SEVERITIES),
                        help="Severity level")
    parser.add_argument("--description", required=True,
                        help="Description of the usability issue")
    parser.add_argument("--step", type=int, default=None,
                        help="Step number (defaults to current max)")
    args = parser.parse_args()

    run_id, db_path = load_active_run()
    if not run_id or not db_path:
        print("No active run.", file=sys.stderr)
        sys.exit(1)

    db_path = Path(db_path)
    if not db_path.exists():
        print("Run database not found.", file=sys.stderr)
        sys.exit(1)

    conn = sqlite3.connect(str(db_path))
    cursor = conn.cursor()

    # Default step to current max
    step = args.step
    if step is None:
        cursor.execute(
            "SELECT COALESCE(MAX(step_number), 0) FROM actions WHERE run_id = ?",
            (run_id,),
        )
        step = cursor.fetchone()[0]

    cursor.execute(
        """INSERT INTO findings
           (run_id, step_number, finding_type, severity, description)
           VALUES (?, ?, ?, ?, ?)""",
        (run_id, step, args.type, args.severity, args.description),
    )
    conn.commit()
    conn.close()

    print(f"Finding logged: [{args.severity}] {args.type} at step {step}")


if __name__ == "__main__":
    main()
