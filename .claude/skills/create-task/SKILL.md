---
name: create-task
description: >
  Interactive dialog for building task YAML files. Explores the target
  codebase to find routes, components, and API endpoints that define
  success criteria. Save to tasks/.
allowed-tools: Read, Write, Grep, Glob, Bash, AskUserQuestion, Agent
---

# Create Task

Build a task definition file through an interactive dialog, using codebase
exploration to generate success criteria.

**Important**: Ask the user ONE question at a time. Wait for their answer before
proceeding.

## Phase 1: Task Description

Ask the user:

> "What should the user be trying to accomplish? Describe the task in plain
> language, the way you'd tell a real user. For example:
> - 'Update the background image on your tracking page'
> - 'Find out how your brand is doing with exchanges'
> - 'Set up a new return policy for holiday orders'"

From their response, draft a `name` (kebab-case like `update-tracking-bg`)
and a `description` (the task as the user would understand it).

## Phase 2: Starting Point

Ask:
> "Where should the user start? Give me a URL path or describe the page.
> For example: '/home', '/dashboard', or 'the main dashboard after login'
>
> (Remember: the agent doesn't handle login. The user will already be
> logged in when the test starts.)"

## Phase 3: Explore the Codebase for Success Criteria

Read `ux-agent.config.yaml` to check if `target_repo` is set. If it is NOT
set (or is commented out), skip the codebase exploration and go straight to
Phase 4 — ask the user to describe success criteria manually instead.

If `target_repo` IS set, use an Explore agent to search the target codebase for:

1. **Routes**: Find the route definitions that correspond to the feature
   the task is about. Look for route files, page components, or URL patterns.

2. **Components**: Find the key UI components the user would need to interact
   with to complete the task (buttons, forms, modals, etc.).

3. **API endpoints**: Find the API calls the frontend makes when the action
   is completed (PUT, POST, PATCH requests that persist the change).

Present your findings:

> "I explored the codebase and found:
>
> **Target route**: `/tracking/customize` (in `src/pages/tracking/customize.tsx`)
> **Key components**: BackgroundUploader, ColorPicker, PreviewPane
> **API endpoint**: `PUT /api/tracking/settings` saves the configuration
>
> This means success looks like:
> 1. The user navigates to the tracking customization page
> 2. The user interacts with the background controls
> 3. The change is saved (ideally the UI confirms it)
>
> Does this match your understanding? Anything to add or correct?"

## Phase 4: Define Success Criteria

Based on the exploration and user confirmation, define success criteria as
checkpoints the agent should reach:

- **navigation_target**: The route/page the user needs to find
- **interaction_targets**: Key elements they need to interact with
- **completion_signal**: What indicates the task was done (API call, toast
  message, page change, etc.)

## Phase 5: Difficulty Assessment

Ask:
> "How hard should this be for a competent user who knows the product?
> - **easy**: Obvious path, 3-5 clicks
> - **moderate**: Requires some navigation, 5-10 clicks
> - **hard**: Buried feature, non-obvious path, 10+ clicks
>
> This helps calibrate our expectations when scoring."

## Phase 6: Review and Save

Present the complete task:

```yaml
name: {name}
description: "{description}"
start_url: "{url_or_path}"

success_criteria:
  navigation_target: "{route}"
  interaction_targets:
    - "{component_1}"
    - "{component_2}"
  completion_signal: "{what_indicates_success}"

difficulty: {easy/moderate/hard}

codebase_references:
  route_file: "{path_to_route_file}"
  components:
    - "{path_to_component_1}"
    - "{path_to_component_2}"
  api_endpoint: "{endpoint}"
```

Ask: "Does this look right? Any changes?"

Once confirmed, save to `tasks/{name}.yaml`.
