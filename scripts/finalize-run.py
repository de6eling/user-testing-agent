#!/usr/bin/env python3
"""
finalize-run.py — Generates the final report when the agent stops
=================================================================

WHAT THIS DOES:
  When the user-tester agent finishes (either task completed, abandoned,
  or patience depleted), this script:
  1. Updates run_meta with the finish time
  2. Generates a summary report as JSON and markdown
  3. Saves the report to the run directory

WHEN DOES IT RUN:
  Stop hook on the user-tester agent.

OUTPUT:
  Prints a brief summary to stdout. Saves detailed report to
  runs/{run_id}/report.md and runs/{run_id}/report.json.
"""

import json
import os
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path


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


def parse_transcript_reasoning(transcript_path: str, started_at: str) -> list:
    """Parse the transcript JSONL to extract reasoning text for each tool call.

    The transcript has a wrapper format where each line is:
      {"type": "assistant"|"user", "message": {"role": ..., "content": [...]},
       "timestamp": "ISO8601", ...}

    Reasoning text appears in separate assistant messages BEFORE the message
    containing the tool_use. We accumulate text from assistant messages and
    attach it to the next chrome tool_use we encounter.

    Only includes entries after started_at (when init-run.py was called) to
    skip chrome calls from the setup phase (persona/task selection).

    Returns a list of dicts: {tool_name, tool_use_id, reasoning}
    ordered by appearance in the transcript.
    """
    results = []
    pending_text = []

    # Normalize the cutoff — strip timezone for simple comparison
    cutoff = started_at.replace("+00:00", "Z").rstrip("Z")

    try:
        with open(transcript_path) as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    entry = json.loads(line)
                except json.JSONDecodeError:
                    continue

                # Only look at assistant entries
                if entry.get("type") != "assistant":
                    continue

                # Skip entries before the run started
                ts = (entry.get("timestamp") or "").replace("Z", "").rstrip("Z")
                if ts and ts < cutoff:
                    continue

                message = entry.get("message", {})
                content = message.get("content", [])
                if not isinstance(content, list):
                    continue

                msg_text = []
                msg_tools = []
                for block in content:
                    if not isinstance(block, dict):
                        continue
                    if block.get("type") == "text":
                        msg_text.append(block.get("text", ""))
                    elif block.get("type") == "tool_use":
                        name = block.get("name", "")
                        if "mcp__claude-in-chrome__" in name:
                            msg_tools.append(block)

                if msg_tools:
                    all_text = pending_text + msg_text
                    reasoning = "\n\n".join(t for t in all_text if t.strip()).strip()
                    entry_ts = entry.get("timestamp", "")

                    for tool_block in msg_tools:
                        results.append({
                            "tool_name": tool_block.get("name", ""),
                            "tool_use_id": tool_block.get("id", ""),
                            "reasoning": reasoning,
                            "timestamp": entry_ts,
                        })
                        reasoning = ""

                    pending_text = []
                elif msg_text:
                    pending_text.extend(msg_text)
    except (OSError, Exception):
        pass
    return results


def backfill_reasoning(db_path: Path, run_id: str, transcript_path: str, started_at: str):
    """Match transcript reasoning to logged actions and update the DB.

    Matches by timestamp proximity — each DB action finds the closest
    transcript chrome tool call within a 5-second window.
    """
    reasoning_list = parse_transcript_reasoning(transcript_path, started_at)
    if not reasoning_list:
        return

    conn = sqlite3.connect(str(db_path))
    cursor = conn.cursor()

    cursor.execute(
        "SELECT id, step_number, tool_name, timestamp FROM actions WHERE run_id = ? ORDER BY step_number",
        (run_id,),
    )
    actions = cursor.fetchall()

    # Build a lookup: for each transcript entry, normalize its timestamp
    # Transcript timestamps look like "2026-04-03T23:10:22.001Z"
    # DB timestamps look like "2026-04-03T23:10:23.800911+00:00"
    def normalize_ts(ts: str) -> str:
        return ts.replace("+00:00", "").replace("Z", "").rstrip("Z")

    used = set()
    for action_id, step_number, tool_name, action_ts in actions:
        action_norm = normalize_ts(action_ts)

        # Find the best matching transcript entry by timestamp and tool name
        best_idx = None
        best_diff = 10.0  # max 10 second window

        for i, r in enumerate(reasoning_list):
            if i in used:
                continue
            r_ts = normalize_ts(r.get("timestamp", ""))
            if not r_ts:
                continue
            # Simple string-based comparison works for ISO timestamps
            # Calculate approximate seconds difference
            try:
                from datetime import datetime
                a_dt = datetime.fromisoformat(action_norm)
                r_dt = datetime.fromisoformat(r_ts)
                diff = abs((a_dt - r_dt).total_seconds())
            except (ValueError, TypeError):
                continue

            if diff < best_diff:
                best_diff = diff
                best_idx = i

        if best_idx is not None and reasoning_list[best_idx]["reasoning"]:
            used.add(best_idx)
            cursor.execute(
                "UPDATE actions SET reasoning = ? WHERE id = ?",
                (reasoning_list[best_idx]["reasoning"][:5000], action_id),
            )

    conn.commit()
    conn.close()


