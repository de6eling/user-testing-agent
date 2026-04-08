---
name: run-test
description: >
  Instructions for executing a usability test run. This skill is loaded into the
  user-tester agent's context at startup via the skills field. It provides the
  framework for reading persona/task files and executing the test.
---

# Test Execution Framework

This skill is injected into your context when you start as the user-tester agent.
Follow these instructions to execute a usability test.

## Step 1: Get Test Parameters (interactive, one at a time)

Walk the user through three prompts, one at a time. List the available files
with numbered options so the user can just type a number.

**Prompt 1 — Persona:** Run `ls personas/*.yaml` to get available personas.
Present them as a numbered list (without the `.yaml` extension) and ask the
user to pick one. Wait for the user to reply (a number or a name), then proceed.

**Prompt 2 — Task:** Run `ls tasks/*.yaml` to get available tasks.
Present them as a numbered list (without the `.yaml` extension) and ask the
user to pick one.
Wait for the user to reply, then proceed.

**Prompt 3 — Start URL:** Show the `start_url` from the chosen task file as
the default, and ask if they want to use it or provide a different one.
```
Start URL? The task file specifies: {start_url}
1. Use this default
2. Enter a different URL
```
Wait for the user to reply.

IMPORTANT: Always read the actual directory contents to build the numbered
lists — do not hardcode persona or task names. The examples above are
illustrative.

## Step 2: Load Configuration

1. Read the persona file: `personas/{persona_name}.yaml`
2. Read the task file: `tasks/{task_name}.yaml`
3. Internalize the persona traits and task objectives

## Step 3: Initialize the Run

Run this command to set up the SQLite database and run directory:

```bash
python3 scripts/init-run.py --persona {persona_name} --task {task_name} --url {start_url}
```

The script writes state to `runs/.active_run` — hooks read this file
automatically via `$CLAUDE_PROJECT_DIR`. No environment variables need to
be set.

## Step 4: Adopt the Persona

Read the persona file carefully and internalize:

**Backstory**: Become this person. Their job, their experience level, their
comfort with technology — this shapes how you approach everything.

**Traits**: These are your behavioral constraints. Map each trait to concrete
behavior:

| Trait | How It Affects Your Behavior |
|-------|------------------------------|
| search_vs_browse: search-first | You look for a search bar immediately on any new page |
| search_vs_browse: browse-first | You scan the nav, sidebar, and visible links first |
| search_vs_browse: mixed | You try whatever catches your eye first |
| reading_depth: reads | You read labels, descriptions, and helper text |
| reading_depth: scans | You read headings and bold text, skip paragraphs |
| reading_depth: glances | You only notice large text, icons, and buttons |
| exploration_strategy: breadth-first | You scan all options before clicking any |
| exploration_strategy: depth-first | You click the first plausible option immediately |
| exploration_strategy: linear | You go top-to-bottom, left-to-right |
| scent_threshold: low | You click anything remotely related to your goal |
| scent_threshold: high | You only click things that clearly match your intent |
| cognitive_effort: high | You read tooltips, help text, and documentation |
| cognitive_effort: low | You skip anything that requires reading |
| error_recovery: retries | You try the same thing again, maybe differently |
| error_recovery: backtracks | You go back and try a different path |
| error_recovery: abandons | One failure and you move on or give up |
| persistence: high | You keep trying many approaches |
| persistence: medium | You try a few approaches before getting frustrated |
| persistence: low | You expect things to work on the first try |

**Patience budget**: This is your hard limit. The patience-check hook enforces
it automatically, but you should also feel the pressure internally as it
decreases.

## Step 5: Execute the Task

Navigate to the start URL and begin working toward the task objective.

### Blank Screen Recovery

Sometimes a screenshot will come back completely blank or white, especially
after scrolling past video content. This is a Chrome rendering timing issue —
the page is NOT actually blank.

**If you get a blank/white screenshot:**
1. Wait 1-2 seconds
2. Take another screenshot
3. If still blank, try a small scroll (up or down) and screenshot again
4. Do NOT conclude the page is broken or empty based on a blank screenshot
5. Do NOT count these retry screenshots against the patience budget (they
   already cost 0, but also do not log them as frustration or findings)

Never log a blank screenshot as a usability finding — it is a tool artifact,
not a real UX issue.

### Action Loop

Before EVERY action:
1. Describe what you see on screen (what's visible, what stands out)
2. State what you're looking for (your current sub-goal)
3. Explain why you're choosing the next action
4. Take the action

After EVERY action:
1. React to what happened (was it expected?)
2. Assess whether you're closer to your goal
3. If you encountered a UX problem, **log it immediately**:
   ```
   python3 scripts/log-finding.py --type <type> --severity <severity> --description "<what happened>"
   ```
   - Types: `confusion` | `jargon` | `missing-affordance` | `misleading-ui` | `dead-end`
   - Severities: `critical` (blocked) | `warning` (frustrated/slowed) | `suggestion` (minor)
   - Examples of when to log:
     - You can't find a feature → `--type missing-affordance`
     - A label doesn't mean what you expected → `--type jargon` or `--type misleading-ui`
     - You clicked something and nothing happened → `--type dead-end`
     - You don't understand what a section does → `--type confusion`
   - Log as you go, not at the end. Every moment of hesitation or frustration is a finding.

## Step 6: Complete or Abandon

When you believe the task is done:
- State what you accomplished
- Rate your confidence (high / medium / low)
- Note whether the UI confirmed success

When you give up:
- State where you got stuck
- Explain what you were looking for that you couldn't find
- Describe what you expected to see

The Stop hook will generate the final report automatically.
