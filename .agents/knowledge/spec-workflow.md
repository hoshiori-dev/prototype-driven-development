Read this when updating `specs/skill/`, changing shipped skill behavior or script CLI contracts, or upgrading specification tooling.

# Spec-Driven Development Workflow

## Spec Lifetime & Separation

- **Adopted model**: `spec-anchored` two-tier living specifications for all shipped plugin surfaces once distributed (`v0.1.0+`).
- **Product specs vs. spec-less repo machinery**:

| Surface | Spec Required? | Authoritative Source |
|---|---|---|
| Shipped skills (`skills/*/SKILL.md`, `references/`) | Yes | `specs/skill/spec.md` (Tier 1) + `specs/skill/<name>/spec.md` (Tier 2) |
| Bundled script CLI contracts (`skills/*/scripts/*.py`) | Yes | Owning skill's Tier 2 spec + `tests/scripts/test_<stem>.py` |
| `plugin.json` metadata & version | No separate spec | `plugin.json` + `scripts/schemas/agent-plugins/1.0.0/plugin.schema.json` |
| Internal harness, `scripts/`, CI, generated manifests | No (spec-less) | Deterministic gates (`just check`) + `.agents/knowledge/` |

## Two-Tier Architecture & Quality Rules

- **Tier 1 (`specs/skill/spec.md`)**: catalog-wide invariants shared across every shipped skill (description budgets, Portable-Floor-Only, self-containment, PEP 723 zero-dep script contract, role-based delegation, threat model controls). Never describes a single skill.
- **Tier 2 (`specs/skill/<name>/spec.md`)**: 1-to-1 observable contract for each shipped skill, holding purpose, skill-specific invariants, >= 3 implicit trigger scenarios, >= 3 near-miss negative scenarios, and >= 2 judgeable outcome tasks with rubrics.
- **Four quality rules**:
  1. Judgeable scenarios with explicit failure/edge-path coverage.
  2. Observable behaviour only—never prescribe internal code structure or diff mechanics.
  3. Value-free scenario names (`"Omitted carrier flag"` rather than `"Defaults to local"`).
  4. Verified against actual command/subagent runs, not diff inspection alone.

## Human Approval, Sync, and Tool-Upgrade Hygiene

- **Two human gates**: (1) maintainer agrees on Tier 1/Tier 2 spec changes before modifying shipped `skills/` behaviour; (2) after `just check`, behavioral tests, and clean-context review pass, update/sync specs with shipped code in the same change so spec and implementation never drift.
- **Drift resolution**: if a living spec disagrees with shipped skills or scripts, treat the drift as an active falsehood and resolve it before adding new features.
- **Tool-upgrade hygiene**: whenever specification tooling (such as `openspec init` or `openspec update`) regenerates files under `.agents/skills/`, immediately run `just mark-internal-skills` so every internal skill retains `metadata.internal: "true"` and stays hidden from external installers.
