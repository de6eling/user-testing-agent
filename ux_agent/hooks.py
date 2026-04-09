"""Browser-use callbacks for patience tracking and action logging."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from browser_use.agent.service import Agent

from .db import RunDB


# Map browser-use action names to our action types
ACTION_TYPE_MAP = {
    "click": "click",
    "navigate": "navigate",
    "input_text": "input_text",
    "scroll": "scroll",
    "send_keys": "type",
    "screenshot": "screenshot",
    "search_page": "search_page",
    "extract": "read_page",
    "find_elements": "read_page",
    "switch_tab": "tab",
    "close_tab": "tab",
    "go_back": "navigate",
    "get_dropdown_options": "read_page",
    "select_dropdown_option": "click",
    "upload_file": "type",
    "save_as_pdf": "other",
    "done": "done",
    "search": "navigate",
    "log_finding": "log_finding",
    "check_patience": "other",
}


def classify_action(action_name: str) -> str:
    return ACTION_TYPE_MAP.get(action_name, "other")


class RunHooks:
    """Wires browser-use Agent callbacks to our RunDB for logging and patience.

    Args:
        run_db: The RunDB instance for this test run.
        patience_costs: Optional per-persona patience cost overrides.
                       Keys are action types, values are integer costs.
                       Example: {"click": 2, "navigate": 2} for an impatient user
                       who burns patience faster on actions.
    """

    def __init__(self, run_db: RunDB, patience_costs: dict | None = None):
        self.db = run_db
        self.patience_costs = patience_costs

    async def on_step_end(self, agent: Agent):
        """Called after each agent step. Logs actions to SQLite."""
        output = agent.state.last_model_output
        if not output or not output.action:
            return

        # Each step can have multiple actions
        for action_model in output.action:
            # action_model is a dict-like with one key = action name
            action_dict = action_model.model_dump(exclude_none=True)
            for action_name, params in action_dict.items():
                if params is None:
                    continue
                action_type = classify_action(action_name)

                # Extract reasoning from the model output
                reasoning = ""
                if output.current_state:
                    parts = []
                    if output.current_state.evaluation_previous_goal:
                        parts.append(output.current_state.evaluation_previous_goal)
                    if output.current_state.memory:
                        parts.append(output.current_state.memory)
                    if output.current_state.next_goal:
                        parts.append(f"Next: {output.current_state.next_goal}")
                    reasoning = " | ".join(parts)

                # Find screenshot from this step
                screenshot_path = None
                if agent.history.history:
                    last_step = agent.history.history[-1]
                    if last_step.state and last_step.state.screenshot_path:
                        src = Path(last_step.state.screenshot_path)
                        if src.exists():
                            dest_name = f"step_{self.db.step_number + 1:04d}.png"
                            dest = self.db.screenshots_dir / dest_name
                            shutil.copy2(src, dest)
                            screenshot_path = f"screenshots/{dest_name}"

                self.db.log_action(
                    action_type=action_type,
                    tool_name=action_name,
                    reasoning=reasoning[:2000],
                    tool_input=params if isinstance(params, dict) else {},
                    screenshot_path=screenshot_path,
                    patience_costs=self.patience_costs,
                )

    async def should_stop(self) -> bool:
        """Return True when patience is exhausted."""
        return self.db.patience_remaining <= 0

    def frustration_level(self) -> str | None:
        """Return a frustration message if patience is getting low."""
        if self.db.patience_budget <= 0:
            return None
        ratio = self.db.patience_remaining / self.db.patience_budget
        remaining = self.db.patience_remaining
        budget = self.db.patience_budget

        if remaining <= 0:
            return (
                f"PATIENCE DEPLETED ({remaining}/{budget}). You have completely "
                f"lost patience. State where you are, what you were trying to do, "
                f"and what frustrated you. Then call 'done' immediately."
            )
        if ratio <= 0.15:
            return (
                f"[Frustration: HIGH — {remaining}/{budget} patience left] "
                f"You are very frustrated. You're seriously considering giving up. "
                f"If you don't find what you're looking for in the next click or two, "
                f"you'll abandon this task."
            )
        if ratio <= 0.30:
            return (
                f"[Frustration: MODERATE — {remaining}/{budget} patience left] "
                f"You're getting impatient. This is taking longer than expected. "
                f"You start looking for shortcuts or considering giving up."
            )
        return None
