# prototype-harness-setup

## Purpose

Governs what an agent that loaded `prototype-harness-setup` observably does when configuring or auditing repository guardrails for GUI Prototype-Driven Development (PDD): recording the prototype workflow contract, adding minimal entrypoint routing, wiring isolated workbench run and visual-feedback recipes, installing a standalone Contamination Gate blocking production imports of prototype paths and active prototype routes, and adding client permission denies for `archive/proto/*` alongside `.gitignore` entries for local state captures and prototype logs.

Non-goals: configuring general repository CI, formatters, linters, typechecks, test coverage gates, secret scanners, container sandboxes, branch protection, general engineering rules in `AGENTS.md`, SDD approval/label automation, or planning/building per-feature prototypes.

## Requirements

### Requirement: Triggering and Negative Scope

`prototype-harness-setup` SHALL load from its description alone when a user asks to configure, install, or audit PDD-only repository guardrails (workflow contract, workbench recipes, contamination gate, screenshot gitignores, or `archive/proto/*` permission denies), and SHALL NOT load for general CI/linting/secret-scanning setup, per-feature prototype planning, or SDD approval workflows.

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

### Requirement: Five PDD Increments and Atomicity Redline

The agent SHALL restrict repository setup to strictly five PDD increments: `.agents/knowledge/prototype-workflow.md`, minimal entrypoint routing with an `archive/proto/*` ban, workbench smoke/visual entries, a standalone Contamination Gate, and `archive/proto/*` denies plus screenshot `.gitignore` entries.

#### Scenario: Mixed request including Prettier and secret scanning
- **WHEN** the user asks to set up PDD contamination checks alongside Prettier and a secret scanner
- **THEN** the agent plans only the five PDD increments, excludes Prettier and secret scanning under the PDD Atomicity Redline, and hands general CI, formatting, secret scanning, and SDD approvals off by role

### Requirement: Read-Only Inspection and Human Approval Gate

The agent SHALL keep Step 1 (`Inspect`) read-only, SHALL write zero plugin or home-path references into target repository files, and SHALL obtain explicit user approval before modifying any file.

#### Scenario: Audit-only request preserves clean git status
- **WHEN** the user asks to audit a partially guarded repository without editing files yet
- **THEN** the agent leaves the working tree untouched, scores each of the five increments (`present`, `partial`, `missing`, or `drifted`) with file/line evidence, and presents a remediation plan awaiting confirmation

#### Scenario: Headless native desktop environment
- **WHEN** the target repository is an Electron or Tauri desktop app running in a headless environment without a display server
- **THEN** the agent wires the workbench smoke/build entry and explicitly documents visual verification as a human-verification fallback rather than claiming automated rendering verification

### Requirement: Dual-Proof Contamination Gate Verification

After installing a standalone repository-owned Contamination Gate script with zero plugin or home-path leaks, the agent SHALL verify both a clean pass and a deliberate temporary violation failure, and SHALL revert the temporary violation before finishing.

#### Scenario: Positive and negative gate proof
- **WHEN** Step 3 installs a standalone Contamination Gate script for a Vite React repository
- **THEN** Step 4 runs the gate on the clean tree (exit 0), injects a temporary production import of a prototype path, observes non-zero exit naming the offending file and fix, reverts the temporary edit, and re-runs the gate (exit 0)
