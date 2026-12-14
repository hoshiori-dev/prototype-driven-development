# prototype-driven-development

Portable Agent Plugins v1.0.0 plugin for GUI Prototype-Driven Development (PDD): repo guardrails, uncertainty-driven stage routing, isolated visual and functional prototyping, and Chinese-wall clean-room spec handoff.

## Always

- Keep a single root `AGENTS.md`; never add a competing root `CLAUDE.md`.
- Keep `plugin.json` as the single source of truth; regenerate client manifests with `just gen` and never hand-edit `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, or `.agents/plugins/marketplace.json`.
- Keep all shipped assets under `skills/` Portable-Floor-Only: zero packaged agents, zero MCP servers, zero hooks, zero external Python dependencies, zero symlinks, and zero client tool names.
- Human-only authority: never bump `plugin.json#version`, cut release tags, publish releases, or push without explicit human direction; keep unfixed security details private on public repos.
- Run Python scripts and tests through `uv` with `UV_PYTHON_PREFERENCE=only-managed` and `--python 3.12` (managed in `justfile`).
- Commits: Conventional Commits, lowercase imperative subject, no AI or tool attribution, never commit secrets.

## Project Map

```text
plugin.json                       <- portable Agent Plugins v1.0.0 manifest
.claude-plugin/  .agents/plugins/ <- generated client manifests (`just gen`)
skills/<name>/                    <- 4 shipped skills + zero-dep Python 3.10+ scripts
specs/skill/                      <- Tier 1 & Tier 2 living behavioral specifications
scripts/                          <- client registry, validators, dist, version & release scripts
tests/scripts/                    <- pytest suites for shipped and repo scripts
tests/behavioral/                 <- behavioral trigger/near-miss/outcome eval cases
.agents/knowledge/  .agents/skills/ <- repo knowledge and internal maintenance skill
```

## When To Read What

| Situation | Read |
|---|---|
| Adding, changing, or scoping shipped skills or scripts | `.agents/knowledge/plugin-architecture.md` |
| Writing or auditing `skills/*` or `skills/*/scripts/*.py` | `.agents/knowledge/skill-quality.md` |
| Client scope, official spec/client URLs, or loader workarounds | `.agents/knowledge/client-matrix.md`, `.agents/knowledge/compatibility-watch.md` |
| Updating `specs/skill/` or SDD gates/tool upgrades | `.agents/knowledge/spec-workflow.md` |
| Threat model, typical uses, or clean-context code review | `.agents/knowledge/review.md` |
| Working on `justfile`, CI/release workflows, manifests, or dist | `.agents/knowledge/harness-guide.md` |
| Maintaining this plugin repository end-to-end | `.agents/skills/pdd-plugin-maintenance/SKILL.md` |

## Validation

| Check | Command |
|---|---|
| Fast check suite (manifests, internal markers, ruff, validation, tests) | `just check-fast` |
| Full check suite (fast checks, deterministic dist, dist-check, secrets) | `just check` |
| Regenerate client manifests / check for drift | `just gen` / `just gen --check` |
| Check or apply `metadata.internal: "true"` on internal skills | `just mark-internal-skills --check` / `just mark-internal-skills` |
| Format and lint Python assets | `just fmt` / `just lint` |
| Validate `plugin.json`, skills, scripts, specs, and `AGENTS.md` | `just validate` |
| Inspect paths owned by a registered client | `just client-footprint <id>` |
| Run unit tests | `just test` |
| Build deterministic `.zip`, `.tar.gz`, and `.sha256` | `just dist` |
| Validate built archives, checksums, and packaged README links | `just dist-check` |
| Verify SemVer monotonicity and release-plan logic | `just version-check` / `just release-plan` |
| Print toolchain / client versions; refresh vendored schema | `just versions` / `just schemas-update` |
| Scan working tree / commit range for secrets | `just secrets` / `just secrets-commits` |
| Run pre-commit hooks on all files | `just pre-commit` |
| Clean build and cache outputs | `just clean` |

## Keep In Sync

| When this changes | Update |
|---|---|
| `plugin.json` or `scripts/clients.py` | Run `just gen` and commit generated manifests |
| `plugin.json#version` (human-directed release) | Release tag `v<version>` / release notes |
| Any shipped skill or script | Update `specs/skill/<name>/spec.md`, `tests/scripts/`, `tests/behavioral/eval_cases.json`, and `README.md` |
| Client support, loader behaviour, or workarounds | `.agents/knowledge/client-matrix.md` and `.agents/knowledge/compatibility-watch.md` |
| Component surface or untrusted input channel | `.agents/knowledge/review.md` |
| SDD / skill tool upgrade | Run `just mark-internal-skills` |
| Any `justfile` recipe or CI workflow | Update the Validation table above and `.agents/knowledge/harness-guide.md` |
