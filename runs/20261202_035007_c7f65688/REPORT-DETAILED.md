# Process Builder prototype — usability audit

**Build:** `http://127.0.0.1:8765/index.html` (repo `prototypes/process-builder`)
**Against:** `PRD.md` §5–6, `USER-TESTING.md` P1–P4
**Persona:** Mira Okafor (process owner), with P2 Daniel + P4 Lena spot-checks
**Run:** `20261202_035007_c7f65688` · 96 steps · 28 logged findings
**Verdict:** P1 can *walk* Describe → Shape → Test → Sign-off, but several make-or-break jobs from the PRD fail in this build. Compliance would not sign on evidence shown. The canvas is not a process-owner tool.

---

## What worked

- **New process → From a procedure** is findable (Recommended).
- Fit cards (Fixed / Mixed / Agentic) are readable; Mixed updates the banner copy.
- Fill-the-gaps chips + Clarity % communicate “we found vague SOP lines.”
- Test list + Expected vs Got on a failing case is the strongest screen.
- Preview as client exists and is a real customer upload mock.
- Case manager (P4) shows rule citation (`KYC-021, section 5`) and an agent summary.

---

## Critical (blocks the jobs in the PRD)

### 1. Mira cannot bring *her* SOP or name the process — PRD 6.3, T1.1
Set up has **no process-name / goal field**. Clicking the drop zone attaches a canned `ownership-onboarding-handbook.pdf` with **no file picker**. The process is auto-named “Business onboarding.” Continue is disabled until that fake file appears, with no explanation.

**Impact:** T1.1 success (“names the process, uploads the SOP”) fails. She thinks the tool ingested her handbook; it did not.

### 2. Canvas is an engineer palette — PRD non-goals, Mira quote
Left rail: MCP, Code, Repeat, Run in parallel, End. PRD §2 non-goals include Repeat / Run in parallel / End. Mira does not code and does not know MCP (`USER-TESTING` P1 fears). Three-column layout puts the stage inspector **below the fold**.

**Impact:** Make-or-break builder job is framed as a workflow-builder, not “tell me what you need.”

### 3. Daniel cannot sign on the evidence shown — T2.3, T2.5
Compliance view: **46 of 50** past cases match, **no failing cases**, no replay, no SOP-line diff. **See every rule** is a toast stub (`Opens every rule with its policy source`) — list never opens. **Sign** is one click, no coverage statement, still as “Alex Morgan Admin.”

**Impact:** PRD verification target “Compliance heads would sign and name the evidence” fails. He would refuse.

---

## High (slows, misleads, or breaks a named task)

| # | Issue | UX / UI / Fn | Task |
|---|---|---|---|
| 4 | Process list missing stat cards + My Processes / Templates tabs; sample cards not labelled sample | UX, UI vs PRD 6.1 | T1.1 |
| 5 | New process is a cramped dropdown overlapping Card replacement, not three equal entries | UI vs PRD 6.2 | T1.1 |
| 6 | Reading auto-advances; no “what we found” results screen | UX vs PRD 6.4, T1.2 | T1.2 |
| 7 | Fit is **3** types not PRD 6.6 two cards; stepper is **7** tabs not 5 | UX vs PRD 5 | T1.3 |
| 8 | Clarity 92% unexplained; “1 not connected” chip not an action | UX jargon | T1.2, T1.8 |
| 9 | Vague / Conflict pills have no legend; SOP skips line 3 | UX | T1.4 |
| 10 | Gap answers auto-advance after ~260ms, no Next — looks broken | UX / Fn | T1.4 |
| 11 | Agentic stages default **Autonomous**; Human assisted **30** has no unit (working days, PRD §12) | UX | T1.5 |
| 12 | Connect on Tools is instant, no IT/admin, no environment | Fn / misleading | T1.8, P3 |
| 13 | No Add rule; T1.6 (never contact client without RM) has no matching control | UX / Fn | T1.6 |
| 14 | Suggested test fix becomes a permanent rule in one click; does not re-run | UX / Fn | T1.7 |
| 15 | Sign-off tab stays disabled until Continue; Mira may think she is stuck | UX | T1.8 |
| 16 | Watch KPIs (86% / 78% / 35 min) look real; Sample data chip is tiny | UX vs USER-TESTING §6 | T1.10 |
| 17 | After sign, still **Draft · v1**; working copy vs published not shown | UX / Fn | T1.9–T1.10 |
| 18 | P4: three equal actions, no safest path; no “if you do nothing” | UX | T4.2, T4.4 |
| 19 | No Acting-as role; chrome nav (Dashboard, Marketplace…) is dead | Fn | all |

