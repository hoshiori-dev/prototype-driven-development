# prototype-plan

## Purpose

Governs what an agent that loaded `prototype-plan` observably does when scoping
a new GUI feature or brownfield redesign prior to writing prototype code:
inspecting repository UI context, locking Goals, Mandatory Constraints,
Non-Goals, and 2–5 falsifiable Decision Questions, locking the Stage 1 visual
theme and design tokens (from human designer boards first, or 2–3 contrasting
static HTML/CSS style tiles only when none exist), classifying greenfield vs.
brownfield strategies (with mandatory PII/token/cookie sanitization on
snapshots), and choosing an uncertainty-driven stage route.

Non-goals: writing Stage 2/3 prototype application code, configuring repository
PDD guardrails or contamination gates, writing production code, or compiling
Chinese-wall handoff contracts.

## Invariants

1. **No Feature Prototype Code:** The skill outputs a scoped plan, locked Stage 1
   tokens (and at most 2–3 lightweight static HTML/CSS style tiles when no
   visual direction exists), and a stage route; it never builds Stage 2/3
   feature prototypes or production code.
2. **Falsifiable Decision Questions:** Every plan locks Goals, Mandatory
   Constraints, Non-Goals, and 2–5 empirically testable Decision Questions
   with explicit pass/fail or comparison criteria.
3. **Human Designer Authority First:** Existing designer moodboards, Figma
   specs, or repository `DESIGN.md` / theme tokens are adopted directly;
   2–3 contrasting HTML/CSS style tiles are generated only when no designer
   board or locked theme exists.
4. **Mandatory PII Sanitization:** Any brownfield Strategy B-Mockable or
   Strategy B-Legacy snapshot (API JSON or shell screenshot) must strip real
   PII, production auth tokens, cookies, and secrets before saving fixtures.
5. **Uncertainty-Driven Routing:** Routine copy, spacing, or standard CRUD
   work skips prototyping; runtime/sync/latency risks with clear layout route
   directly to Stage 3; visual and runtime uncertainty runs Stage 1 -> 2 -> 3.

## Requirements

### Requirement: Triggering

The skill SHALL load from its description alone when a user asks to scope a
new GUI feature or brownfield UI redesign before coding (goals, Decision
Questions, visual style/tokens, brownfield strategy, or stage selection), and
SHALL NOT load when implementing a prototype from an already-locked plan/theme,
fixing a trivial CSS spacing bug, or installing repo contamination gates.

#### Scenario: Redesigning a complex sidebar and choosing prototype layers
- **WHEN** the user says "We need to redesign our app's cluttered left sidebar with nested workspaces and quick filters. Before we code anything, help us frame the goals, settle what questions the prototype needs to answer, and decide which prototype stages to run."
- **THEN** `prototype-plan` loads

#### Scenario: New desktop data annotation tool goals, theme, and route
- **WHEN** the user says "We are building a new desktop data-annotation tool from scratch with no mockups yet. Let's lock the visual direction, design tokens, key design questions, and prototyping plan."
- **THEN** `prototype-plan` loads

#### Scenario: Cross-panel drag and offline sync static vs. tech-first decision
- **WHEN** the user says "We want to add cross-panel drag-and-drop scheduling with offline queue sync to an existing dashboard. Should we build a static mockup first or jump straight to a working technical spike?"
- **THEN** `prototype-plan` loads

#### Scenario: Near-miss building a clickable frontend prototype from a locked theme
- **WHEN** the user says "Our Stage 1 dark theme tokens and Decision Questions are locked. Spin up an isolated prototype branch and build the clickable frontend screen with empty, loading, and error states."
- **THEN** `prototype-plan` does not load

#### Scenario: Near-miss 4px button spacing bugfix
- **WHEN** the user says "The Save button on the profile form is 4px too close to Cancel. Fix the CSS margin in `src/components/ProfileForm.tsx`."
- **THEN** `prototype-plan` does not load

