Read this when editing any file under `skills/` or adding a bundled Python script. `scripts/check_plugin.py` (`just validate`) enforces the mechanical checks below.

# Skill Quality Bar

## Capability Floor & Authoring Craft

- **Declared weakest supported model tier**: **mid-tier** (`Sonnet` / `Flash` level), with strong-tier reasoning spot-checks whenever adding prescriptive ordered steps so stronger models do not turn rigid.
- **Value test**: every skill must add **context provision** (PDD methodology, non-obvious boundaries, exact CLI contracts) or **output restriction** (repeatable stages and gates). Delete instructions that a mid-tier model already executes reliably bare.
- **Specificity calibrated to fragility**: use ordered steps only for fragile or order-sensitive sequences (e.g., `--dry-run` before archive); elsewhere state constraints and *why* so capable models adapt across repos.
- **One default or explicit selection criteria**: never present unranked equal procedural options; give one default (alternatives in one sentence) or explicit conditions (`choose A when X; B when Y; ask when Z`).
- **Client-independent & self-contained**: describe host capabilities by property ("a tool that asks the user", "a clean-context read-only subagent"); refer to sibling skills by role, never by hardcoded sibling plugin names or relative links escaping `skills/<skill>/`.

## Frontmatter and Budgets

- `name` matches the skill directory name (lowercase kebab-case, <= 64 chars).
- `license: Apache-2.0`.
- `description` is <= 700 characters, opens with domain terms, and includes `Not for ...` to partition sibling skills.
- Combined `description` length across all shipped skills is <= 8000 characters.
- `compatibility` is present **if and only if** the skill directory has `scripts/`.
- Shipped skills never set `metadata.internal: "true"` (internal project skills under `.agents/skills/` always do).

## Body, References, and Three-Pass Pruning

- Body length <= 500 lines; required sections: `# <Title>` (H1), `## Rules on every step`, and `## Gotchas`.
- Attach checkable `Done when:` criteria only where premature exit or shallow sweeps would break a step; never attach one to trivial atomic actions.
- Every file in `references/` and `scripts/` is linked from `SKILL.md` with its exact load condition (`Read references/x.md when ...`). Never cite cross-skill `../<other>/scripts/` paths or `${PLUGIN_ROOT}` in `SKILL.md` or `references/`.
- Forbidden tokens in shipped skills: `${PLUGIN_ROOT}`, `/home/`, `/Users/`, `/workspaces/`, sibling plugin names (`harness-md`, `superpowers`), and client-specific tool names (`invoke_subagent`, `ask_question`, `AskUserQuestion`, `Agent(`).
- **Three-pass pruning** on every edit: (1) deduplicate across `SKILL.md`, `references/`, and `--help`; (2) remove stale or off-scope sediment; (3) delete mid-tier no-op filler whole while keeping rare-branch safety guardrails.

## Script Hygiene (`skills/*/scripts/*.py`)

- Executable bit set (`chmod +x`), zero symlinks inside `skills/`.
- Shebang `#!/usr/bin/env -S uv run --script` and PEP 723 metadata block with `requires-python = ">=3.10"` and `dependencies = []` (Python 3.10+ stdlib only).
- Zero `shell=True` subprocess calls and zero interactive `input()` calls.
- Exit codes: `0` success, `1` domain/validation finding, `2` bad arguments or missing prerequisite.
- Sibling unit test exists at `tests/scripts/test_<stem>.py`; passes `uvx ruff@0.15.0 check --extend-select BLE001,S110` and `uvx ruff@0.15.0 format --check`.

## Risk-Tiered Behavioral Testing & Diagnosis

- Keep behavioral cases in `tests/behavioral/eval_cases.json` and 1-to-1 specs in `specs/skill/<name>/spec.md` (>= 3 implicit triggers, >= 3 near-misses, >= 2 judgeable outcome tasks).
- **Risk tiers**: full 2-of-3 mid-tier subagent triggers + near-misses + bare-model outcome rubric (plus strong-tier spot check for prescriptive additions) on new skills, trigger rewrites, or workflow restructures; targeted regression on localized edits; mechanical-only (`just check` + isolated script CLI tests) for pure typos/metadata.
- **Observation hierarchy**: (1) host/subagent file-read traces -> (2) unmodified turn-1 prompt + follow-up query -> (3) `SKILLS_LOADED:` suffix only as last resort with observer-bias noted. Grade anonymized outputs on a capable judge model.
- **Symptom-to-cause diagnosis**: never triggers -> tighten indirect symptoms in `description`; fires on wrong tasks -> anchor artifacts + `Not for`; rushes steps -> checkable `Done when:` gates; ignores references -> sharpen load condition; long/contradictory -> deduplicate and prune filler.
