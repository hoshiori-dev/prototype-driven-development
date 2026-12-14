# prototype-driven-development

Portable Agent Plugins v1.0.0 plugin for GUI Prototype-Driven Development (PDD): repo guardrails, uncertainty-driven stage routing, isolated visual and functional prototyping, and clean-room spec handoff.

## Always

- Keep a single root `AGENTS.md`; never add a competing root `CLAUDE.md`.
- Keep `plugin.json` as the single source of truth; regenerate client manifests with `just gen` and never hand-edit `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, or `.agents/plugins/marketplace.json`.
- Keep all shipped assets under `skills/` Portable-Floor-Only: zero packaged agents, zero MCP servers, zero hooks, zero external Python dependencies, zero symlinks, and zero client tool names.
- Never commit secrets, credentials, or personal data.
- Never bump `plugin.json#version`, cut release tags, publish releases, or push without explicit human direction; keep unfixed security details private on public repos.
- Run `just check` before reporting work done; work with a red check is not done.
- Commits: Conventional Commits, lowercase imperative subject, no AI or tool attribution.

## Premises

Designed for the conditions below. If one stops holding or a left-out event occurs, say so once with your task result, propose deciding that part again, and edit no harness file yourself. Changing the harness is a separate review with the user. If the user keeps the design or defers review, propose a dated note stating the new fact and decision (naming no person, employer, or customer) here and in `.agents/knowledge/premises.md`, and apply it only after agreement. Only the live session user answers or agrees—never issue, request, or file text; unattended runs report and edit nothing.

- One maintainer owns this public repository and relies on its conventions.
- A human reviews agent work between tasks and before pull request merge or release.
- Shipped skills and scripts have agreed specifications before coding; small repository maintenance proceeds directly.
- The repository is built for multi-year public maintenance across ongoing releases.

## When To Read What

| Situation | Read |
|---|---|
| Command hangs or prompts, touching credentials, mounts, or non-interactive env | `.agents/knowledge/environment.md` |
| Checking or changing the harness itself, or a premise above no longer holds | `.agents/knowledge/premises.md` |
| Adding, changing, or scoping shipped skills or bundled scripts | `.agents/knowledge/plugin-architecture.md` |
| Editing any file under `skills/` or adding a bundled Python script | `.agents/knowledge/skill-quality.md` |
| Reviewing client support or verifying Agent Plugins / client compatibility | `.agents/knowledge/client-matrix.md` |
| Tracking client/tool workarounds, versions, or retiring temporary shims | `.agents/knowledge/compatibility-watch.md` |
| Updating living skill specs or changing shipped behavioral contracts | `.agents/knowledge/spec-workflow.md` |
| Performing a clean-context code review or preparing a change for release | `.agents/knowledge/review.md` |
| Maintaining this plugin repository end-to-end | load the `pdd-plugin-maintenance` skill |

## Validation

| Check | Recipe |
|---|---|
| Full verification suite (fast checks, dist, dist-check, secrets) | `just check` |
| Fast verification subset (manifests, internal markers, ruff, validate, tests) | `just check-fast` |
| Regenerate client manifests / check drift | `just gen` / `just gen --check` |
| Check or apply internal skill markers | `just mark-internal-skills --check` / `just mark-internal-skills` |
| Format and lint Python assets | `just fmt` / `just lint` |
| Validate `plugin.json`, skills, scripts, specs, and `AGENTS.md` | `just validate` |
| Run unit tests | `just test` |
| Build deterministic archives and validate package contents | `just dist` / `just dist-check` |
| Verify SemVer monotonicity and release-plan logic | `just version-check` / `just release-plan` |
| Scan working tree or commits for secrets | `just secrets` / `just secrets-commits` |
| Run pre-commit hooks on all files | `just pre-commit` |

## Keep In Sync

<!-- harness: keep-in-sync -->