#### Scenario: Near-miss installing contamination gate script
- **WHEN** the user says "Add a script and pre-commit check in our repo so production code cannot import anything from `prototypes/`."
- **THEN** `prototype-plan` does not load

### Requirement: Designer Board Precedence and Style Tiles

The agent SHALL adopt a human designer board or existing repository theme
tokens when provided, and SHALL generate 2–3 contrasting lightweight HTML/CSS
style tiles only when no visual direction exists.

#### Scenario: Designer board supplied
- **WHEN** the user provides a Figma export or designer moodboard alongside feature goals
- **THEN** the agent extracts and locks those tokens directly without generating competing style tiles

#### Scenario: Greenfield app with no visual direction
- **WHEN** the user starts a greenfield GUI tool with no moodboard, Figma file, or `DESIGN.md`
- **THEN** the agent generates 2–3 contrasting static HTML/CSS style tiles (distinct surface polarity, typography, and density) and locks the chosen token set after user selection

### Requirement: Brownfield Classification and PII Sanitization

The agent SHALL classify brownfield work as Strategy A, B-Mockable, B-Legacy,
or C, and SHALL enforce PII, auth-token, and cookie sanitization whenever
snapshots are captured.

#### Scenario: Legacy global-coupled shell
- **WHEN** the host UI relies on global mutable state that prevents safe workbench mounting
- **THEN** the agent classifies the work as Strategy B-Legacy (sanitized shell screenshot + scrubbed JSON snapshot in a standalone workbench), mandates stripping PII/tokens/cookies before saving fixtures, and notes host decoupling for `delta`

## Outcome Tasks

### Outcome Task 1: Greenfield Desktop Tool Plan with Contrasting Style Tiles

- **Prompt:** "We are creating a greenfield desktop log-triage workstation. No designer mockups exist yet. Help us scope the feature, decide our visual direction, and choose our prototyping path before writing feature code."
- **Expected Artifacts & Judgeable Rubric:**
  1. **Repo & context probe first:** Reads any existing repo files (`DESIGN.md`, `package.json`, `.agents/knowledge/prototype-workflow.md`) before asking missing constraints.
  2. **Scoped framing:** Outputs explicit Goals, Mandatory Constraints, Non-Goals, and 2–5 falsifiable Decision Questions (each measurable/testable, no vague subjective questions).
  3. **Stage 1 Style Tiles & Tokens:** Generates 2–3 contrasting lightweight static HTML/CSS style tiles (not a multi-screen prototype app) and records a concrete locked token contract once a direction is chosen.
  4. **Route & Strategy:** Classifies as Greenfield and selects an explicit route from the 5-row uncertainty table (e.g., Stage 1 -> Stage 2 if layout/density is the risk, or Stage 1 -> Stage 2 -> Stage 3 if 100k-line streaming latency is also uncertain), writing zero feature prototype code.

### Outcome Task 2: Brownfield Legacy Dashboard + Runtime Sync Routing

- **Prompt:** "We need to add cross-panel drag-and-drop and offline conflict sync to a legacy browser dashboard whose main shell still runs on tangled global Redux singletons. The visual theme already exists in `DESIGN.md`. Plan the prototype approach."
- **Expected Artifacts & Judgeable Rubric:**
  1. **No unneeded style tiles:** Adopts existing `DESIGN.md` tokens rather than generating competing HTML/CSS style tiles.
  2. **Falsifiable Decision Questions:** Includes 2–5 concrete questions targeting drag ergonomics, offline conflict state, and legacy decoupling boundaries.
  3. **Correct Brownfield Strategy & PII Rule:** Classifies the legacy shell isolation (Strategy B-Legacy for shell screenshot + JSON snapshot if visual shell context is needed, and/or Strategy C direct to Stage 3 for cross-panel drag + offline sync) with explicit **mandatory PII, auth-token, and cookie sanitization** instructions and a `delta` note to decouple host globals.
  4. **Stage route justified:** Explains why pure Stage 2 static mocks are insufficient for offline sync/drag state and routes directly to Stage 3 functional verification (or B-Legacy + Stage 3).
