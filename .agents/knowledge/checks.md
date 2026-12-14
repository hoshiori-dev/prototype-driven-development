Read this when changing a check, a hook, or a CI file, or when a check fails.

# Checks

Commit-hook budget: ~10 seconds on a typical commit.

## Where each check runs

| Check | Tool | Hook | Recipe | CI job |
|---|---|---|---|---|
| Generated manifests & internal skills | `gen_manifests.py`, `mark_internal_skills.py` | no | `just gen --check`, `just mark-internal-skills --check` | `checks / manifest` |
| Format | `ruff format --check` | yes | `just lint` | `checks / lint` |
| Lint | `ruff check --extend-select BLE001,S110` | yes | `just lint` | `checks / lint` |
| Secret scan | `betterleaks` | yes | `just secrets` | `secret / scan` |
| Plugin & skill validation | `scripts/check_plugin.py` | yes | `just validate` | `checks / validate` |
| Unit tests | `pytest` | no: over budget | `just test` | `checks / test` |
| Archive build & check | `build_dist.py`, `check_dist.py` | no: over budget | `just dist`, `just dist-check` | `checks / dist` |
| SemVer monotonicity | `scripts/check_version.py` | no | `just version-check` | `checks / version` |

`checks / gate` passes only when every required job above succeeds; a skipped required job fails it.

## Changing a rule

The files below are soft read-only: an agent may edit them, but never to weaken a lint, type, test, or build rule, and never to delete an assertion, so that a failing check passes. When a check fails, fix the code, or make an adjustment that keeps the rule's invariant (with its reason beside it), or propose the rule change to the user and wait.

- `.pre-commit-config.yaml` (outside the secret-scan hook)
- `.github/workflows/checks.yml`, `.github/workflows/push.yml`, `.github/workflows/release.yml`
- `scripts/check_plugin.py`, `scripts/check_dist.py`, `scripts/check_version.py`, `scripts/release_plan.py`

Hard read-only, never changed by an agent: the `betterleaks` hook in `.pre-commit-config.yaml` and `.github/workflows/secret.yml`. A refusal from either is a policy boundary; report it.

## Output

Every check runs with quiet flags (`-q`, `--no-banner`, `--redact`, `OPENSPEC_NO_UPDATE_CHECK=1`, `OPENSPEC_TELEMETRY=0`, `DO_NOT_TRACK=1`, `NO_COLOR=1`); read the errors directly.

## Custom checks

- `scripts/check_plugin.py`: standard-library Python script verifying `plugin.json`, shipped `skills/*/SKILL.md` frontmatter and description budgets, zero ungrounded client tool names, relative links, zero external dependencies, and client footprint isolation.
- `scripts/check_version.py` & `scripts/release_plan.py`: standard-library Python scripts verifying SemVer 2.0.0 monotonicity against `base` and release tags, plus tag-skip bootstrap safety when `plugin.json` is newly introduced onto `main`.
