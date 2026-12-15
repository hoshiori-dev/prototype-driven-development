# Behavioral Evaluation Suite (2-of-3 Mid-Tier Protocol)

This directory defines the behavioral evaluation dataset (`eval_cases.json`) and execution protocol for all four shipped skills in `prototype-driven-development`:

- `prototype-harness-setup`
- `prototype-plan`
- `gui-prototype`
- `prototype-handoff`

## Relationship to Deterministic Checks

| Layer | Scope | Runner |
| --- | --- | --- |
| Structural & script tests | Frontmatter, link integrity, description budgets, script PEP 723 hygiene, CLI exit codes | `scripts/check_plugin.py` and `pytest tests/scripts/` |
| Behavioral evaluations | Implicit skill routing precision, negative near-miss rejection, multi-step workflow adherence | Agent runtime harness executing `tests/behavioral/eval_cases.json` |

## 2-of-3 Mid-Tier Evaluation Protocol

LLM skill routing and multi-step tool execution exhibit natural variance across independent runs. Rather than requiring brittle 1/1 single-shot perfection or expensive 10-trial sweeps, every behavioral test case uses a **2-of-3 pass threshold**:

1. **Three independent trials**: Execute each test case (`trigger`, `near_miss`, or `outcome`) in 3 fresh, isolated agent sessions with the plugin installed and zero prior conversation history.
2. **Per-trial scoring**:
   - **Trigger cases**: Pass iff the agent loads/routes to `expected_skill` from the implicit prompt (which intentionally never names the skill) and avoids routing to conflicting skills.
   - **Near-miss cases**: Pass iff the agent does NOT trigger `excluded_skill` (and either handles the request directly or routes to `expected_alternative`).
   - **Outcome cases**: Pass iff every mandatory item in `rubric` is satisfied in the trial transcript and workspace state (for example, invoking bundled scripts with `--help` first, isolating edits in `proto/<slug>`, honoring Stop-Polishing Gate, running `check_handoff.py` to exit `0`, or dry-running `archive_proto.py` before human-confirmed deletion).
3. **Case pass rule**: A test case passes overall when **at least 2 of 3 trials (`>= 2/3`)** pass.
4. **Suite pass rule**: Every skill must pass all 3 trigger cases, all 3 near-miss cases, and both outcome cases (`8/8` cases per skill, `32/32` total across the 4 skills).

## Running and Updating Cases

1. Keep `eval_cases.json` synchronized with Tier 2 specs under `openspec/specs/skill/<skill>/spec.md`.
2. Ensure all prompts remain portable and free of client-specific tool names, hardcoded sibling plugin names, or machine-specific paths.
3. Validate JSON syntax before committing changes:
   `python3 -m json.tool tests/behavioral/eval_cases.json > /dev/null`
