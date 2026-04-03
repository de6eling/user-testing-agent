---
name: create-persona
description: >
  Interactive dialog for building persona YAML files. Walk through each
  behavioral trait with examples, collect a backstory, and save to personas/.
allowed-tools: Read, Write, AskUserQuestion
---

# Create Persona

Build a persona definition file through an interactive dialog.

**Important**: Ask the user ONE question at a time. Wait for their answer before
proceeding. Never ask multiple questions in one message.

## Phase 1: Identity

Ask the user:

> "Who is this persona? Give me a brief description — their role, company size,
> tech comfort level. For example: 'Solo Shopify merchant, not technical, runs
> a small apparel brand' or 'Ops manager at a mid-market DTC brand, uses
> spreadsheets daily.'"

From their response, draft a `name` (kebab-case identifier like `impatient-owner`)
and a `backstory` paragraph (2-3 sentences, first person).

Present both and ask for confirmation or edits.

## Phase 2: Behavioral Traits

Walk through each trait one at a time. For each, explain what it means in
plain language and give the options.

### Trait 1: search_vs_browse
> "When this person lands on a new page, do they:
> - **search-first**: Look for a search bar immediately
> - **browse-first**: Scan the navigation and click around
> - **mixed**: Whatever catches their eye"

### Trait 2: reading_depth
> "How much does this person read on screen?
> - **reads**: Reads labels, descriptions, helper text
> - **scans**: Reads headings and bold text, skips paragraphs
> - **glances**: Only notices large text, icons, and buttons"

### Trait 3: exploration_strategy
> "When they see multiple options, do they:
> - **breadth-first**: Look at all options before choosing
> - **depth-first**: Click the first plausible thing immediately
> - **linear**: Go top-to-bottom, left-to-right"

### Trait 4: scent_threshold
> "How confident do they need to be before clicking something?
> - **low**: Clicks anything remotely related
> - **high**: Only clicks things that clearly match their intent"

### Trait 5: cognitive_effort
> "How much effort will they put into figuring things out?
> - **high**: Reads tooltips, help docs, instructions
> - **low**: Skips anything that requires reading"

### Trait 6: error_recovery
> "When something doesn't work, do they:
> - **retries**: Try the same thing again, maybe slightly differently
> - **backtracks**: Go back and try a completely different path
> - **abandons**: Give up on that approach immediately"

### Trait 7: persistence
> "Overall, how persistent are they?
> - **high**: Keeps trying many approaches
> - **medium**: Tries a few things before getting frustrated
> - **low**: Expects things to work on the first try"

### Patience Budget
> "How many actions (clicks, navigations) before they give up entirely?
> Suggestion: 10-15 for impatient users, 20-30 for moderate, 40+ for persistent.
> What number feels right for this persona?"

## Phase 3: Review and Save

Present the complete persona as a formatted preview:

```yaml
name: {name}
backstory: "{backstory}"

traits:
  search_vs_browse: {value}
  reading_depth: {value}
  exploration_strategy: {value}
  scent_threshold: {value}
  cognitive_effort: {value}
  error_recovery: {value}
  persistence: {value}

patience_budget: {number}
```

Ask: "Does this look right? Any changes?"

Once confirmed, save to `personas/{name}.yaml`.
