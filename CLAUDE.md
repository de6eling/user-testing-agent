# User Testing Agent

AI-powered usability testing tool that uses Claude with browser automation to simulate
real users navigating a web application. Personas with configurable behavioral traits
attempt tasks and produce detailed usability reports.

## Project Structure

- `.claude/agents/user-tester.md` — The test runner agent (launched with `claude --agent user-tester`)
- `.claude/skills/create-persona/` — Interactive skill for building persona YAML files
- `.claude/skills/create-task/` — Interactive skill for building task YAML files (explores target repo for success criteria)
- `.claude/skills/run-test/` — Skill loaded into the agent's context with test execution instructions
- `scripts/` — Hook scripts for logging, patience tracking, run initialization, and report generation
- `personas/` — Persona definition YAML files
- `tasks/` — Task definition YAML files
- `runs/` — Output directory for test runs (SQLite dbs, screenshots, reports)
- `viewer/` — Vite timeline viewer (Phase 2)
- `db/schema.sql` — SQLite schema for run databases

## Configuration

`ux-agent.config.yaml` contains:
- `base_urls`: production and staging URLs for the target application
- `target_repo` (optional): path to the app's source code (used by `/create-task` for route exploration)

## Running a Test

1. Open Chrome and log into a test account on the target environment
2. Navigate to the starting page
3. Run `claude --chrome --agent user-tester`
4. Provide the persona name, task name, and starting URL
5. The agent navigates using `claude-in-chrome` tools while hooks log every action to SQLite
6. When the patience budget is depleted or the task is complete, a report is generated in `runs/`

## Persona Trait System

Traits are enumerated sliders grounded in UX research:
- **search_vs_browse** (Perfetti/Spool): search-first / browse-first / mixed
- **reading_depth** (Nielsen F-pattern): reads / scans / glances
- **exploration_strategy** (Masson et al.): breadth-first / depth-first / linear
- **scent_threshold** (Information Foraging Theory): low / high
- **cognitive_effort** (Need for Cognition): high / low
- **error_recovery** (Reason's taxonomy): retries / backtracks / abandons
- **persistence** (Computer Self-Efficacy): high / medium / low
- **patience_budget**: integer (clicks + steps before giving up)

## Hook Scripts

All hook scripts follow the Claude Code hook pattern:
- Receive JSON on stdin with tool_name, tool_input, tool_response
- Exit 0 = success, exit 2 = block with stderr feedback
- Use `$CLAUDE_PROJECT_DIR` for path references in hook commands
