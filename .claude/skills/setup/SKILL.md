---
name: setup
description: >
  Interactive first-run wizard. Configures the app URL, creates a starter
  persona and task, and gets the user ready to run their first test.
allowed-tools: Read, Write, Edit, AskUserQuestion, Glob
---

# Setup Wizard

Guide the user through first-time setup with a friendly, non-technical tone.
Ask ONE question at a time. Never ask multiple questions in one message.

## Step 1: Welcome

Print this exactly:

> **Welcome to the User Testing Agent!**
>
> I'll help you set up in about 2 minutes. I just need three things:
> 1. The URL of the app you want to test
> 2. A user persona (who is doing the testing)
> 3. A task (what they're trying to do)
>
> Let's start.

## Step 2: App URL

Ask:

> "What's the URL of the web app you want to test? This can be any web app —
> yours, a competitor's, a tool you're evaluating, anything with a URL.
>
> **Important:** This agent does NOT log in for you. If the app requires
> authentication, give me the URL of the page you land on **after** you've
> logged in (e.g. `https://app.example.com/dashboard`). If it doesn't
> require login, any starting URL is fine.
>
> You'll log into Chrome yourself before each test — the agent takes over
> from there."

Validate that it looks like a URL (starts with http:// or https://).
If not, gently ask again.

Once you have it, extract just the origin (scheme + host, e.g. `https://app.example.com`)
and save the path portion (e.g. `/dashboard`) separately for use as the default
start_url in Step 4.

Write `ux-agent.config.yaml` with just the origin:

```yaml
# User Testing Agent Configuration
# To test a different app, change the URL below or re-run /setup

base_urls:
  production: {ORIGIN}

default_env: production
```

Do NOT read the config file back after writing it. Just confirm and move on:

> "Got it — I've saved **{ORIGIN}** as your app URL."

Then immediately proceed to Step 3. Do not pause or read any files.

## Step 3: Persona

Ask:

> "Now let's create a test persona. Who are you testing for?
>
> Pick one of these or describe your own:
> - **Impatient new user** — rushes through, low patience, gives up fast
> - **Careful first-timer** — reads everything, explores cautiously, persistent
> - **Custom** — describe the person and I'll build the persona"

If they pick a preset, use these values:

**Impatient new user:**
```yaml
name: impatient-new-user
backstory: >
  I just signed up for this app and I'm trying it out for the first time.
  I don't have time to read instructions — if something isn't obvious in
  a few clicks, I'll get frustrated and look for an alternative.

traits:
  search_vs_browse: browse-first
  reading_depth: glances
  exploration_strategy: depth-first
  scent_threshold: high
  cognitive_effort: low
  error_recovery: abandons
  persistence: low

patience_budget: 15
```

**Careful first-timer:**
```yaml
name: careful-first-timer
backstory: >
  I'm evaluating this app for my team. I want to understand what it can
  do before I commit. I'll read the labels, explore the menus, and try
  different approaches if the first one doesn't work.

traits:
  search_vs_browse: mixed
  reading_depth: reads
  exploration_strategy: breadth-first
  scent_threshold: low
  cognitive_effort: high
  error_recovery: backtracks
  persistence: high

patience_budget: 35
```

If they say **Custom**, ask:
> "Describe this person in a sentence or two — their role, tech comfort level,
> and how patient they are."

Then map their description to trait values (use your judgment) and present the
YAML for confirmation before saving.

Save the persona to `personas/{name}.yaml`.

Confirm:
> "Persona saved: **{name}**"

## Step 4: Task

Ask:

> "Last thing — what should this persona try to do in your app?
> Describe it the way you'd tell a real person, like:
> - 'Create a new project and invite a team member'
> - 'Find the billing page and update the payment method'
> - 'Set up an email notification for new orders'"

From their response, generate:
- `name`: kebab-case (e.g. `create-new-project`)
- `description`: their words, cleaned up slightly
- `start_url`: ask "What page should they start on? Just the path is fine, like `/dashboard`. This is where the agent will begin navigating — you'll already be logged in at this point."

Then build the task YAML:

```yaml
name: {name}
description: "{description}"
start_url: "{start_url}"

success_criteria:
  navigation_target: "{infer from description}"
  interaction_targets:
    - "{infer from description}"
  completion_signal: "{infer from description}"

difficulty: moderate
```

Present for confirmation, then save to `tasks/{name}.yaml`.

## Step 5: Done

Print:

> **You're all set!** Here's how to run your first test:
>
> 1. Open Chrome and **log into your app** (the agent doesn't handle login)
> 2. Navigate to the starting page for your task
> 3. Start Claude Code with Chrome connected:
>    ```
>    claude --chrome
>    ```
> 4. Type `@user-tester` to invoke the test agent
> 5. Type `/run-test` — it will ask you to pick a persona and task, then
>    begin the test
>
> Or launch the agent directly: `claude --chrome --agent user-tester`
>
> The agent will navigate your app as that persona and produce a usability
> report in the `runs/` directory.
>
> **Other things you can do:**
> - `/create-persona` — build more personas
> - `/create-task` — build more tasks
> - `ux-test list personas` — see available personas
> - `ux-test list tasks` — see available tasks