---

## UI (layout / visual)

- **Continue** lives in the header on most steps, jumps **left of the stepper** on Rules (`Confirm and continue`).
- Canvas is three cramped columns; palette labels truncate (`MCP s…`).
- Access level on Tools is icon-only (eye / pencil / currency) with no text.
- After Mixed is selected, the panel title stays **“What an agentic process adds.”**
- Gain bars (Large / Some) still read as scores despite “shown as levels, not numbers.”
- Checkmarks on Sign-off replace the **rings** described in T1.8 / PRD review.

---

## Functions (stubs, lies, missing)

| Control | What happens |
|---|---|
| SOP upload | Fake attach, no picker |
| Reading | Instant skip, no staged progress you can read |
| Connect (Screen a party) | Clears “not connected” immediately |
| See every rule | Toast only |
| Ask for changes | Not exercised; likely stub |
| Go live / Patch-Minor-Major | Not completed; no version bump UI seen on signed screen |
| Dashboard / Context Graph / … | No navigation |
| Hash `#live` | Watch loads even while tab is disabled |
| Add a real case / Replay 50 | Not proven; Replay exists as a button |

P3 (Priya): Add OpenAPI, drift, promote Staging, rollback — **not present** as real flows on this path. Tools is a toggle grid.

P5 (RM): not in this build’s happy path.

---

## Task scorecard (P1, this session)

| Task | Result |
|---|---|
| T1.1 Start / New process | Partial — found New process; could not name or upload own SOP |
| T1.2 After reading | Fail — no results screen; Clarity unexplained |
| T1.3 Fixed vs agent | Partial — 3 types, picked Mixed with a reason; Recommended bias still strong |
| T1.4 Fill gaps | Pass with friction — auto-advance confusion |
| T1.5 Human review step | Partial — switched Ownership reviewed to Human assisted; 30 days unit missing |
| T1.6 Never contact without RM | Fail — no matching rule to create |
| T1.7 Failed test | Partial — Expected/Got good; blind Add rule; no auto re-run |
| T1.8 Send to Compliance | Pass once connected + tests green; disabled-state diagnosis not forced |
| T1.9 Publish | Partial — Sign then Ready to go live; no Patch/Minor/Major |
| T1.10 Working copy later | Fail — Watch sample data, still Draft, no working-copy story |
| T1.11 Preview as client | Pass |

**Builder completion (PRD measure):** this session reached Sign-off / Go live **with prototype shortcuts** (canned SOP, fake Connect, toast stubs). A real Mira without those shortcuts would stall at Set up and Canvas.

---

## What to fix first (order)

1. Set up: name + real upload (or honest “use sample SOP”).
2. Canvas: hide Code/MCP/Repeat from process-owner; inspector above the fold.
3. Compliance: failing cases + real rule list + what Sign covers. Kill the toast stub.
4. Label sample data **large** on list + Watch.
5. Acting-as role + don’t show dead BOS chrome as links.
6. Human assisted: unit on days; don’t default high-risk stages to Autonomous.
7. Fill-the-gaps: explicit Next, not timed auto-advance.
8. Connect: handoff to platform admin, don’t fake it for the builder.

---

Raw log: `runs/20261202_035007_c7f65688/report.md` + `run.db`.
