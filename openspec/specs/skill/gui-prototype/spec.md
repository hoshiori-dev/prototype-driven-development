# gui-prototype

## Purpose

Governs what an agent that loaded `gui-prototype` observably does when building and exercising disposable GUI prototypes inside isolated `proto/<slug>` worktrees or workbenches using the repository's production UI stack: running Stage 2 frontend-only visual prototypes (with deterministic sanitized mock fixtures, a non-invasive floating State Switcher, and exhaustive State Matrix captures) and Stage 3 functional prototypes or technical spikes (reusing the Stage 2 shell to measure real local logic, persistence, IPC, or SDK pitfalls) until all plan Decision Questions are empirically answered.

## Requirements

### Requirement: Triggering and Negative Scope

`gui-prototype` SHALL load from its description alone when a user asks to build or extend an isolated disposable visual or functional GUI prototype from a locked plan/theme, wire State Switchers or state captures, or run a local technical spike inside a prototype worktree, and SHALL NOT load for Chinese-wall contract handoffs, production feature implementation in `src/`, or pre-code visual style planning.

#### Scenario: Stage 2 visual prototype from locked theme
- **WHEN** the user says "We locked the dark theme tokens in `DESIGN.md`. Spin up an isolated prototype of the new billing settings view using our React + Tailwind stack with mock data and preview states so we can review it."
- **THEN** `gui-prototype` loads

#### Scenario: Stage 3 local SQLite performance spike
- **WHEN** the user says "Inside our prototype workbench, wire up real local SQLite instead of the static JSON list and measure whether scrolling and filtering 10,000 rows lags or drops frames, plus log what approaches fail."
- **THEN** `gui-prototype` loads

#### Scenario: Exhaustive State Switcher and state captures
- **WHEN** the user says "Add an empty state, failed save error banner, and a 120-character unbroken username case to our prototype's preview switcher and capture all states at desktop and mobile widths."
- **THEN** `gui-prototype` loads

#### Scenario: Near-miss contract handoff and prototype cleanup
- **WHEN** the user says "Our prototype baseline is approved—export the contracts into `openspec/`, verify no implementation leakage, and clean up the prototype worktree."
- **THEN** `gui-prototype` does not load

#### Scenario: Near-miss direct production feature and unit test in src/
- **WHEN** the user says "Add email format validation to the existing `AccountForm` in `src/components/AccountForm.tsx` and write a unit test for it."
- **THEN** `gui-prototype` does not load

#### Scenario: Near-miss pre-code visual style and route planning
- **WHEN** the user says "Before writing any code, let's discuss visual style directions, frame the Decision Questions, and decide which prototype stages we even need."
- **THEN** `gui-prototype` does not load

### Requirement: Ordered Workspace Isolation and Clean Script Hygiene

The agent SHALL isolate prototype work on a dedicated, never-merged workspace in priority order: (1) `scripts/proto_worktree.py create --repo <abs> --slug <slug>` (`../<repo>-proto-<slug>`, branch `proto/<slug>`), (2) fallback in-place `proto/<slug>` ONLY for fixed-path native toolchains on a clean tree, or (3) fallback `prototypes/<slug>/` ONLY for non-git repos; inspect `--help` first and pass `--repo <abs>`.

#### Scenario: Stage 2 isolated worktree setup
- **WHEN** the user requests a visual prototype for `team-invites` in a standard git repository
- **THEN** the agent checks `--help` and invokes `scripts/proto_worktree.py create --repo <abs> --slug team-invites`, making zero edits on `main`

#### Scenario: Optional remote showcase without merging
- **WHEN** the user explicitly asks to share `proto/<slug>` with others for a live demo or review
- **THEN** only sanitized `proto/<slug>` commits may be pushed to the remote for others to pull and preview, without ever merging `proto/<slug>` into the default branch

### Requirement: Sanitized Stage 2 Visual Prototypes

Stage 2 prototypes SHALL render with the production UI stack and locked Stage 1 tokens using deterministic sanitized mock fixtures only (zero real auth, credentials, PII, or remote production DBs) and SHALL embed a non-invasive floating State Switcher.

#### Scenario: State Matrix and theme coverage
- **WHEN** a Stage 2 visual prototype is reviewed via its floating State Switcher
- **THEN** it covers `default`, `empty`, `loading`, `error`, overflow (`long` strings and `100+` items), minimum/maximum supported viewports, and light/dark themes, and commits `checkpoint: stage-2 visual baseline` upon approval

### Requirement: Honest Visual Verification

The agent SHALL inspect actual rendered captures when headless tooling is available, or explicitly declare `visually unverified` with a human verification checklist when rendering is unavailable.

#### Scenario: Headless native app fallback avoids fabricated verification
- **WHEN** the prototype runs in a headless environment lacking graphical capture support
- **THEN** the agent declares `visually unverified`, supplies an explicit human click/visual checklist, and never claims rendered alignment from code alone

### Requirement: Stage 3 Empirical Rigor and Stop-Polishing Gate

Stage 3 prototypes or technical spikes SHALL reuse the Stage 2 UI shell by default, measure real local logic, persistence, or IPC against deterministic datasets, record metrics (`p50`/`p95` ms, FPS, memory) plus rejected approaches in a Pitfalls & Feasibility Log, and stop immediately once every Decision Question is answered.

#### Scenario: Local SQLite spike answers latency Decision Question
- **WHEN** the prototype exercises local SQLite queries over 10,000 synthetic rows inside `proto/log-viewer`
- **THEN** the agent reuses the Stage 2 shell, records observed metrics and rejected approaches in a Pitfalls & Feasibility Log, stops at the Stop-Polishing Gate once the Decision Question has an empirical verdict, and commits `checkpoint: stage-3 spike verified`
