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

# Validate harness links, knowledge reachability, required paths, and entrypoint budget.
harness-check:
    uv run --no-project --python 3.12 scripts/check_harness.py --root .

# Fast verification subset (generated manifests, internal markers, ruff, validate, harness, tests).
check-fast: (gen "--check") (mark-internal-skills "--check") lint validate harness-check test

# Full verification suite (fast checks, deterministic dist archives, archive check, secret scan).
check: check-fast dist dist-check secrets

# Remove build and cache artifacts.
clean:
    rm -rf dist .pytest_cache .ruff_cache

draft_prefix := "checkpoint"
base_branch := "main"
remote := "origin"
subject_re := '^(feat|fix|docs|refactor|test|chore|ci|build|perf|style|revert)(\([a-z0-9-]+\))?: [a-z].{0,70}[^.]$'

# Commit everything in the working tree as a draft checkpoint.
checkpoint message:
    @if [ -z "$(git status --porcelain)" ]; then echo "checkpoint: nothing to commit; the tree is clean" >&2; exit 1; fi
    @git add -A
    @git commit --quiet -m "{{ draft_prefix }}: $1"
    @echo "checkpoint $(git rev-parse --short HEAD): {{ draft_prefix }}: $1"

# Squash every commit after <start> into one commit with <message>, non-interactively.
squash-task start message:
    @if ! git merge-base --is-ancestor "$1" HEAD; then echo "squash-task: $1 is not an ancestor of HEAD; pass the commit the task started from" >&2; exit 2; fi
    @if [ "$(git rev-parse "$1")" = "$(git rev-parse HEAD)" ]; then echo "squash-task: nothing after $1 to squash" >&2; exit 1; fi
    @upstream=$(git rev-parse --abbrev-ref '@{upstream}' 2>/dev/null || git rev-parse --verify --quiet --abbrev-ref "{{ remote }}/$(git rev-parse --abbrev-ref HEAD)" || true); if [ -n "$upstream" ]; then pushed=$(comm -12 <(git rev-list "$1..HEAD" | sort) <(git rev-list "$upstream" | sort)); if [ -n "$pushed" ]; then echo "squash-task: commits after $1 are already on $upstream; pushed history is reverted, not rewritten" >&2; exit 1; fi; fi
    @if [ -n "$(git status --porcelain)" ]; then echo "squash-task: the tree is dirty; run 'just checkpoint <message>' first" >&2; exit 1; fi
    @if ! printf '%s\n' "$2" | head -n1 | grep -Eq '{{ subject_re }}'; then echo "squash-task: subject '$2' does not match the commit convention {{ subject_re }}" >&2; exit 2; fi
    @git reset --quiet --soft "$1"
    @git commit --quiet -m "$2"
    @echo "squashed into $(git rev-parse --short HEAD): $2"

# Discard the current approach and return to <ref>, committing a checkpoint first when the tree is dirty.
rollback ref:
    @if ! git rev-parse --verify --quiet "$1^{commit}" >/dev/null; then echo "rollback: $1 does not name a commit" >&2; exit 2; fi
    @if [ -n "$(git status --porcelain)" ]; then git add -A; git commit --quiet -m "{{ draft_prefix }}: before rollback to $1"; echo "rollback: uncommitted work saved as $(git rev-parse --short HEAD) (reachable through git reflog)"; fi
    @git reset --quiet --hard "$1"
    @echo "rolled back to $(git rev-parse --short HEAD)"

# Push the current branch as one explicit ref, after checking that no draft commit remains on it.
push-one:
    @branch=$(git rev-parse --abbrev-ref HEAD); if [ "$branch" = "{{ base_branch }}" ]; then echo "push-one: on {{ base_branch }}; changes reach it through a pull request" >&2; exit 1; fi
    @drafts=$(git log --format='%h %s' "{{ base_branch }}..HEAD" | grep -E '^[0-9a-f]+ {{ draft_prefix }}: ' || true); if [ -n "$drafts" ]; then printf 'push-one: draft commits on the branch; run just squash-task <start> "<message>" first:\n%s\n' "$drafts" >&2; exit 1; fi
    @git push --set-upstream "{{ remote }}" HEAD

# Pre-publication scan for secrets, personal data, attribution, and internal markers.
publish-check *flags:
    uv run --no-project --python 3.12 scripts/check_publish.py "$@"

# Validate pull request title, body sections, checklist, and commit subjects.
pr-check *flags:
    uv run --no-project --python 3.12 scripts/check_pr.py "$@"

# Plan (default) or apply committed .github/labels.json against the GitHub repository.
labels *flags:
    uv run --no-project --python 3.12 scripts/sync_labels.py --file .github/labels.json --repo hoshiori-dev/prototype-driven-development "$@"

# Digest one failed GitHub Actions run into a compact JSON failure summary.
ci-log run_id *flags:
    uv run --no-project --python 3.12 scripts/run_log_digest.py --repo hoshiori-dev/prototype-driven-development --run-id "$1" "${@:2}"

# Strictly validate all OpenSpec specifications and active changes.
spec-check:
    openspec validate --all --strict --no-interactive

# Summarize OpenSpec changes touched between base and head commits.
spec-status base="origin/main" head="HEAD":
    uv run --no-project --python 3.12 scripts/spec_changes.py status --base "$1" --head "$2"

# Check that no unarchived OpenSpec changes remain in openspec/changes/.
spec-archived:
    uv run --no-project --python 3.12 scripts/spec_changes.py check --all

# Validate and safely archive one completed OpenSpec change (human-authorised only).
spec-archive id *flags:
    uv run --no-project --python 3.12 scripts/spec_changes.py archive "$1" "${@:2}"
