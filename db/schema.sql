-- Schema for per-run SQLite databases
-- Each test run gets its own database at runs/{run_id}/run.db

CREATE TABLE IF NOT EXISTS run_meta (
    run_id TEXT PRIMARY KEY,
    persona_name TEXT NOT NULL,
    task_name TEXT NOT NULL,
    start_url TEXT NOT NULL,
    started_at TEXT NOT NULL,       -- ISO 8601
    finished_at TEXT,               -- ISO 8601, null if still running
    outcome TEXT,                   -- completed / abandoned / completed-incorrectly / error
    patience_budget INTEGER NOT NULL,
    patience_remaining INTEGER,
    total_steps INTEGER DEFAULT 0,
    total_clicks INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS actions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL,
    step_number INTEGER NOT NULL,
    timestamp TEXT NOT NULL,        -- ISO 8601
    tool_name TEXT NOT NULL,        -- e.g. mcp__claude-in-chrome__computer
    action_type TEXT,               -- click / type / scroll / navigate / screenshot / read_page
    target_element TEXT,            -- description of what was interacted with
    reasoning TEXT,                 -- the agent's reasoning for this action
    tool_input TEXT,                -- JSON of the full tool input
    tool_response_summary TEXT,     -- truncated response
    screenshot_path TEXT,           -- relative path to screenshot file
    patience_cost INTEGER DEFAULT 0,
    patience_remaining INTEGER,
    FOREIGN KEY (run_id) REFERENCES run_meta(run_id)
);

CREATE TABLE IF NOT EXISTS findings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL,
    step_number INTEGER,            -- which step triggered this finding
    finding_type TEXT NOT NULL,     -- confusion / jargon / missing-affordance / misleading-ui / dead-end
    severity TEXT NOT NULL,         -- critical / warning / suggestion
    description TEXT NOT NULL,
    screenshot_path TEXT,
    FOREIGN KEY (run_id) REFERENCES run_meta(run_id)
);

CREATE INDEX IF NOT EXISTS idx_actions_run ON actions(run_id, step_number);
CREATE INDEX IF NOT EXISTS idx_findings_run ON findings(run_id);
