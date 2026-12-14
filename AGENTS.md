# prototype-driven-development

Portable Agent Plugins v1.0.0 plugin for GUI Prototype-Driven Development (PDD): repo guardrails, uncertainty-driven stage routing, isolated visual and functional prototyping, and Chinese-wall clean-room spec handoff.

## Always

- Keep `plugin.json` as the single source of truth; regenerate client manifests with `just gen` and never hand-edit `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, or `.agents/plugins/marketplace.json`.
- Keep all shipped assets under `skills/` Portable-Floor-Only: zero packaged agents, zero MCP servers, zero hooks, zero external Python dependencies, and zero client tool names.
- Run Python scripts and tests through `uv` with `UV_PYTHON_PREFERENCE=only-managed` and `--python 3.12` (managed in `justfile`).
- Commits: Conventional Commits, lowercase imperative subject, no AI or tool attribution, never commit secrets.

## Project Map

```text
plugin.json                       <- portable Agent Plugins v1.0.0 manifest
.claude-plugin/  .agents/plugins/ <- generated client manifests (`just gen`)
skills/<name>/                    <- 4 shipped skills + zero-dep Python 3.10+ scripts
specs/skill/                      <- Tier 1 & Tier 2 behavioral specifications
scripts/                          <- gen_manifests.py, check_plugin.py, build_dist.py
tests/scripts/                    <- pytest suites for shipped and repo scripts
tests/behavioral/                 <- behavioral trigger/near-miss/outcome eval cases
.agents/knowledge/  .agents/skills/ <- repo knowledge and internal maintenance skill
```

## When To Read What

| Situation | Read |
|---|---|
| Adding, changing, or scoping shipped skills or scripts | `.agents/knowledge/plugin-architecture.md` |
| Writing or auditing `skills/*` or `skills/*/scripts/*.py` | `.agents/knowledge/skill-quality.md` |
| Working on `justfile`, CI workflows, manifests, or release builds | `.agents/knowledge/harness-guide.md` |
| Maintaining this plugin repository end-to-end | `.agents/skills/pdd-plugin-maintenance/SKILL.md` |

## Validation

| Check | Command |
|---|---|
| Fast check suite (manifests, ruff, plugin validation, unit tests) | `just check-fast` |
| Full check suite (fast checks, deterministic dist archives, secrets) | `just check` |
| Regenerate client manifests / check for drift | `just gen` / `just gen --check` |
| Format and lint Python assets | `just fmt` / `just lint` |
| Validate `plugin.json`, skills, scripts, specs, and `AGENTS.md` | `just validate` |
| Run unit tests | `just test` |
| Build deterministic `.zip`, `.tar.gz`, and `.sha256` | `just dist` |
| Scan working tree / commit range for secrets | `just secrets` / `just secrets-commits` |
| Run pre-commit hooks on all files | `just pre-commit` |
| Clean build and cache outputs | `just clean` |

## Keep In Sync

| When this changes | Update |
|---|---|
| `plugin.json` | Run `just gen` and commit generated manifests |
| Any shipped skill or script | Update `specs/skill/<name>/spec.md`, `tests/scripts/`, and `README.md` |
| Any `justfile` recipe | Update the Validation table above and `.agents/knowledge/harness-guide.md` |
