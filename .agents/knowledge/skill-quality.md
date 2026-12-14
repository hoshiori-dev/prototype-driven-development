# Skill Quality Bar

Read before editing any file under `skills/` or adding a bundled Python script. `scripts/check_plugin.py` (`just validate`) enforces the mechanical checks below.

## Frontmatter and Budgets

- `name` matches the skill directory name (lowercase kebab-case, <= 64 chars).
- `license: Apache-2.0`.
- `description` is <= 700 characters, opens with domain terms, and includes `Not for ...` to partition sibling skills.
- Combined `description` length across all shipped skills is <= 8000 characters.
- `compatibility` is present **if and only if** the skill directory has `scripts/`.
- Shipped skills never set `metadata.internal: "true"` (internal project skills under `.agents/skills/` always do).

## Body and Self-Containment

- Body length <= 500 lines.
- Required sections: `# <Title>` (H1), `## Rules on every step`, and `## Gotchas`.
- All relative links in `SKILL.md` and `references/` stay inside `skills/<skill>/` and resolve to existing files.
- Every non-hidden file in `references/` and `scripts/` is linked from `SKILL.md` with its load condition or usage guidance.
- Forbidden tokens in shipped skills: `${PLUGIN_ROOT}`, `/home/`, `/Users/`, `/workspaces/`, sibling plugin names (`harness-md`, `superpowers`), and client-specific tool names (`invoke_subagent`, `ask_question`, `AskUserQuestion`, `Agent(`).

## Script Hygiene (`skills/*/scripts/*.py`)

- Executable bit set (`chmod +x`).
- Shebang `#!/usr/bin/env -S uv run --script` and PEP 723 metadata block with `requires-python = ">=3.10"` and `dependencies = []` (Python 3.10+ stdlib only).
- Zero `shell=True` subprocess calls and zero interactive `input()` calls.
- Exit codes: `0` success, `1` domain/validation finding, `2` bad arguments or missing prerequisite.
- Sibling unit test exists at `tests/scripts/test_<stem>.py`.
- Passes `uvx ruff@0.15.0 check --extend-select BLE001,S110` and `uvx ruff@0.15.0 format --check`.

## Behavioral Specifications

- Tier 1 global invariants live in `specs/skill/spec.md`.
- Every shipped skill has a Tier 2 specification in `specs/skill/<name>/spec.md` with >= 3 implicit trigger scenarios, >= 3 near-miss negative scenarios, and >= 2 judgeable outcome tasks.
