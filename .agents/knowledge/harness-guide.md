# Repository Harness Guide

Read when editing repository automation, manifests, CI workflows, or `justfile` recipes.

## Environment

- `/usr/bin/python3` on Debian/Ubuntu images may be `python3.14-minimal` (without `unittest` or `shlex`).
- Always run Python tools via `uv` with `UV_PYTHON_PREFERENCE=only-managed` and `--python 3.12` (configured in `justfile`).
- Development container config lives in `.devcontainer/devcontainer.json` and `.devcontainer/setup.sh`.

## Management Scripts (`scripts/`)

- `scripts/gen_manifests.py`: generates `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, and `.agents/plugins/marketplace.json` from `plugin.json`. Use `--check` in CI and `just check-fast` to catch drift.
- `scripts/check_plugin.py`: validates `plugin.json`, shipped skills, script hygiene, Tier 1+2 specs, `AGENTS.md` links/paths/recipes, and internal `.agents/skills/*` markers.
- `scripts/build_dist.py`: builds deterministic `dist/<name>-<version>.zip`, `.tar.gz`, and `.sha256` from the strict payload allowlist (`plugin.json`, `LICENSE`, `README.md`, generated manifests, and `skills/**` excluding caches and tests).

## Verification Recipes (`justfile`)

- `just check-fast`: runs `gen --check`, `lint`, `validate`, and `test`.
- `just check`: runs `check-fast`, `dist`, and `secrets`.
- `just pre-commit`: runs all `.pre-commit-config.yaml` hooks across the repository.
- `just secrets` / `just secrets-commits`: scans working tree or commit ranges with `betterleaks` and `.betterleaks.toml`.
