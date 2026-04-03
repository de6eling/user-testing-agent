#!/usr/bin/env python3
"""
init-run.py — Initializes a new test run
=========================================

WHAT THIS DOES:
  Creates a new run directory under runs/, initializes the SQLite database
  from the schema, and populates run_meta with the persona and task info.

  Prints environment variable export commands so the agent can set
  RUN_ID and RUN_DB_PATH for the hook scripts.

HOW IT'S CALLED:
  python3 scripts/init-run.py --persona <name> --task <name> --url <start_url>

  The agent calls this at the start of a test run.

OUTPUT:
  Prints the run_id, db path, and env var instructions to stdout.
"""

import argparse
import json
import os
import sqlite3
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path


def load_yaml_simple(filepath: str) -> dict:
    """Minimal YAML-like parser for our simple persona/task files.
    Handles key: value pairs and nested structures with indentation."""
    result = {}
    current_key = None
    current_dict = None

    with open(filepath) as f:
        for line in f:
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue

            if ":" in stripped:
                key, _, value = stripped.partition(":")
                key = key.strip()
                value = value.strip()

                if value:
                    # Try to parse as number
                    try:
                        value = int(value)
                    except ValueError:
                        try:
                            value = float(value)
                        except ValueError:
                            # Remove quotes if present
                            if (value.startswith('"') and value.endswith('"')) or \
                               (value.startswith("'") and value.endswith("'")):
                                value = value[1:-1]

                    if current_dict is not None and line.startswith("  "):
                        current_dict[key] = value
                    else:
                        result[key] = value
                        current_key = key
                        current_dict = None
                else:
                    # Start of a nested dict
                    result[key] = {}
                    current_key = key
                    current_dict = result[key]

    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--persona", required=True, help="Persona filename (without .yaml)")
    parser.add_argument("--task", required=True, help="Task filename (without .yaml)")
    parser.add_argument("--url", required=True, help="Starting URL")
    args = parser.parse_args()

    project_dir = Path(__file__).parent.parent
    personas_dir = project_dir / "personas"
    tasks_dir = project_dir / "tasks"

    # Load persona
    persona_path = personas_dir / f"{args.persona}.yaml"
    if not persona_path.exists():
        print(f"Error: Persona file not found: {persona_path}", file=sys.stderr)
        sys.exit(1)

    persona = load_yaml_simple(str(persona_path))
    patience_budget = persona.get("patience_budget", 20)

    # Load task
    task_path = tasks_dir / f"{args.task}.yaml"
    if not task_path.exists():
        print(f"Error: Task file not found: {task_path}", file=sys.stderr)
        sys.exit(1)

    # Generate run
    run_id = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S") + "_" + uuid.uuid4().hex[:8]
    run_dir = project_dir / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "screenshots").mkdir(exist_ok=True)

    db_path = run_dir / "run.db"

    # Initialize database
    schema_path = project_dir / "db" / "schema.sql"
    conn = sqlite3.connect(str(db_path))
    conn.executescript(schema_path.read_text())

    conn.execute(
        """INSERT INTO run_meta
           (run_id, persona_name, task_name, start_url, started_at,
            patience_budget, patience_remaining)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (
            run_id,
            args.persona,
            args.task,
            args.url,
            datetime.now(timezone.utc).isoformat(),
            patience_budget,
            patience_budget,
        ),
    )
    conn.commit()
    conn.close()

    # Write active run state for hook scripts to read
    active_run_file = project_dir / "runs" / ".active_run"
    active_run_data = {
        "run_id": run_id,
        "db_path": str(db_path),
        "run_dir": str(run_dir),
    }
    with open(active_run_file, "w") as f:
        json.dump(active_run_data, f, indent=2)

    # Output for the agent
    print(f"Run initialized successfully.")
    print(f"  Run ID: {run_id}")
    print(f"  Database: {db_path}")
    print(f"  Screenshots: {run_dir}/screenshots/")


if __name__ == "__main__":
    main()
