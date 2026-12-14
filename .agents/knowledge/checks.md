Read this when changing a check, a hook, or a CI file, or when a check fails.

# Checks

Commit-hook budget: ~10 seconds on a typical commit.

## Where each check runs

| Check | Tool | Hook | Recipe | CI job |
|---|---|---|---|---|
| Generated manifests & internal skills | `gen_manifests.py`, `mark_internal_skills.py` | yes | `just gen --check`, `just mark-internal-skills --check` | `checks / check-fast` |
| Format & lint | `ruff format --check`, `ruff check --extend-select BLE001,S110` | yes | `just lint` | `checks / check-fast` |
| Secret scan | `betterleaks` | yes | `just secrets` | `secrets / scan` |
| Plugin & skill validation | `scripts/check_plugin.py` | yes | `just validate` | `checks / check-fast` |
| Harness invariants & links | `scripts/check_harness.py` | yes | `just harness-check` | `checks / harness` |
| OpenSpec strict validation | `openspec validate --all --strict --no-interactive` | no | `just spec-check` | `checks / spec` |
| Archive gate on ready PRs | `scripts/spec_changes.py` | no | `just spec-archived` | `checks / spec-archived` |
| Pull request metadata check | `scripts/check_pr.py` | no | `just pr-check` | `checks / pr` |
| Pre-publication privacy & attribution scan | `scripts/check_publish.py` | no | `just publish-check` | manual pre-push gate |
| Unit tests | `pytest` | no: over budget | `just test` | `checks / check-fast` |
| Archive build & check | `build_dist.py`, `check_dist.py` | no: over budget | `just dist`, `just dist-check` | `checks / dist` |
| SemVer monotonicity | `scripts/check_version.py` | no | `just version-check` | `checks / version` |

`checks / gate` passes only when every required job succeeds; a failed or cancelled job fails it.

## Changing a rule

The files below are soft read-only: an agent may edit them, but never to weaken a lint, type, test, or build rule, and never to delete an assertion, so that a failing check passes. When a check fails, fix the code, or make an adjustment that keeps the rule's invariant (with its reason beside it), or propose the rule change to the user and wait.

- `.pre-commit-config.yaml` (outside the secret-scan hook)
- `.github/workflows/checks.yml`, `.github/workflows/push.yml`, `.github/workflows/pr.yml`, `.github/workflows/release.yml`, `.github/workflows/labels.yml`
- `.claude/settings.json` and `.codex/rules/authority.rules`
- `scripts/check_plugin.py`, `scripts/check_harness.py`, `scripts/check_pr.py`, `scripts/check_publish.py`, `scripts/spec_changes.py`, `scripts/check_dist.py`, `scripts/check_version.py`, `scripts/release_plan.py`

Hard read-only, never changed by an agent: the `betterleaks` hook in `.pre-commit-config.yaml` and `.github/workflows/secret.yml`. A refusal from either is a policy boundary; report it.

## Output

Every check runs with quiet flags (`-q`, `--no-banner`, `--redact`, `OPENSPEC_NO_UPDATE_CHECK=1`, `OPENSPEC_TELEMETRY=0`, `DO_NOT_TRACK=1`, `NO_COLOR=1`); read errors directly.

## Toolchain pinning

CI tool versions live in `.github/actions/setup-tools/action.yml` and `justfile`; the dev container configures its own in `.devcontainer/devcontainer.json`; cloud environments read the CI pins from `.github/actions/setup-tools/action.yml` and `justfile` via `.agents/environment.json` and `.agents/setup_environment.sh`. When one changes, check the others.
