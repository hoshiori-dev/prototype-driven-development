# Task runner for the prototype-driven-development plugin repository.

set shell := ["bash", "-euo", "pipefail", "-c"]
set positional-arguments

export UV_PYTHON_PREFERENCE := "only-managed"
export PAGER := "cat"
export GIT_PAGER := "cat"
export GIT_TERMINAL_PROMPT := "0"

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

# Run pytest unit tests under tests/scripts/.
test:
    PYTHONDONTWRITEBYTECODE=1 uv run --no-project --python 3.12 --with pytest=={{ pytest_version }} pytest -q -p no:cacheprovider tests/scripts/

# Build deterministic release archives (.zip, .tar.gz, .sha256) into dist/.
dist *flags:
    uv run --no-project --python 3.12 scripts/build_dist.py "$@"

# Secret scan of the working tree.
secrets:
    betterleaks dir . --no-banner --redact

# Secret scan of commits in a git range (empty: entire history).
secrets-commits range="":
    GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=safe.directory GIT_CONFIG_VALUE_0='*' betterleaks git . --no-banner --redact {{ if range == "" { "" } else { quote("--log-opts=" + range) } }}

# Run every pre-commit hook on every file.
pre-commit:
    pre-commit run --all-files

# Fast verification subset (generated manifests, ruff lint/format, plugin validation, unit tests).
check-fast: (gen "--check") lint validate test

# Full verification suite (fast checks, deterministic dist archives, secret scan).
check: check-fast dist secrets

# Remove build and cache artifacts.
clean:
    rm -rf dist .pytest_cache .ruff_cache
