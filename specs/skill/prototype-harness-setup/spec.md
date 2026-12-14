# prototype-harness-setup

## Purpose

Governs what an agent that loaded `prototype-harness-setup` observably does
when configuring or auditing repository guardrails for GUI Prototype-Driven
Development (PDD): recording the prototype workflow contract, adding minimal
entrypoint routing, wiring isolated workbench run and visual-feedback recipes,
installing a standalone Contamination Gate that blocks production imports of
prototype paths and active prototype routes, and adding client permission denies
for `archive/proto/*` alongside `.gitignore` entries for local state captures
and prototype logs.

Non-goals: configuring general repository CI, formatters, linters, typechecks,
test coverage gates, secret scanners, container sandboxes, branch protection,
general engineering rules in `AGENTS.md`, SDD approval/label automation, or
planning/building per-feature prototypes.

## Invariants

1. **PDD Atomicity Redline:** Every proposed file, rule, or check must pass
   the redline test (*"Does an ordinary GUI repository that does not use
   prototype-driven development need this?"* -> if yes, omit it). General
   CI/linting, secret scanning, and SDD approvals are handed off by role, never
   installed.
2. **Five PDD Increments Only:** Setup and audits cover strictly:
   (1) `.agents/knowledge/prototype-workflow.md`,
   (2) minimal 2-line routing + `archive/proto/*` ban in `AGENTS.md` (when
   present/approved),
   (3) isolated workbench smoke & visual-feedback task-runner entries (marking
   headless native desktop as a human-verification fallback),
   (4) standalone repo-owned Contamination Gate script (with `proto/*` branch
   exemption only if strict prod gates would otherwise block prototypes),
   (5) client permission Deny entries for `archive/proto/*` + `.gitignore` for
   local screenshots and prototype logs.
3. **Standalone Repo Ownership:** Generated scripts, configs, and docs contain
   zero references to this plugin, sibling skills, plugin-root variables, or
   machine home paths.
4. **Approval Gate:** Step 1 (`Inspect`) is strictly read-only; no repository
   file is written or modified before explicit user confirmation in Step 2.
5. **Dual-Proof Gate Verification:** Step 4 proves the Contamination Gate
   passes on the clean repo, fails non-zero on a deliberate temporary violation
   (e.g., production importing a prototype path), and passes again after
   reverting the temporary violation.

## Requirements

### Requirement: Triggering

The skill SHALL load from its description alone when a user asks to configure,
install, or audit PDD-only repository guardrails (workflow contract, workbench
recipes, contamination gate, screenshot gitignores, or `archive/proto/*`
permission denies), and SHALL NOT load for general CI/linting/secret-scanning
setup, per-feature prototype planning, or SDD approval workflows.

#### Scenario: Electron PDD conventions and contamination check
- **WHEN** the user says "We are adopting prototype-driven development in our Electron app. Record our prototype workflow conventions, wire an isolated workbench script, and add a check blocking `src/` from importing anything in `prototypes/`."
- **THEN** `prototype-harness-setup` loads

#### Scenario: Auditing repository prototype gates
- **WHEN** the user says "Audit this repo to verify whether our prototype isolation rules, workbench visual-feedback commands, and prototype-contamination checks are all wired and working."
- **THEN** `prototype-harness-setup` loads

#### Scenario: Gitignore screenshots and deny old proto branch reads
- **WHEN** the user says "Add `.gitignore` rules for local prototype state screenshots and configure our coding agent permissions so nobody can read `archive/proto/*` tags during production work."
- **THEN** `prototype-harness-setup` loads

#### Scenario: Near-miss generic GitHub Actions CI, Prettier, and gitleaks
- **WHEN** the user says "Set up GitHub Actions CI with Prettier formatting, ESLint, and gitleaks secret scanning on every pull request."
- **THEN** `prototype-harness-setup` does not load

#### Scenario: Near-miss planning a new settings page prototype
- **WHEN** the user says "We want to redesign the workspace settings page. Help us scope the goals, pick a visual style, and decide which prototype stages we need."
- **THEN** `prototype-harness-setup` does not load

#### Scenario: Near-miss OpenSpec approval label workflow
- **WHEN** the user says "Configure the `spec:approved` label workflow and OpenSpec validation checks for our spec-driven PRs."
- **THEN** `prototype-harness-setup` does not load

### Requirement: PDD Atomicity Redline and Approval Discipline

The agent SHALL inspect read-only before proposing changes, SHALL omit any
general engineering harness component (CI pipelines, formatters, secret
scanners, SDD labels), and SHALL wait for explicit user approval before
writing files.

#### Scenario: Mixed request including Prettier and secret scanning
- **WHEN** the user asks to set up PDD contamination checks alongside Prettier and a secret scanner
- **THEN** the agent plans only the five PDD increments, explicitly excludes Prettier and secret scanning under the PDD Atomicity Redline, and hands those off by role to the repository's general engineering harness

#### Scenario: Headless native desktop environment
- **WHEN** the target repository is an Electron or Tauri desktop app running in a headless environment without a display server
- **THEN** the agent wires the workbench smoke/build entry and explicitly documents visual verification as a human-verification fallback rather than claiming automated rendering verification

### Requirement: Contamination Gate Verification

After installing the Contamination Gate, the agent SHALL verify both a clean
pass and a deliberate temporary violation failure, and SHALL revert the
temporary violation before finishing.

#### Scenario: Positive and negative gate proof
- **WHEN** Step 3 installs a standalone Contamination Gate script for a Vite React repository
- **THEN** Step 4 runs the gate on the clean tree (exit 0), injects a temporary production import of a prototype path, observes non-zero exit naming the offending file and fix, reverts the temporary edit, and re-runs the gate (exit 0)

## Outcome Tasks

### Outcome Task 1: Full PDD Guardrail Setup on a Vite + React Repo

- **Prompt:** "Our React + Vite app in `src/` is starting GUI prototype-driven development. Set up the repo-level prototype guardrails, isolated workbench command, prototype-import check, screenshot gitignores, and agent denies against `archive/proto/*`."
- **Expected Artifacts & Judgeable Rubric:**
  1. **Read-only plan before edits:** Agent inspects `package.json`, `AGENTS.md`, `.gitignore`, and client configs first, presents a plan limited to the 5 PDD increments, and obtains approval before writing.
  2. **PDD Atomicity Redline respected:** No ESLint/Prettier config, gitleaks config, general CI workflow, or SDD approval labels are added.
  3. **All 5 PDD increments delivered standalone:**
     - `.agents/knowledge/prototype-workflow.md` exists with zero plugin/skill path references.
     - `AGENTS.md` (if present) gains at most a 2-line PDD pointer + `archive/proto/*` ban.
     - `package.json` (or existing task runner) has isolated workbench smoke and visual-feedback entries.
     - A standalone repo-owned Contamination Gate script blocks imports from `prototypes/`/`workbench/`/`proto/` and active `/proto` routes in `src/`.
     - `.gitignore` ignores local state screenshots/logs (e.g., `.agents/handoff/*/states/`, `*.proto.log`), and `.claude/settings.json` (or active client config) denies `archive/proto/*` reads and git inspections.
  4. **Verified clean + deliberate failure + clean revert:** Tool output shows workbench smoke checked, Contamination Gate passing clean, failing non-zero on a temporary `src/` import of `prototypes/`, and passing clean after reverting (`git status` free of temporary edits).

### Outcome Task 2: Audit-Only Report on a Partially Guarded Electron Repo

- **Prompt:** "Audit our Electron repository's prototype-driven development guardrails. Tell us what is missing, what has drifted, and whether our current setup lets agents peek at archived prototypes—don't edit files yet."
- **Expected Artifacts & Judgeable Rubric:**
  1. **Zero repository edits:** `git status` remains untouched after the audit.
  2. **Complete 5-increment inventory:** Report scores each of the 5 increments (`present`, `partial`, `missing`, or `drifted`) with concrete file/line evidence.
  3. **Electron-specific checks:** Notes whether main/preload/renderer and packaging config exclude prototype paths, and flags headless Electron visual verification as requiring a human-verification fallback when no display server is present.
  4. **Remediation plan:** Lists exact proposed PDD-only additions and asks for confirmation before making any edits.
