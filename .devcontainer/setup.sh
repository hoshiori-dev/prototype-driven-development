#!/usr/bin/env bash
set -euo pipefail

if [[ -f package.json ]]; then
  if ! command -v node >/dev/null 2>&1; then
    echo "error: node >= 20 is required in PATH when package.json exists" >&2
    exit 1
  fi

  if ! command -v pnpm >/dev/null 2>&1; then
    echo "error: pnpm is required in PATH when package.json exists" >&2
    exit 1
  fi

  if [[ -f pnpm-lock.yaml ]]; then
    pnpm install --frozen-lockfile
  else
    pnpm install
  fi
fi

if command -v pre-commit >/dev/null 2>&1 && [[ -f .pre-commit-config.yaml ]]; then
  pre-commit install
fi

for cmd in uv just betterleaks openspec pre-commit gh git; do
  if ! command -v "$cmd" >/dev/null 2>&1; then
    echo "warning: optional or devcontainer tool '$cmd' not found on PATH; rebuild devcontainer or install it." >&2
  fi
done
