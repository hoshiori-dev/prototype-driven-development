# Tier 1 Skill Specification — Global Invariants

Global invariants governing all shipped skills in the `prototype-driven-development` plugin (`prototype-harness-setup`, `prototype-plan`, `gui-prototype`, `prototype-handoff`).

## 1. Frontmatter & Description Budget

- Every shipped skill under `skills/<name>/SKILL.md` MUST declare:
  - `name`: exact match to its directory `<name>`
  - `description`: non-empty, `<= 700` characters per skill, and MUST include an explicit `Not for ...` exclusion clause defining negative scope
  - `license: Apache-2.0`
  - `compatibility: Requires git and Python 3.10+ (or uv) to run bundled scripts.` ONLY if `skills/<name>/scripts/` exists; omitted otherwise
  - NO `metadata.internal: "true"` on shipped user-facing skills (internal maintenance skills live under `.agents/skills/` and set `metadata.internal: "true"`)
- **Total Description Budget**: Sum of `description` lengths across all shipped skills MUST remain `<= 8,000` characters (keeping agent skill-index overhead bounded).

## 2. Portable-Floor-Only Architecture

- **Cross-client portability**: Skills, manifests, and references target only the lowest-common-denominator portable Agent Skills floor.
- **Zero client-specific tool names**: Never name client-specific runtime primitives (such as subagent or user-question tool identifiers) inside shipped skills or references; express requirements by capability (e.g., "the user prompt tool" or "a read-only subagent").
- **Zero MCP servers & zero packaged agents**: The plugin ships zero MCP servers and zero packaged agent definitions; `.claude-plugin/plugin.json` MUST NOT emit an `agents` field.
- **Body structure & size**: Each `SKILL.md` MUST contain an H1 `# Title`, one purpose paragraph, `## Rules on every step`, numbered workflow/mode sections, and `## Gotchas`, and stay concise (`<= 500` lines).

## 3. Self-Contained Relative Links

- Every link inside `skills/<name>/` MUST be relative and stay strictly within `skills/<name>/`.
- Forbidden patterns anywhere in shipped skills: `../` traversal links, cross-skill links, plugin-root environment variables, machine-specific absolute home/workspace paths, and hardcoded sibling plugin names.
- Every non-hidden file under `skills/<name>/references/` and `skills/<name>/scripts/` MUST be linked from `skills/<name>/SKILL.md` with explicit load conditions or invocation instructions (`--help` first, relative `scripts/<script>.py` path, absolute target arguments).

## 4. PEP 723 Zero-Dependency Python 3.10+ Scripts

- Every bundled script under `skills/*/scripts/*.py` MUST:
  - Be executable (`chmod +x`) with shebang `#!/usr/bin/env -S uv run --script`
  - Declare a PEP 723 inline metadata block with `requires-python = ">=3.10"` and `dependencies = []`
  - Depend solely on Python 3.10+ standard library modules (zero external packages)
  - Never call `subprocess` with `shell=True` and never call `input()`
  - Provide `--help` with concrete usage examples, `--json` structured stdout output, stderr diagnostics, output truncation guards on verbose reports, and deterministic exit codes (`0` success, `1` domain/validation failure, `2` invalid arguments or missing prerequisites)
  - Have a matching unit test suite under `tests/scripts/test_<stem>.py`

## 5. Role-Based Handoff

- Skills coordinate by functional role rather than naming external plugins or specific clients (for example, "the repository's spec-driven approval and implementation workflow" or "the repository's general engineering harness").
- Prototype-stage skills (`prototype-plan`, `gui-prototype`) never emit production `src/` code or approve specs; `prototype-handoff` compiles implementation-free contracts and stops with a fresh-session kickoff brief before clean-room production begins.

## 6. Four Threat-Model Surfaces

All four skills and three scripts collectively defend against four core PDD failure surfaces:

1. **Credential & PII Leakage**: Prototype fixtures and brownfield snapshots MUST be deterministically sanitized; real auth tokens, cookies, API keys, PII, and remote production database connections are strictly prohibited.
2. **Prototype Contamination**: Prototype code and routes MUST remain isolated in `proto/<slug>` worktrees (or `prototypes/<slug>/`) and be blocked from production builds/imports by a repository-owned Contamination Gate.
3. **Chinese-Wall Breach & Implementation Anchoring**: Handoff contracts MUST strip prototype source code, component trees, and `proto/*` / `archive/proto/*` paths; clean-room production sessions MUST be explicitly barred from reading or checking out `archive/proto/*`.
4. **Unsafe Destructive Git / Filesystem Actions**: Scripts MUST reject `..` path traversal and symlink escapes, refuse to force-remove dirty worktrees, never invoke `git branch -D` or `git push`, and require dry-run inspection plus explicit human confirmation before archiving or deleting prototype branches.
