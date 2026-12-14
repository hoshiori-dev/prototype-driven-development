---
name: pdd-plugin-maintenance
description: Maintainer workflow for updating prototype-driven-development skills, zero-dependency Python scripts, generated client manifests, and release archives in this repository. Internal repository skill only; not shipped in plugin distributions.
license: Apache-2.0
metadata:
  internal: "true"
---

# PDD Plugin Maintenance

Internal maintainer guide for keeping `prototype-driven-development` manifests, skills, scripts, specs, and distribution archives consistent.

## Rules on every step

- Keep `plugin.json` as the single source of truth; never hand-edit `.claude-plugin/*` or `.agents/plugins/marketplace.json`.
- Keep shipped skills under `skills/` free of repo-specific `just` recipes, client tool names, and sibling plugin names.
- Never bypass `scripts/check_plugin.py` or weaken ruff/secret-scan rules.

## Workflow

1. **Manifest updates**: Edit `plugin.json`, then run `just gen` to regenerate `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, and `.agents/plugins/marketplace.json`.
2. **Skill or script updates**: Follow `.agents/knowledge/skill-quality.md` and `.agents/knowledge/plugin-architecture.md`. Update the matching Tier 2 spec under `specs/skill/<name>/spec.md` and unit tests under `tests/scripts/`.
3. **Verify**: Run `just check-fast` (or `just check` before tagging a release) and inspect `dist/` output with `just dist --tag v<version>`.

## Gotchas

- `scripts/build_dist.py` excludes `.agents/` and `tests/` from release archives by allowlist; internal skills under `.agents/skills/` never ship to end users.
- Always run Python via `uv run --no-project --python 3.12` so `unittest` and `shlex` are available.
