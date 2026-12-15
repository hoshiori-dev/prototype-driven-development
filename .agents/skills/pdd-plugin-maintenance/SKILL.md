---
name: pdd-plugin-maintenance
description: Maintainer workflow for updating prototype-driven-development skills, zero-dependency Python scripts, generated client manifests, specs, and release archives in this repository. Internal repository skill only; not shipped in plugin distributions.
license: Apache-2.0
metadata:
  internal: "true"
---

# PDD Plugin Maintenance

Internal maintainer guide for keeping `prototype-driven-development` manifests, client footprints, skills, scripts, specs, and distribution archives consistent.

## Rules on every step

- Keep `plugin.json` as the single source of truth; never hand-edit `.claude-plugin/*` or `.agents/plugins/marketplace.json`.
- Never bump `plugin.json#version`, cut release tags, or publish releases without explicit human direction.
- Keep shipped skills under `skills/` free of repo-specific `just` recipes, client tool names, cross-skill script paths, `${PLUGIN_ROOT}`, and sibling plugin names.
- Never bypass `scripts/check_plugin.py`, `scripts/check_dist.py`, `scripts/check_version.py`, or weaken ruff/secret-scan rules.

## Workflow

1. **Manifest or client scope updates**: Edit `plugin.json` (or `scripts/clients.py`), run `just gen`, and update `.agents/knowledge/client-matrix.md` and `compatibility-watch.md`.
2. **Skill or script updates**: Follow `.agents/knowledge/skill-quality.md`, `plugin-architecture.md`, and `spec-workflow.md`. Update Tier 1/2 specs under `openspec/specs/skill/` and unit tests under `tests/scripts/`.
3. **Internal tool upgrades**: After any SDD or skill-scaffolding tool update, run `just mark-internal-skills` so `.agents/skills/*` keeps `metadata.internal: "true"`.
4. **Verify & review**: Run `just check` (includes `gen --check`, `mark-internal-skills --check`, `lint`, `validate`, `harness-check`, `test`, `dist`, `dist-check`, `secrets`), `just spec-check`, `just version-check`, and follow `.agents/knowledge/review.md` for clean-context review before release.

## Gotchas

- `scripts/build_dist.py` and `scripts/check_dist.py` enforce an explicit allowlist and reject symlinks and broken relative links in packaged `README.md`.
- Always run Python via `uv run --no-project --python 3.12` so `unittest` and `shlex` are available.
