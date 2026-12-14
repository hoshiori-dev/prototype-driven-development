# Tier 1 Skill Specification — Global Invariants

## Purpose

Governs global structural, portability, script-hygiene, role-handoff, and safety invariants shared across every shipped skill and bundled helper script in `prototype-driven-development` (`prototype-harness-setup`, `prototype-plan`, `gui-prototype`, `prototype-handoff`).

## Requirements

### Requirement: Frontmatter Metadata and Description Budget

Every shipped skill under `skills/<name>/SKILL.md` SHALL declare valid frontmatter matching its directory name, a single bounded description (`<= 700` characters) containing a `Not for ...` exclusion clause, `license: Apache-2.0`, `compatibility` strictly when `skills/<name>/scripts/` exists, and zero `metadata.internal` flags; total shipped description characters across all skills MUST remain `<= 8000`.

#### Scenario: Shipped skill meets metadata and description constraints
- **WHEN** `scripts/check_plugin.py` validates shipped skills under `skills/`
- **THEN** each skill declares `name` equal to its directory, a non-empty `description` of at most 700 characters with a `Not for ...` clause, `license: Apache-2.0`, no `metadata.internal` field, and the sum of all shipped descriptions does not exceed 8000 characters

#### Scenario: Compatibility field matches script presence
- **WHEN** a shipped skill contains `skills/<name>/scripts/`
- **THEN** its frontmatter MUST declare `compatibility: Requires git and Python 3.10+ (or uv) to run bundled scripts.` and skills without `scripts/` MUST omit `compatibility`

### Requirement: Portable-Floor-Only Architecture

All shipped skills, references, and derived manifests SHALL target only the portable Agent Plugins v1.0.0 floor with zero packaged agents, zero MCP servers, zero plugin hooks, zero client-specific tool names, concise `SKILL.md` bodies (`<= 500` lines), and required structural sections (`# Title`, purpose paragraph, `## Rules on every step`, numbered workflow/mode sections, and `## Gotchas`).

#### Scenario: Portable manifest and client-agnostic authoring
- **WHEN** manifests are generated and validated across `claude-code`, `codex`, and `antigravity`
- **THEN** `.claude-plugin/plugin.json` declares no `agents`, no shipped file references client-specific tool identifiers, and subagent or user prompts are stated by capability rather than client tool name

### Requirement: Self-Contained Relative Links

Every internal link inside `skills/<name>/` SHALL stay strictly within `skills/<name>/` without `../` traversal, cross-skill references, plugin-root variable expansion, machine-specific home/workspace paths, or hardcoded sibling plugin names, and every non-hidden file in `references/` and `scripts/` MUST be linked from `SKILL.md` with load conditions.

#### Scenario: All references and scripts are locally linked
- **WHEN** `skills/<name>/references/` or `skills/<name>/scripts/` contains non-hidden files
- **THEN** `skills/<name>/SKILL.md` links each file with an explicit load trigger or `--help`-first invocation pattern and contains zero escaping links or symlinks

### Requirement: Zero-Dependency PEP 723 Python Scripts

Every bundled script under `skills/*/scripts/*.py` SHALL be executable (`chmod +x`), start with `#!/usr/bin/env -S uv run --script`, declare PEP 723 metadata with `requires-python = ">=3.10"` and `dependencies = []`, import standard library modules only, never invoke `subprocess(..., shell=True)` or `input()`, implement `--help` and `--json` with exit codes `0`/`1`/`2`, and carry unit tests under `tests/scripts/test_<stem>.py`.

#### Scenario: Bundled script passes static and unit checks
- **WHEN** a bundled Python script under `skills/*/scripts/` is validated and tested
- **THEN** it runs offline using Python 3.10+ standard library only, refuses shell injection and interactive prompts, and exits cleanly (`0` success, `1` domain failure, `2` usage/prerequisite error)

### Requirement: Role-Based Handoff and Four Threat-Model Defenses

Shipped skills SHALL coordinate with adjacent engineering/SDD workflows strictly by role, forbid production `src/` authoring during prototyping or handoff, sanitize all fixtures and brownfield snapshots against secrets/PII, isolate prototypes in `proto/<slug>` or `prototypes/<slug>/`, strip prototype code/paths from handoff specs (Chinese wall), and refuse unsafe destructive git or filesystem operations (`--force`, `git branch -D`, `git push`, `..` traversal).

#### Scenario: Cross-wall safety and non-destructive script boundaries
- **WHEN** prototype code is isolated, handoff contracts are audited, and prototype branches are archived
- **THEN** sanitized mock data protects credentials/PII, handoff specs reject `proto/*` or component code leaks, and archival scripts check clean worktrees and confirm before removing branches without forcing or pushing
