# Task runner for the prototype-driven-development plugin repository.

set shell := ["bash", "-euo", "pipefail", "-c"]
set positional-arguments

export UV_PYTHON_PREFERENCE := "only-managed"
export CI := "true"
export PAGER := "cat"
export GIT_PAGER := "cat"
export GIT_TERMINAL_PROMPT := "0"
export OPENSPEC_NO_UPDATE_CHECK := "1"
export OPENSPEC_TELEMETRY := "0"
export DO_NOT_TRACK := "1"
export NO_COLOR := "1"

# Pinned tool versions run through uv/uvx.
ruff_version := "0.15.0"
pytest_version := "9.0.2"
ruff_select := "--extend-select BLE001,S110"

# List recipes.
default:
    @just --list

# Generate client-specific manifests from plugin.json (`--check`: report drift only).
gen *flags:
    uv run --no-project --python 3.12 scripts/gen_manifests.py "$@"

# Ensure every internal skill under .agents/skills/ declares metadata.internal: "true".
mark-internal-skills *flags:
    uv run --no-project --python 3.12 scripts/mark_internal_skills.py "$@"

# Format repo Python scripts, tests, and shipped skill scripts.
fmt:
    uvx ruff@{{ ruff_version }} format scripts/ tests/
    if compgen -G 'skills/*/scripts/*.py' >/dev/null; then uvx ruff@{{ ruff_version }} format skills/; else echo "ruff: no Python under skills/"; fi

# Lint and format-check repo Python scripts, tests, and shipped skill scripts.
lint:
    uvx ruff@{{ ruff_version }} check {{ ruff_select }} scripts/ tests/
    uvx ruff@{{ ruff_version }} format --check scripts/ tests/
    if compgen -G 'skills/*/scripts/*.py' >/dev/null; then uvx ruff@{{ ruff_version }} check {{ ruff_select }} skills/ && uvx ruff@{{ ruff_version }} format --check skills/; else echo "ruff: no Python under skills/"; fi

# Validate plugin.json, shipped skills, script hygiene, specs, and AGENTS.md.
validate:
    uv run --no-project --python 3.12 scripts/check_plugin.py

# Print paths owned by a registered client (claude-code | codex | antigravity).
client-footprint id:
    uv run --no-project --python 3.12 scripts/check_plugin.py --footprint "$1"

# Run pytest unit tests under tests/scripts/.
test:
    PYTHONDONTWRITEBYTECODE=1 uv run --no-project --python 3.12 --with pytest=={{ pytest_version }} pytest -q -p no:cacheprovider --tb=short tests/scripts/

# Run one or more pytest test files or directories.
test-file +paths:
    PYTHONDONTWRITEBYTECODE=1 uv run --no-project --python 3.12 --with pytest=={{ pytest_version }} pytest -q -p no:cacheprovider --tb=short "$@"

# Build deterministic release archives (.zip, .tar.gz, .sha256) into dist/.
dist *flags:
    uv run --no-project --python 3.12 scripts/build_dist.py "$@"

# Validate built dist/ archives, SHA-256 checksums, entry allowlists, and packaged README links.
dist-check:
    uv run --no-project --python 3.12 scripts/check_dist.py

# Check that plugin.json#version is valid SemVer 2.0.0 and monotonic against base and release tags.
version-check base="main":
    uv run --no-project --python 3.12 scripts/check_version.py --base "$1"

# Decide whether HEAD should publish a release (`--before <sha>` or `--dispatch`).
release-plan *flags:
    uv run --no-project --python 3.12 scripts/release_plan.py "$@"

# Refresh the vendored Agent Plugins v1.0.0 JSON schema.
schemas-update:
    curl -sfL "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json" -o "scripts/schemas/agent-plugins/1.0.0/plugin.schema.json"

# Print installed toolchain and optional client CLI versions.
versions:
    uv --version
    just --version
    git --version
    openspec --version
    betterleaks version
    gh --version | head -n 1
    @for cli in claude codex agy; do if command -v "$cli" >/dev/null 2>&1; then "$cli" --version 2>/dev/null | head -n 1 || echo "$cli: installed"; else echo "$cli: not installed"; fi; done

# Secret scan of the working tree.
secrets:
    betterleaks dir . --no-banner --redact

# Secret scan of commits in a git range (empty: entire history).
secrets-commits range="":
    GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=safe.directory GIT_CONFIG_VALUE_0='*' betterleaks git . --no-banner --redact {{ if range == "" { "" } else { quote("--log-opts=" + range) } }}

# Run every pre-commit hook on every file.
pre-commit:
    pre-commit run --all-files

# Fast verification subset (generated manifests, internal markers, ruff lint/format, plugin validation, unit tests).
check-fast: (gen "--check") (mark-internal-skills "--check") lint validate test

# Full verification suite (fast checks, deterministic dist archives, archive check, secret scan).
check: check-fast dist dist-check secrets

# Remove build and cache artifacts.
clean:
    rm -rf dist .pytest_cache .ruff_cache
