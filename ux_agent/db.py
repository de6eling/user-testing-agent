"""Database operations for test runs."""

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .config import RUNS_DIR, SCHEMA_PATH


class RunDB:
    """Manages a single test run's SQLite database.

    Uses a shared connection with WAL mode for better concurrent access
    and batches writes within transactions.
    """

    def __init__(self, run_id: str, db_path: Path, run_dir: Path,
                 patience_budget: int):
        self.run_id = run_id
        self.db_path = db_path
        self.run_dir = run_dir
        self.screenshots_dir = run_dir / "screenshots"
        self.patience_budget = patience_budget
        self.patience_remaining = patience_budget
        self._step_number = 0
        self._conn: sqlite3.Connection | None = None

    @classmethod
    def create(cls, persona_name: str, task_name: str, start_url: str,
               patience_budget: int) -> "RunDB":
        run_id = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S") + "_" + uuid.uuid4().hex[:8]
        run_dir = RUNS_DIR / run_id
        run_dir.mkdir(parents=True, exist_ok=True)
        (run_dir / "screenshots").mkdir(exist_ok=True)

        db_path = run_dir / "run.db"

        conn = sqlite3.connect(str(db_path))
        conn.execute("PRAGMA journal_mode=WAL")
        conn.executescript(SCHEMA_PATH.read_text())
        conn.execute(
            """INSERT INTO run_meta
               (run_id, persona_name, task_name, start_url, started_at,
                patience_budget, patience_remaining)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (run_id, persona_name, task_name, start_url,
             datetime.now(timezone.utc).isoformat(),
             patience_budget, patience_budget),
        )
        conn.commit()
        conn.close()

        return cls(run_id, db_path, run_dir, patience_budget)

    @property
    def conn(self) -> sqlite3.Connection:
        """Lazy-initialize and reuse a single connection."""
        if self._conn is None:
            self._conn = sqlite3.connect(str(self.db_path))
            self._conn.execute("PRAGMA journal_mode=WAL")
        return self._conn

    def close(self):
        """Close the shared connection."""
        if self._conn is not None:
            self._conn.close()
            self._conn = None

    @property
    def step_number(self) -> int:
        return self._step_number

    def log_action(self, action_type: str, tool_name: str = "",
                   reasoning: str = "", tool_input: dict | None = None,
                   screenshot_path: str | None = None,
                   patience_costs: dict | None = None) -> int:
        """Log an action and return the new step number.

        Args:
            patience_costs: Optional override for patience cost mapping.
                           If None, uses the default costs.
        """
        self._step_number += 1

        default_costs = {
            "click": 1, "navigate": 1, "type": 1, "input_text": 1,
            "scroll": 0, "screenshot": 0, "read_page": 0,
            "tab": 0, "find": 0, "search_page": 0, "send_keys": 0,
            "extract": 0, "done": 0, "log_finding": 0, "other": 0,
        }
        costs = patience_costs if patience_costs is not None else default_costs
        cost = costs.get(action_type, 0)
        self.patience_remaining = max(0, self.patience_remaining - cost)

        c = self.conn
        c.execute(
            """INSERT INTO actions
               (run_id, step_number, timestamp, tool_name, action_type,
                target_element, reasoning, tool_input, tool_response_summary,
                screenshot_path, patience_cost, patience_remaining)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (self.run_id, self._step_number,
             datetime.now(timezone.utc).isoformat(),
             tool_name, action_type, "", reasoning,
             json.dumps(tool_input or {})[:5000], "",
             screenshot_path, cost, self.patience_remaining),
        )
        c.execute(
            """UPDATE run_meta
               SET total_steps = ?,
                   total_clicks = total_clicks + ?,
                   patience_remaining = ?
               WHERE run_id = ?""",
            (self._step_number,
             1 if action_type == "click" else 0,
             self.patience_remaining, self.run_id),
        )
        c.commit()
        return self._step_number

    def log_finding(self, finding_type: str, severity: str,
                    description: str, step: int | None = None):
        c = self.conn
        c.execute(
            """INSERT INTO findings
               (run_id, step_number, finding_type, severity, description)
               VALUES (?, ?, ?, ?, ?)""",
            (self.run_id, step or self._step_number,
             finding_type, severity, description),
        )
        c.commit()

    def finalize(self) -> dict:
        """Finalize the run and return report data."""
        c = self.conn
        c.row_factory = sqlite3.Row

        c.execute(
            "UPDATE run_meta SET finished_at = ? WHERE run_id = ?",
            (datetime.now(timezone.utc).isoformat(), self.run_id),
        )
        c.commit()

        meta = dict(c.execute(
            "SELECT * FROM run_meta WHERE run_id = ?", (self.run_id,)
        ).fetchone())

        actions = [dict(r) for r in c.execute(
            "SELECT * FROM actions WHERE run_id = ? ORDER BY step_number",
            (self.run_id,)
        ).fetchall()]

        findings = [dict(r) for r in c.execute(
            "SELECT * FROM findings WHERE run_id = ? ORDER BY step_number",
            (self.run_id,)
        ).fetchall()]

        budget = meta.get("patience_budget", 0)
        remaining = meta.get("patience_remaining", 0)
        outcome = "abandoned" if remaining <= 0 else "completed"

        return {
            "run_id": self.run_id,
            "persona": meta["persona_name"],
            "task": meta["task_name"],
            "start_url": meta["start_url"],
            "outcome": outcome,
            "started_at": meta["started_at"],
            "finished_at": meta["finished_at"],
            "total_steps": meta.get("total_steps", len(actions)),
            "total_clicks": meta.get("total_clicks", 0),
            "patience_budget": budget,
            "patience_remaining": remaining,
            "patience_used_pct": round(100 - (remaining / budget * 100), 1) if budget > 0 else 0,
            "findings_count": len(findings),
            "findings": findings,
            "actions": actions,
        }
