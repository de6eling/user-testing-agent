# Process Builder — test report (audit + post-fix verify)

**Target:** `http://127.0.0.1:8765/index.html` · BankingOS `prototypes/process-builder`  
**Against:** `PRD.md`, `USER-TESTING.md` (P1 Mira / P2 Daniel / P4 Lena)  
**Shipped as:** [banking-os-design#9](https://github.com/khoav87/banking-os-design/pull/9) (merged 2026-12-02)

| Run | Role | Scope |
|---|---|---|
| `20261202_035007_c7f65688` | Full agent usability pass (Mira + P2/P4 spot) | 98 steps · 28 findings · see that folder’s `REPORT-DETAILED.md` |
| `20261202_044448_5055798c` (this) | Post-fix verification | Browser spot-checks of shipped UX merges — **not** a full persona re-run |

---

## 1. What we tested (original audit)

**Persona / task:** Mira Okafor (`mira-process-owner`) · `p1-onboarding-procedure`  
**Path walked:** Processes list → New process → From a procedure → Setup → Reading → Fit → Gaps → Shape → Tools → Rules → Test → Sign-off → (Compliance preview, Watch where reachable)  
**Also spot-checked:** Compliance gate (Daniel), case manager (Lena)

### Covered surfaces

| Area | What was exercised |
|---|---|
| List | Process cards, New process menu |
| Setup | SOP attach, continue into reading |
| Fit / Describe | Fixed · Mixed · Agentic, clarity / gaps |
| Shape | Canvas, palette, inspector, rules chips |
| Tools | Connect stub, access toggles |
| Rules | Platform vs stage rules, limits |
| Test | Run all, failing case drawer, replay |
| Sign-off | Readiness, send, Compliance preview, Sign |
| Watch | KPIs, suggestions (when live path used) |
| Chrome | Banking OS shell nav |

### Verdict then

P1 can walk the flow, but make-or-break jobs failed: no real SOP/name, engineer canvas, Compliance toast stub / weak evidence, sample data looked live. Full critical/high list: `runs/20261202_035007_c7f65688/REPORT-DETAILED.md`.

---

## 2. What we changed (then re-checked)

| Fix | Re-check method | Result |
|---|---|---|
| Drop zone click attaches sample SOP (no “Use sample SOP” button) | Code + rebuild | Pass — clickable Empty → attached file row |
| Removed process name + past-cases toggle from setup | Code + rebuild | Pass — SOP-only panel |
| Sample **pills** on list cards (banner removed) | Browser `#list` | Pass — Sample on demo cards; full DS nav restored |
| Owner palette (stages only) | Code review of `PAL` | Pass — no MCP/Code/parallel in palette |
| Edge tab removed; gaps on Test + link from Shape | Code + rebuild strings | Pass — “Not covered yet” + gap CTA |
| Compliance gate owns match stats; See every rule drawer | Code + rebuild | Pass — drawer with mismatches + rules |
| Watch: Sample pill + single Improve strip | Code + rebuild | Pass |
| Working days copy | Code | Pass |
| Composed stepper (BankOS has no Stepper export) | Rebuild | Pass — numbers / checks replace line tabs |
| Full left nav from `BANKING_OS_NAV_PLANNED` | Browser | Pass — Marketplace, Processes, Run, Admin entries |

### Not re-tested as a full session

- End-to-end Mira path with patience budget / finding hooks  
- Daniel signing under time pressure  
- P3 platform admin / P5 RM  
- Real file picker (still simulated attach by design)

---

## 3. Remaining gaps (honest)

- Setup still **simulates** upload (click = canned SOP), not a real file.  
- Stepper is **composed** from Button + Separator — React BankOS has no Stepper.  
- Connect / many toasts remain prototype stubs.  
- Full persona re-run recommended after next round of PRD alignment (5 vs 7 steps, etc.).

---

## 4. Files

| Path | Contents |
|---|---|
| `runs/20261202_035007_c7f65688/report.md` | Auto metrics + timeline |
| `runs/20261202_035007_c7f65688/REPORT-DETAILED.md` | 28-finding audit |
| `runs/20261202_044448_5055798c/REPORT.md` | This verification summary |

## Commit identity

Verification commit authored as `khoav87` (GitHub).
