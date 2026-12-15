---
name: prototype-harness-setup
description: >-
  Configures and audits PDD-only repository guardrails for GUI prototype-driven
  development: records the repo prototype workflow contract, adds minimal
  entrypoint routing, wires isolated workbench run/visual-feedback entries,
  installs a contamination gate blocking prototype imports from production, and
  denies archive/proto/* reads in client permissions. Not for general repo
  harnesses, CI/linting, secret scanners, SDD approval setup, or per-feature
  prototyping.
license: Apache-2.0
---

# Prototype Harness Setup

Configures and audits only the repository guardrails required by GUI
Prototype-Driven Development (PDD), keeping disposable prototypes isolated from
production code and keeping archived prototypes behind a clean-room Chinese
wall.

## Rules on every step

- **PDD Atomicity Redline.** Before proposing any file, rule, or check, ask:
  *"Does an ordinary GUI repository that does not use prototype-driven
  development need this?"* If yes, omit it; keep only what exists because of
  disposable prototypes and Chinese-wall handoffs. Explicitly exclude container
  sandboxes, firewalls, secret scanners, general formatters, linters,
  typechecks, test coverage gates, general CI pipelines, branch protection,
  general `AGENTS.md` engineering rules, and SDD approval or label automation.
  Hand those concerns over by role to the repository's general engineering
  harness or spec-driven workflow.
- **Only the five PDD increments.** Every setup or audit targets strictly these
  five items:
  1. **Prototype workflow contract** in `.agents/knowledge/prototype-workflow.md`
     recording stage gates, branch/worktree naming (`proto/<slug>`), token and
     state-capture storage, and the Chinese-wall reset rule.
  2. **Minimal entrypoint routing** in `AGENTS.md` (if present, or added only
     if approved): at most two lines routing prototype work to
     `.agents/knowledge/prototype-workflow.md` and forbidding reads or checkouts
     of `archive/proto/*`.
  3. **Isolated workbench and visual-feedback entries** in the project's task
     runner (`package.json`, `justfile`, `Makefile`, or equivalent). Explicitly
     mark headless native desktop environments without a display server as a
     human-verification fallback instead of claiming automated render checks.
  4. **Standalone Contamination Gate script** owned by the repository, blocking
     production code from importing prototype paths and blocking active
     prototype routes or mounts in main/production builds. Add a minimal
     `proto/*` branch exemption only when strict production gates would
     otherwise block exploratory prototype commits.
  5. **Client permission Deny entries and `.gitignore` rules** blocking
     `archive/proto/*` reads/commands in active client configs and ignoring
     local state screenshots and prototype logs.
- **Standalone ownership.** Every written file belongs to the target
  repository. Never reference this plugin, sibling skills, external skill
  paths, or machine-specific home paths inside generated files.
- **Nothing lands before approval.** Inspect read-only first, present the plan,
  and wait for explicit user confirmation (via the user question tool when
  available) before writing or editing any file.

## Workflow

### 1. Inspect

Read the repository read-only to identify:
- The GUI stack (e.g., Vite, Next.js, React, Vue, Svelte, Electron, Tauri, or
  Python/Node desktop) and production source roots vs. prototype/workbench paths.
- The task runner (`package.json`, `justfile`, `Makefile`, or similar),
  `AGENTS.md`, `.agents/knowledge/`, `.gitignore`, and client permission configs
  (such as `.claude/settings.json` or `.codex/config.toml`).
- Existing PDD guardrails across the five increments (`present`, `partial`,
  `missing`, or `drifted`) plus any non-PDD bloat violating the Atomicity
  Redline.

Done when: all five PDD increments have an observed status, the GUI stack and
task runner are identified from repository files, and no repository file has
been modified.

### 2. Plan & Confirm

Present a concise plan listing only the missing or drifted PDD increments:
- Exact file paths to create or update (and any off-scope general harness work
  explicitly left out, routed by role).
- Task-runner recipe names for the isolated workbench smoke run and visual
  feedback capture (noting the human-verification fallback if headless native
  desktop).
- Contamination Gate target rules, blocked path patterns, and whether a minimal
  `proto/*` branch exemption is requested and why.
- Client permission Deny entries for `archive/proto/*` and `.gitignore` patterns
  for local state screenshots and prototype logs.

If the user asked for an audit only, stop after presenting findings and
remediations. Otherwise, ask for explicit approval via the user question tool
(or a single grouped confirmation prompt) before modifying any file.

Done when: the user explicitly approves the exact file list and changes (or
confirms audit-only completion).

### 3. Write

Read [guardrail-patterns.md](references/guardrail-patterns.md) when drafting the
Contamination Gate script, `.gitignore` rules, client permission Deny
templates, or contract/routing snippets.

Apply only the approved changes:
1. Write `.agents/knowledge/prototype-workflow.md` with clear, repo-native PDD
   rules.
2. Add the two-line PDD pointer and `archive/proto/*` ban to `AGENTS.md`
   without rewriting unrelated sections.
3. Add the isolated workbench run/smoke and visual-feedback recipes to the
   existing task runner.
4. Write the standalone Contamination Gate script in the repo's native runtime
   and wire it into the repo's existing check recipe or hook entrypoint if one
   exists.
5. Add `.gitignore` patterns for local state captures and prototype logs, plus
   client permission Deny entries blocking `archive/proto/*`.

### 4. Verify

Run two checks against the delivered files:
1. **Workbench smoke entry:** Run the isolated workbench smoke command and
   confirm it starts or exits cleanly (or, on headless native desktop targets
   without a display server, confirm the command/build wiring and record the
   human-verification fallback explicitly).
2. **Contamination Gate positive and negative proof:**
   - Run the Contamination Gate on the clean repository and confirm exit `0`.
   - Construct a deliberate temporary violation (for example, temporarily add an
     import of a prototype path or mount a prototype route in a production file),
     run the Contamination Gate, and confirm it exits non-zero with the file
     path, line, rule, and fix instruction.
   - Immediately revert the temporary violation and re-run the Contamination Gate
     to confirm exit `0`.
3. Confirm `git status` shows only the approved PDD guardrail files and
   `.gitignore` matches local screenshot/log paths.

Done when: workbench smoke verification is recorded, the Contamination Gate
passed clean, failed on the deliberate violation, reverted cleanly, and passed
again, and no temporary test violation remains in the repository.

## Gotchas

- **Scope creep into general engineering harness:** Never add Prettier, ESLint,
  ruff, gitleaks, SDD approval labels, or generic CI workflows here; route
  those by role to the repository's general engineering harness or spec-driven
  workflow.
- **Fabricating visual checks on native desktop:** On headless Electron, Tauri,
  or desktop environments without a display server, mark visual verification as
  requiring human inspection rather than claiming automated rendering passed.
- **Leaving the deliberate violation behind:** Always revert the temporary
  import/route violation in Step 4 and re-run the gate before finishing.
- **Leaky `archive/proto/*` denies:** Deny both file-path reads and git
  ref/history commands (`git show`, `git checkout`, `git diff`) referencing
  `archive/proto/*`, because archived prototypes live as git tags or refs.
- **Over-broad `proto/*` exemptions:** Only exempt `proto/*` branches inside
  the Contamination Gate if strict production checks run on every branch and
  would otherwise block exploratory prototype work; never exempt `main`.
