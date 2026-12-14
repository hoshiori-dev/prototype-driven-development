# Repository Harness Guide

Read when editing repository automation, manifests, client registries, CI workflows, release automation, or `justfile` recipes.

## Environment & Normative Schema

- `/usr/bin/python3` on Debian/Ubuntu images may be `python3.14-minimal` (without `unittest` or `shlex`).
- Always run Python tools via `uv` with `UV_PYTHON_PREFERENCE=only-managed` and `--python 3.12` (configured in `justfile`).
- Vendored Agent Plugins v1.0.0 schema lives at `scripts/schemas/agent-plugins/1.0.0/plugin.schema.json` (refresh via `just schemas-update`).
- Development container config lives in `.devcontainer/devcontainer.json` and `.devcontainer/setup.sh`.

## Management Scripts (`scripts/`)

- `scripts/clients.py`: explicit client registry (`SUPPORTED_CLIENTS`: `claude-code`, `codex`, `antigravity`), generated file inventory, and client footprint lookup.
- `scripts/semver.py`: strict SemVer 2.0.0 parser/comparator and read-only git ref/tag lookups.
- `scripts/gen_manifests.py`: generates `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, and `.agents/plugins/marketplace.json` from `plugin.json` (`--check` catches drift).
- `scripts/check_plugin.py`: validates `plugin.json` against the vendored schema, shipped skills, YAML plain-scalar quoting, cross-skill script paths, symlinks, root isolation (`CLAUDE.md`, `agents/`, `com.*`), specs, `AGENTS.md` links/recipes, internal skill markers/collisions, and `--footprint <client>`.
- `scripts/build_dist.py`: builds deterministic `dist/<name>-<version>.zip`, `.tar.gz`, and `.sha256` from the explicit payload allowlist (rejecting symlinks).
- `scripts/check_dist.py`: directly inspects built `.zip` and `.tar.gz` entries, verifies `.sha256` checksums, rejects symlinks/path traversal/forbidden prefixes, checks executable modes on scripts, and verifies every packaged `README*.md` relative link resolves inside the archive.
- `scripts/check_version.py`: enforces SemVer 2.0.0 validity and version monotonicity against a base ref and existing `v*` release tags.
- `scripts/release_plan.py`: decides push (`--before <sha>`) vs manual dispatch (`--dispatch`) release plans, pre-release detection, and `$GITHUB_OUTPUT` emission.
- `scripts/mark_internal_skills.py`: idempotently checks (`--check`) or stamps `metadata.internal: "true"` on every `.agents/skills/*/SKILL.md`.

## Verification & Release Recipes (`justfile`)

- `just check-fast`: `gen --check`, `mark-internal-skills --check`, `lint`, `validate`, `test`.
- `just check`: `check-fast`, `dist`, `dist-check`, `secrets`.
- `just dist-check`: direct archive + checksum + packaged README link inspection.
- `just version-check [base]`: SemVer monotonicity and tag-order check.
- `just release-plan (--before <sha> | --dispatch)`: release decision gate for CI.
- `just client-footprint <id>`: prints paths owned by `claude-code`, `codex`, or `antigravity`.
- `just versions`: prints installed toolchain and client CLI versions.
- `.github/workflows/release.yml`: two-stage least-privilege release (`verify-and-build` read-only -> `publish` contents:write), serialized with `cancel-in-progress: false` and pinned CI actions/tools.
