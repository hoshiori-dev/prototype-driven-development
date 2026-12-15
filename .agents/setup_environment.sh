#!/usr/bin/env bash
# Bootstraps the repository's pinned toolchain, Python/uv caches, and git
# hooks for cloud environments. Reads CI tool pins from
# .github/actions/setup-tools/action.yml and justfile.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "$SCRIPT_DIR/.." && pwd)"
ACTION_YML="$REPO_ROOT/.github/actions/setup-tools/action.yml"
JUSTFILE="$REPO_ROOT/justfile"

PY_MINOR_RE='^[0-9]+\.[0-9]+$'
SEMVER_RE='^[0-9]+\.[0-9]+\.[0-9]+([.-][0-9A-Za-z.-]+)?$'
SHA256_RE='^[0-9a-fA-F]{64}$'

require_match() {
  local name="$1"
  local value="$2"
  local pattern="$3"
  local source_file="$4"
  if [[ ! "$value" =~ $pattern ]]; then
    printf 'Failed to parse %s from %s (got: %s)\n' "$name" "$source_file" "$value" >&2
    return 1
  fi
}

read_python_version() {
  awk '
    /^[[:space:]]*#/ { next }
    /^[[:space:]]*python-version:[[:space:]]*/ {
      line = $0
      sub(/^[[:space:]]*python-version:[[:space:]]*/, "", line)
      sub(/[[:space:]]*(#.*)?$/, "", line)
      gsub(/^["'\'']|["'\'']$/, "", line)
      print line
      exit
    }
  ' "$ACTION_YML"
}

read_action_pin() {
  local prefix="$1"
  awk -v prefix="$prefix" '
    /^[[:space:]]*#/ { next }
    {
      idx = index($0, prefix)
      if (idx > 0) {
        val = substr($0, idx + length(prefix))
        sub(/[^0-9A-Za-z._-].*$/, "", val)
        print val
        exit
      }
    }
  ' "$ACTION_YML"
}

read_betterleaks_env() {
  local key="$1"
  awk -v key="$key" '
    /^[[:space:]]*-[[:space:]]*name:[[:space:]]*Install betterleaks([[:space:]]*(#.*)?)?$/ {
      in_step = 1
      next
    }
    in_step && /^[[:space:]]*-[[:space:]]*(name|uses):/ {
      in_step = 0
    }
    !in_step || /^[[:space:]]*#/ { next }
    $0 ~ ("^[[:space:]]*" key ":[[:space:]]*") {
      line = $0
      sub("^[[:space:]]*" key ":[[:space:]]*", "", line)
      sub(/[[:space:]]*(#.*)?$/, "", line)
      gsub(/^["'\'']|["'\'']$/, "", line)
      print line
      exit
    }
  ' "$ACTION_YML"
}

read_just_pin() {
  local key="$1"
  awk -v key="$key" '
    /^[[:space:]]*#/ { next }
    $0 ~ ("^[[:space:]]*" key "[[:space:]]*:=[[:space:]]*") {
      line = $0
      sub("^[[:space:]]*" key "[[:space:]]*:=[[:space:]]*", "", line)
      sub(/[[:space:]]*(#.*)?$/, "", line)
      gsub(/^["'\'']|["'\'']$/, "", line)
      print line
      exit
    }
  ' "$JUSTFILE"
}

ensure_bashrc_path() {
  local path_line='export PATH="$HOME/.local/bin:$PATH"'
  touch "$HOME/.bashrc"
  local first_line=""
  first_line="$(head -n 1 "$HOME/.bashrc")"

  if [[ "$first_line" == export\ PATH=* && "$first_line" == *'$HOME/.local/bin'* ]]; then
    : # Preserve sibling-configured line-1 PATH (e.g. Node prefix + ~/.local/bin).
  elif [ "$first_line" != "$path_line" ]; then
    (
      tmp_rc="$(mktemp "$HOME/.bashrc.XXXXXX")"
      trap 'rm -f "$tmp_rc"' EXIT
      chmod --reference="$HOME/.bashrc" "$tmp_rc"
      {
        printf '%s\n' "$path_line"
        grep -vxF -- "$path_line" "$HOME/.bashrc" || [ "$?" -eq 1 ]
      } > "$tmp_rc"
      mv "$tmp_rc" "$HOME/.bashrc"
    )
  fi
}

export_effective_path() {
  local first_line=""
  first_line="$(head -n 1 "$HOME/.bashrc" 2>/dev/null || true)"
  local sibling_node_bin=""
  if [[ "$first_line" =~ \$HOME/\.local/node([0-9]+)/bin ]]; then
    local candidate="$HOME/.local/node${BASH_REMATCH[1]}/bin"
    if [ -d "$candidate" ]; then
      sibling_node_bin="$candidate"
    fi
  fi

  if [ -n "$sibling_node_bin" ]; then
    case ":${PATH}:" in
      ":${sibling_node_bin}:${HOME}/.local/bin:"*) ;;
      *) export PATH="${sibling_node_bin}:${HOME}/.local/bin:${PATH}" ;;
    esac
  else
    case ":${PATH}:" in
      ":${HOME}/.local/bin:"*) ;;
      *) export PATH="${HOME}/.local/bin:${PATH}" ;;
    esac
  fi
}

ensure_uv() {
  if ! command -v uv >/dev/null 2>&1; then
    printf 'uv is required in PATH to install Python %s, rust-just, and pre-commit\n' "$PYTHON_VERSION" >&2
    return 1
  fi
}

ensure_python() {
  if ! UV_PYTHON_PREFERENCE=only-managed uv python find "$PYTHON_VERSION" >/dev/null 2>&1; then
    UV_PYTHON_PREFERENCE=only-managed uv python install "$PYTHON_VERSION"
  fi
}

ensure_uv_tools() {
  if [ "$(just --version 2>/dev/null || true)" != "just ${JUST_VERSION}" ]; then
    UV_PYTHON_PREFERENCE=only-managed uv tool install --force "rust-just==${JUST_VERSION}"
    hash -r
  fi
  if [ "$(pre-commit --version 2>/dev/null || true)" != "pre-commit ${PRE_COMMIT_VERSION}" ]; then
    UV_PYTHON_PREFERENCE=only-managed uv tool install --force "pre-commit==${PRE_COMMIT_VERSION}"
    hash -r
  fi
}

ensure_openspec() {
  local current_version
  current_version="$(OPENSPEC_TELEMETRY=0 OPENSPEC_NO_UPDATE_CHECK=1 openspec --version 2>/dev/null | tr -d '\r' | tail -n 1 || true)"
  if [ "$current_version" = "$OPENSPEC_VERSION" ]; then
    return 0
  fi
  if ! command -v npm >/dev/null 2>&1; then
    printf 'npm is required in PATH to install @fission-ai/openspec@%s\n' "$OPENSPEC_VERSION" >&2
    return 1
  fi
  local global_prefix=""
  global_prefix="$(npm prefix -g 2>/dev/null || true)"
  global_prefix="${global_prefix%/}"
  local is_non_system_writable=0
  if [ -n "$global_prefix" ]; then
    case "$global_prefix" in
      /usr|/usr/local) ;;
      *)
        if [ -w "$global_prefix" ] && { [ ! -e "$global_prefix/lib" ] || [ -w "$global_prefix/lib" ]; }; then
          is_non_system_writable=1
        fi
        ;;
    esac
  fi

  if [ "$is_non_system_writable" -eq 1 ]; then
    npm install --global --no-fund --no-audit "@fission-ai/openspec@${OPENSPEC_VERSION}"
  else
    npm install --global --prefix "$HOME/.local" --no-fund --no-audit "@fission-ai/openspec@${OPENSPEC_VERSION}"
  fi
  hash -r
  current_version="$(OPENSPEC_TELEMETRY=0 OPENSPEC_NO_UPDATE_CHECK=1 openspec --version 2>/dev/null | tr -d '\r' | tail -n 1 || true)"
  if [ "$current_version" != "$OPENSPEC_VERSION" ]; then
    printf 'Expected openspec %s on PATH after install, got: %s (resolved: %s)\n' \
      "$OPENSPEC_VERSION" "${current_version:-none}" "$(command -v openspec 2>/dev/null || echo 'not found')" >&2
    return 1
  fi
}

ensure_betterleaks() {
  if command -v betterleaks >/dev/null 2>&1; then
    return 0
  fi
  if [ "$(uname -s)-$(uname -m)" != "Linux-x86_64" ]; then
    printf 'Unsupported platform for betterleaks install: %s-%s\n' "$(uname -s)" "$(uname -m)" >&2
    return 1
  fi
  (
    tmp="$(mktemp -d)"
    trap 'rm -rf "$tmp"' EXIT
    curl -sSfL \
      "https://github.com/betterleaks/betterleaks/releases/download/v${BETTERLEAKS_VERSION}/betterleaks_${BETTERLEAKS_VERSION}_linux_x64.tar.gz" \
      -o "$tmp/betterleaks.tar.gz"
    printf '%s  %s\n' "$BETTERLEAKS_SHA256" "$tmp/betterleaks.tar.gz" | sha256sum -c -
    tar -xzf "$tmp/betterleaks.tar.gz" -C "$tmp" betterleaks
    install -m 0755 "$tmp/betterleaks" "$HOME/.local/bin/betterleaks"
  )
  hash -r
}

main() {
  [ -f "$ACTION_YML" ] || { printf 'Missing %s\n' "$ACTION_YML" >&2; return 1; }
  [ -f "$JUSTFILE" ] || { printf 'Missing %s\n' "$JUSTFILE" >&2; return 1; }

  PYTHON_VERSION="$(read_python_version)"
  require_match "python-version" "$PYTHON_VERSION" "$PY_MINOR_RE" "$ACTION_YML"

  JUST_VERSION="$(read_action_pin "rust-just==")"
  require_match "rust-just version" "$JUST_VERSION" "$SEMVER_RE" "$ACTION_YML"

  PRE_COMMIT_VERSION="$(read_action_pin "pre-commit==")"
  require_match "pre-commit version" "$PRE_COMMIT_VERSION" "$SEMVER_RE" "$ACTION_YML"

  OPENSPEC_VERSION="$(read_action_pin "@fission-ai/openspec@")"
  require_match "@fission-ai/openspec version" "$OPENSPEC_VERSION" "$SEMVER_RE" "$ACTION_YML"

  BETTERLEAKS_VERSION="$(read_betterleaks_env "VERSION")"
  require_match "betterleaks VERSION" "$BETTERLEAKS_VERSION" "$SEMVER_RE" "$ACTION_YML"

  BETTERLEAKS_SHA256="$(read_betterleaks_env "SHA256")"
  require_match "betterleaks SHA256" "$BETTERLEAKS_SHA256" "$SHA256_RE" "$ACTION_YML"

  RUFF_VERSION="$(read_just_pin "ruff_version")"
  require_match "ruff_version" "$RUFF_VERSION" "$SEMVER_RE" "$JUSTFILE"

  PYTEST_VERSION="$(read_just_pin "pytest_version")"
  require_match "pytest_version" "$PYTEST_VERSION" "$SEMVER_RE" "$JUSTFILE"

  mkdir -p "$HOME/.local/bin"

  exec 9>"$HOME/.local/.env-setup.lock"
  flock 9
  ensure_bashrc_path
  export_effective_path
  ensure_uv
  ensure_python
  ensure_uv_tools
  ensure_openspec
  ensure_betterleaks
  flock -u 9
  exec 9>&-

  hash -r
  cd "$REPO_ROOT"
  UV_PYTHON_PREFERENCE=only-managed uvx "ruff@${RUFF_VERSION}" --version >/dev/null
  UV_PYTHON_PREFERENCE=only-managed uv run --no-project --python "$PYTHON_VERSION" --with "pytest==${PYTEST_VERSION}" pytest --version >/dev/null
  pre-commit install --install-hooks
}

main "$@"
