---
name: prototype-plan
description: >-
  Scopes a new GUI feature or brownfield redesign before prototype code is
  written: clarifies goals, constraints, and falsifiable Decision Questions;
  locks Stage 1 visual theme and design tokens from designer boards or
  contrasting style tiles; classifies greenfield vs. brownfield strategies; and
  selects an uncertainty-driven stage route. Not for building prototype code,
  repo harness setup, or Chinese-wall contract handoff.
license: Apache-2.0
---

# Prototype Plan

Scopes a GUI feature or brownfield redesign before any prototype code is
written, turning vague ideas into falsifiable Decision Questions, a locked
Stage 1 visual theme, a safe brownfield strategy, and an uncertainty-driven
stage route.

## Rules on every step

- **No prototype or production code.** This skill produces a scoped plan,
  locked visual tokens (plus at most 2–3 throwaway static HTML/CSS style tiles
  when no visual direction exists), and a stage route. Hand off actual visual
  or functional prototyping by role to the skill that builds GUI prototypes,
  repo setup to the PDD guardrail setup skill, and clean-room export to the
  Chinese-wall handoff skill.
- **Observe first, ask cleanly.** Read repository design docs, tokens, UI
  architecture, and `.agents/knowledge/prototype-workflow.md` before asking the
  user. Ask unresolved scope or design choices together via the user question
  tool (recommended option first with reason) rather than one question at a time.
- **Designer boards before generated tiles.** Adopt human designer boards,
  Figma exports, or existing `DESIGN.md` / repo theme tokens first. Generate
  2–3 contrasting lightweight HTML/CSS style tiles only when no designer board
  or locked visual direction exists.
- **Mandatory PII sanitization.** Whenever a brownfield strategy captures API
  payloads, state JSON, or shell screenshots, strip all real PII, production
  auth tokens, session cookies, and secrets and replace them with synthetic
  fixtures before saving anything to disk.

## Workflow

### 1. Read Repo Context & Probe

Inspect the repository read-only to gather:
- `.agents/knowledge/prototype-workflow.md` (if present), active spec carrier
  (`openspec/`, `.specify/`, or `SPEC.md`), and any existing `DESIGN.md` or
  theme/token files.
- GUI framework, component library, state management, and module boundaries
  (to see whether screens can mount cleanly in isolation or depend on tangled
  legacy globals).
- Any designer moodboards, screenshots, or briefs provided by the user.

Ask the user only for missing goals, target users, hard constraints, or visual
references not settled by repository files.

Done when: existing UI stack, token files, and spec carrier are grounded in
observed files, and user constraints/inputs are collected.

### 2. Frame Goals & Decision Questions

Lock four scoping sections before visual exploration or coding:
1. **Goals:** Measurable user or product outcomes the feature must achieve.
2. **Mandatory Constraints:** Non-negotiable platform, viewport, accessibility,
   latency, offline, or architectural limits.
3. **Non-Goals:** Explicit exclusions that prevent prototype scope creep.
4. **2–5 Falsifiable Decision Questions:** Specific empirical questions the
   prototype must answer, each paired with how it will be judged (for example,
   *"Can an operator filter and assign 50 alerts within 60 seconds at 1280px
   without horizontal scroll?"*, never *"Does the layout feel clean?"*).

Confirm this scope with the user before locking tokens or choosing stages.

Done when: Goals, Mandatory Constraints, Non-Goals, and 2–5 falsifiable
Decision Questions are explicitly agreed with the user.

### 3. Lock Stage 1 Theme & Tokens

Read [style-board-guide.md](references/style-board-guide.md) when adopting
designer boards/repo tokens or generating contrasting Stage 1 style tiles.

Follow strict priority order:
1. **Adopt existing visual authority:** If the user supplied a designer board,
   reference screenshots, or Figma specs—or the repo already locks `DESIGN.md`
   or theme tokens—extract and confirm those tokens directly. Do not invent
   competing themes.
2. **Generate 2–3 contrasting style tiles (fallback only):** When no visual
   direction exists, produce 2–3 lightweight static HTML/CSS style tiles
   representing distinct aesthetic directions (surface palette, typography,
   density, accent contrast). Keep tiles strictly static visual swatches, never
   multi-screen feature prototypes.
3. **Lock tokens:** Record the confirmed palette, typography scale, spacing and
   radius tokens, surface contrast, and light/dark policy as the Stage 1 visual
   baseline.

Done when: one visual theme and token set is locked by the user (adopted from
designer/repo authority or selected from the 2–3 contrasting style tiles).

### 4. Classify Brownfield & Select Stage Route

Read [brownfield-routing.md](references/brownfield-routing.md) when classifying
greenfield vs. brownfield strategies, sanitizing captured snapshots, or
mapping uncertainties to stages.

1. **Classify integration strategy:**
   - **Greenfield:** Isolated prototype workbench using the production UI stack.
   - **Brownfield A (Incremental Workbench):** Clean component boundaries allow
     mounting a prototype workbench inside `proto/<slug>` without touching
     production routes.
   - **Brownfield B-Mockable (Edge-Recorded Sanitized Snapshot Mock):** Clean
     API/IPC seam; record representative edge payloads into deterministic mock
     fixtures after **mandatory PII, token, and cookie sanitization**.
   - **Brownfield B-Legacy (Shell Screenshot + JSON Snapshot in Standalone
     Workbench):** Tangled host globals prevent safe mounting; capture a
     sanitized shell screenshot and scrubbed JSON state snapshot into a
     standalone workbench, and queue host decoupling work in `delta` for handoff.
   - **Brownfield C (Cross-Module Direct to Stage 3):** Primary risk lies in
     cross-module state, IPC, offline sync, or real data performance rather than
     static layout; route directly to Stage 3 functional prototyping.
2. **Select the uncertainty-driven stage route** from the 5-row decision table
   (including **Skip prototype** for routine CRUD, copy changes, or minor
   styling bugfixes such as a 4px button spacing fix).
3. **Emit the Prototype Plan:** Present the locked Goals, Constraints,
   Non-Goals, 2–5 Decision Questions, Stage 1 Theme/Tokens, Greenfield/Brownfield
   strategy (with PII sanitization checklist if Strategy B-*), and selected
   stage route, ready to hand off by role to the GUI prototyping skill (or
   directly to production if prototyping was skipped).

Done when: strategy, PII sanitization requirement (where applicable), and stage
route are agreed with the user and every Decision Question maps to a selected
stage.

## Gotchas

- **Generating style tiles over a designer's board:** Never propose 2–3 AI
  style tiles when a human designer board or existing `DESIGN.md` already sets
  the look; extract and lock those tokens instead.
- **Unfalsifiable Decision Questions:** Questions like *"Is the sidebar UX
  good?"* cannot stop polishing in later stages; rewrite every question around
  an observable layout, workflow, or measurable threshold.
- **Over-prototyping routine work:** Never force Stage 1–3 prototyping for a
  minor CSS spacing fix, copy edit, or standard CRUD form using existing
  components; route straight to production.
- **Unscrubbed brownfield snapshots:** Saving raw network dumps or full-window
  screenshots with real customer emails, bearer tokens, or session cookies
  leaks secrets into disposable branches; sanitize before writing fixtures.
- **Static prototype for runtime risk:** When the core uncertainty is
  cross-panel drag synchronization, offline queue reconciliation, or 10k-row
  latency, static Stage 2 mocks waste effort—route directly to Stage 3.
