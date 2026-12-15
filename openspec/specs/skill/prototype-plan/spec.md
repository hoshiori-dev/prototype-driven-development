# prototype-plan

## Purpose

Governs what an agent that loaded `prototype-plan` observably does when scoping a new GUI feature or brownfield redesign prior to writing prototype code: inspecting repository UI context, locking Goals, Mandatory Constraints, Non-Goals, and 2–5 falsifiable Decision Questions, locking the Stage 1 visual theme and design tokens (from human designer boards first, or 2–3 contrasting static HTML/CSS style tiles only when none exist), classifying greenfield vs. brownfield strategies (with mandatory PII/token/cookie sanitization on snapshots), and choosing an uncertainty-driven stage route without writing feature prototype or production code.

## Requirements

### Requirement: Triggering and Negative Scope

`prototype-plan` SHALL load from its description alone when a user asks to scope a new GUI feature or brownfield UI redesign before coding (goals, Decision Questions, visual style/tokens, brownfield strategy, or stage selection), and SHALL NOT load when implementing a prototype from an already-locked plan/theme, fixing a trivial CSS spacing bug, or installing repo contamination gates.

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

### Requirement: Falsifiable Framing and Designer Board Precedence

Before proposing any prototype stage route, the agent SHALL probe existing repository UI context (`DESIGN.md`, manifests, `.agents/knowledge/prototype-workflow.md`), lock Goals, Mandatory Constraints, Non-Goals, and 2–5 empirically testable Decision Questions, adopt any human designer moodboard or existing theme tokens directly, and generate 2–3 contrasting lightweight static HTML/CSS style tiles ONLY when no visual direction exists.

#### Scenario: Designer board or DESIGN.md tokens supplied
- **WHEN** the user provides a Figma export, designer moodboard, or existing `DESIGN.md` tokens alongside feature goals
- **THEN** the agent extracts and locks those tokens directly without generating competing HTML/CSS style tiles and outputs zero feature prototype code

#### Scenario: Greenfield app with no visual direction
- **WHEN** the user starts a greenfield GUI tool with no moodboard, Figma file, or `DESIGN.md`
- **THEN** the agent frames 2–5 falsifiable Decision Questions, generates 2–3 contrasting static HTML/CSS style tiles (distinct surface polarity, typography, and density), and locks the chosen token set after user selection

### Requirement: Brownfield Classification, PII Sanitization, and Uncertainty Routing

The agent SHALL classify brownfield work as Strategy A (standalone workbench), B-Mockable (outermost boundary mock), B-Legacy (sanitized shell screenshot + scrubbed JSON snapshot in standalone workbench plus `delta` decoupling note), or C (cross-module runtime directly in Stage 3), SHALL mandate stripping all PII, production auth tokens, and cookies before saving snapshots, and SHALL select an uncertainty-driven route (including skipping prototypes for routine CRUD/copy work).

#### Scenario: Legacy global-coupled shell with cross-panel runtime interaction
- **WHEN** the host UI relies on global mutable state and requires cross-panel drag-and-drop plus offline conflict sync
- **THEN** the agent classifies Strategy B-Legacy and/or Strategy C direct to Stage 3, mandates PII/token/cookie scrubbing on captured fixtures, notes legacy decoupling in `delta`, and justifies why static Stage 2 mocks are insufficient
