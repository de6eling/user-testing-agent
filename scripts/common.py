"""
common.py — Shared utilities for hook scripts
==============================================

Single source of truth for action classification, patience costs,
and active-run state loading. All hook scripts import from here
instead of maintaining their own copies.
"""

import json
import os
from pathlib import Path


# Deterministic cost per action type — used by both patience-check (pre)
# and log-action (post) to keep patience accounting consistent.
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
    "javascript": 0,
    "other": 0,
}


def classify_action(tool_name: str, tool_input: dict) -> str:
    """Derive a human-readable action type from the tool name.

    This is the canonical version — do not duplicate elsewhere.
    """
    name = tool_name.lower()
    if "navigate" in name:
        return "navigate"
    if "computer" in name:
        action = tool_input.get("action", "")
        if action in ("click", "left_click", "right_click", "double_click", "triple_click"):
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
    if "javascript" in name:
        return "javascript"
    if "tabs" in name:
        return "tab"
    return "other"


def load_active_run() -> tuple:
    """Read run_id and db_path from the .active_run state file.

    Returns (run_id, db_path) or (None, None) if no active run.
    Uses CLAUDE_PROJECT_DIR env var (set by hooks), falling back to
    deriving the project root from this file's location.
    """
    project_dir = os.environ.get("CLAUDE_PROJECT_DIR", "")
    if not project_dir:
        project_dir = str(Path(__file__).resolve().parent.parent)
    active_run_file = Path(project_dir) / "runs" / ".active_run"
    if not active_run_file.exists():
        return None, None
    try:
        with open(active_run_file) as f:
            data = json.load(f)
        return data.get("run_id"), data.get("db_path")
    except (json.JSONDecodeError, OSError):
        return None, None
