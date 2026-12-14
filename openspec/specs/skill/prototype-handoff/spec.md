# prototype-handoff

## Purpose

Governs what an agent that loaded `prototype-handoff` observably does when enforcing the Chinese-wall reset between a disposable GUI prototype (`proto/<slug>`) and clean-room production implementation: detecting the repository's spec carrier (OpenSpec, Spec-Kit, Lightweight SPEC, or Local Handoff), compiling implementation-free contracts across three artifact lifespans, running mechanical completeness and anti-anchoring checks (`scripts/check_handoff.py`), archiving and purging the prototype (`scripts/archive_proto.py`) after human confirmation, and outputting a fresh-session kickoff brief without writing production or prototype code or approving/merging specs.

## Requirements

### Requirement: Triggering and Negative Scope

`prototype-handoff` SHALL load from its description alone when a user asks to export approved prototype behavior/contracts into specs, run Chinese-wall anti-anchoring or completeness audits, archive a prototype worktree/branch, or produce a clean-room kickoff prompt, and SHALL NOT load for approving/merging specs, implementing production `src/` features, or adding prototype features.

#### Scenario: OpenSpec export plus prototype cleanup and fresh window
- **WHEN** the user says "Our prototype looks good. Export the behavioral specs and visual states to `openspec/`, clean up the prototype worktree and branch, and give me a prompt to start clean-room production in a new window."
- **THEN** `prototype-handoff` loads

#### Scenario: Spec-Kit contract compilation with Chinese wall
- **WHEN** the user says "We use Spec-Kit in `.specify/`. Convert the prototype's interactions, state captures, and SQLite spike pitfalls into `spec.md`, `plan.md`, and `research.md` without leaking any React code across the Chinese wall."
- **THEN** `prototype-handoff` loads

#### Scenario: Anti-anchoring and completeness audit of existing handoff
- **WHEN** the user says "Check our draft handoff doc in `.agents/handoff/billing/` to make sure no prototype file paths or TSX snippets leaked in and that all state captures and Decision Questions are complete."
- **THEN** `prototype-handoff` loads

#### Scenario: Near-miss spec approval and PR merge
- **WHEN** the user says "Add the `spec:approved` label to the OpenSpec PR and merge it into `main`."
- **THEN** `prototype-handoff` does not load

#### Scenario: Near-miss direct production implementation
- **WHEN** the user says "Now start implementing the production components and API routes inside `src/` based on this spec."
- **THEN** `prototype-handoff` does not load

#### Scenario: Near-miss prototype feature iteration
- **WHEN** the user says "Add a dark mode toggle and mock error banner to the visual prototype so we can review it."
- **THEN** `prototype-handoff` does not load

### Requirement: Carrier Detection and OpenSpec Strictness

The agent SHALL detect the repository's spec carrier in priority order—(1) OpenSpec, (2) Spec-Kit, (3) Lightweight SPEC, (4) Local Handoff—and MUST use the `openspec` CLI plus `openspec validate --all --strict` when the carrier is OpenSpec.

#### Scenario: Detecting OpenSpec over fallback directories
- **WHEN** a repository contains `openspec/` and `openspec/config.yaml`
- **THEN** the agent selects OpenSpec, initializes or edits the change via `openspec` CLI, and validates with `openspec validate --all --strict`

### Requirement: Three-Lifespan Anti-Anchoring Compilation

The agent SHALL compile implementation-free contracts across persistent tokens/`DESIGN.md`, change specs, and state-matrix captures (LFS vs gitignored `.agents/handoff/<slug>/states/`), enforcing the 7-dimension allow/block rules (`brief`, `tokens`, `states`, `interactions`, `feasibility-and-pitfalls`, `acceptance`, `delta`).

#### Scenario: Spec-Kit handoff remediation strips prototype code fences
- **WHEN** a draft `specs/004-data-grid/spec.md` contains a `tsx` block, a `proto/data-grid` path reference, an unchecked `- [ ]` Decision Question, and missing `research.md` under `--stage3-used`
- **THEN** running `scripts/check_handoff.py --carrier speckit --stage3-used` catches every leak and completeness gap until rewritten into implementation-free prose/allowlisted schema fences and re-run exits `0`

### Requirement: Mechanical Audit, Safe Archival, and Fresh-Session Kickoff Brief

The agent SHALL inspect `--help` first and run `scripts/check_handoff.py` until exit `0` (or record explicit human waivers), SHALL run `scripts/archive_proto.py --dry-run` before requesting human confirmation for `--delete-branch` (never force-removing dirty worktrees, never `git branch -D`, and never `git push`), SHALL emit a copy-pasteable Fresh-Session Kickoff Brief banning reads or checkouts of `archive/proto/*`, and SHALL write zero production code and never approve or merge PRs.

#### Scenario: Full OpenSpec handoff and non-destructive archival
- **WHEN** `proto/filters` has a committed Stage 2 checkpoint and the user requests handoff
- **THEN** the agent creates/validates OpenSpec artifacts via CLI, passes `scripts/check_handoff.py` cleanly, previews `scripts/archive_proto.py --dry-run` and obtains confirmation before archiving `proto/filters`, and finishes with a Fresh-Session Kickoff Brief forbidding `archive/proto/*`

#### Scenario: Cleaning up a remote showcase branch after archival
- **WHEN** `proto/filters` was previously pushed to a remote for demo/preview before archival
- **THEN** `scripts/archive_proto.py` still executes locally without calling `git push`, never merges `proto/filters` into the default branch, and reminds the human to delete the remote preview branch (`git push origin --delete proto/filters`) after local archival