def main():
    # Consume stdin
    try:
        input_data = json.loads(sys.stdin.read())
    except (json.JSONDecodeError, Exception):
        input_data = {}

    run_id, db_path = load_active_run()

    if not db_path or not run_id:
        print("No active run to finalize.")
        sys.exit(0)

    db_path = Path(db_path)
    if not db_path.exists():
        print("Run database not found.")
        sys.exit(0)

    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    # Update finish time and get started_at for transcript filtering
    cursor.execute(
        "UPDATE run_meta SET finished_at = ? WHERE run_id = ?",
        (datetime.now(timezone.utc).isoformat(), run_id),
    )
    cursor.execute("SELECT started_at FROM run_meta WHERE run_id = ?", (run_id,))
    started_at = cursor.fetchone()[0]
    conn.commit()
    conn.close()

    # Backfill reasoning from transcript before building the report
    transcript_path = input_data.get("transcript_path", "")
    if transcript_path:
        backfill_reasoning(db_path, run_id, transcript_path, started_at)

    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    # Load run meta
    cursor.execute("SELECT * FROM run_meta WHERE run_id = ?", (run_id,))
    meta = dict(cursor.fetchone())

    # Load all actions
    cursor.execute(
        "SELECT * FROM actions WHERE run_id = ? ORDER BY step_number",
        (run_id,),
    )
    actions = [dict(row) for row in cursor.fetchall()]

    # Load findings
    cursor.execute(
        "SELECT * FROM findings WHERE run_id = ? ORDER BY step_number",
        (run_id,),
    )
    findings = [dict(row) for row in cursor.fetchall()]

    conn.close()

    # Determine outcome
    budget = meta.get("patience_budget", 0)
    remaining = meta.get("patience_remaining", 0)
    outcome = meta.get("outcome", "unknown")
    if outcome == "unknown" or not outcome:
        if remaining <= 0:
            outcome = "abandoned"
        else:
            outcome = "completed"

    # Build report
    total_steps = meta.get("total_steps", len(actions))
    total_clicks = meta.get("total_clicks", 0)
    patience_pct = (remaining / budget * 100) if budget > 0 else 0

    report = {
        "run_id": run_id,
        "persona": meta["persona_name"],
        "task": meta["task_name"],
        "start_url": meta["start_url"],
        "outcome": outcome,
        "started_at": meta["started_at"],
        "finished_at": meta["finished_at"],
        "total_steps": total_steps,
        "total_clicks": total_clicks,
        "patience_budget": budget,
        "patience_remaining": remaining,
        "patience_used_pct": round(100 - patience_pct, 1),
        "findings_count": len(findings),
        "findings": findings,
        "action_summary": [
            {
                "step": a["step_number"],
                "action": a["action_type"],
                "reasoning": (a.get("reasoning") or "")[:200],
                "screenshot": a.get("screenshot_path"),
            }
            for a in actions
        ],
    }

    run_dir = db_path.parent

    # Save JSON report
    with open(run_dir / "report.json", "w") as f:
        json.dump(report, f, indent=2)

    # Save markdown report
    md_lines = [
        f"# Usability Test Report",
        f"",
        f"**Run ID:** {run_id}",
        f"**Persona:** {meta['persona_name']}",
        f"**Task:** {meta['task_name']}",
        f"**Start URL:** {meta['start_url']}",
        f"**Outcome:** {outcome}",
        f"**Started:** {meta['started_at']}",
        f"**Finished:** {meta['finished_at']}",
        f"",
        f"## Metrics",
        f"",
        f"| Metric | Value |",
        f"|--------|-------|",
        f"| Total Steps | {total_steps} |",
        f"| Total Clicks | {total_clicks} |",
        f"| Patience Budget | {budget} |",
        f"| Patience Remaining | {remaining} |",
        f"| Patience Used | {report['patience_used_pct']}% |",
        f"| Findings | {len(findings)} |",
        f"",
        f"## Action Timeline",
        f"",
    ]

    for a in actions:
        reasoning = (a.get("reasoning") or "")[:300]
        md_lines.append(f"### Step {a['step_number']}: {a['action_type']}")
        md_lines.append(f"")
        if reasoning:
            md_lines.append(f"> {reasoning}")
            md_lines.append(f"")
        if a.get("screenshot_path"):
            md_lines.append(f"![Step {a['step_number']}]({a['screenshot_path']})")
            md_lines.append(f"")

    if findings:
        md_lines.append(f"## Usability Findings")
        md_lines.append(f"")
        for f_item in findings:
            md_lines.append(
                f"- **[{f_item['severity']}]** {f_item['finding_type']}: "
                f"{f_item['description']}"
            )
        md_lines.append(f"")

    with open(run_dir / "report.md", "w") as f:
        f.write("\n".join(md_lines))

    # Clean up active run file
    project_dir = os.environ.get("CLAUDE_PROJECT_DIR", "")
    if project_dir:
        active_run_file = Path(project_dir) / "runs" / ".active_run"
        if active_run_file.exists():
            active_run_file.unlink()

    # Print summary
    print(f"Run {run_id} finalized.")
    print(f"  Outcome: {outcome}")
    print(f"  Steps: {total_steps}, Clicks: {total_clicks}")
    print(f"  Patience: {remaining}/{budget} ({report['patience_used_pct']}% used)")
    print(f"  Findings: {len(findings)}")
    print(f"  Report: {run_dir}/report.md")

    sys.exit(0)


if __name__ == "__main__":
    main()
