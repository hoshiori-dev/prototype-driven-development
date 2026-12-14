Read this when calling a task done, when a check fails, or when verifying plugin and repository behavior.

# Verifying Work

## Commands

| When | Command | Takes | Prints |
|---|---|---|---|
| After every small change | `just check-fast` | ~10 s | manifest, internal marker, ruff, validation, and pytest summaries |
| One test file or directory | `just test-file <path>` | ~1-3 s | short tracebacks (`--tb=short`) and per-file summary |
| Before calling a task done | `just check` | ~15-30 s | fast checks, deterministic `dist/` build, archive check, and `betterleaks` scan |

A red result is fixed in the code. Never weaken a test, expected output, schema, or threshold to make a check green.

## Tests & Fixtures

- Unit tests live under `tests/scripts/` and run offline in isolated `tmp_path` fixtures via `uv run --no-project --python 3.12 --with pytest==<pinned>`.
- Behavioral eval cases (positive triggers, near-miss negatives, and baseline outcome scenarios) live in `tests/behavioral/eval_cases.json`.
- Deterministic package builds write `.zip`, `.tar.gz`, and `.sha256` into `dist/`, verified by `just dist-check` against package entry allowlists and packaged `README.md` links.
- A bug fix starts with a failing unit test reproducing the defect before editing implementation code.

## Evidence

A finished task reports the exact commands run after the final edit and their observed output counts or tails in the final message and pull request body. Do not infer or extrapolate unrun checks.

## A human verifies

- End-to-end live client loading (`claude`, `codex`, `antigravity`) and cross-model behavioral spot checks (`mid-tier` vs strong-tier reasoning) when automated eval runners are not invoked in CI.
- Visual rendering in headless-incapable desktop toolchains when downstream users test `gui-prototype` outside browser-capable environments.
- Remote GitHub pull request approval, `just spec-archive` authorization, Squash merges, and release tag creation.
