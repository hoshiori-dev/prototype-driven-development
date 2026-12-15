Read this when a command hangs or prompts, before touching a credential,
a mount, a container or sandbox file, a security hook, or a lint, test,
or validation configuration, when a tool you expected is missing,
and when asked what this environment can reach.

# Agent Environment

## Where you run

Agents run inside the repository dev container configured by `.devcontainer/` on Linux with open outbound network access so `uv` can fetch managed Python toolchains/packages, `npx`/`openspec` can validate schemas, and `gh` can inspect or update GitHub repository state when authorised.

Cloud environments bootstrap the pinned toolchain, Python/uv caches, and pre-commit hooks via `.agents/environment.json` and `.agents/setup_environment.sh`, reading CI tool pins from `.github/actions/setup-tools/action.yml` and `justfile`.

## Credentials

- `SSH_AUTH_SOCK`: forwarded host SSH agent socket used by Git SSH operations if configured.
- `gh` CLI auth (`gist`, `read:org`, `repo`, `workflow` scopes): GitHub CLI session used for readback, PR creation, and explicitly authorised repository administration.

Never print, copy, or commit a credential's value.
Never widen a token or add a credential; ask the owner.

## Tools

| Tool | Use it for | Reaches |
|---|---|---|
| `just` | Running repository checks, generators, tests, and OpenSpec helpers | Local workspace and GitHub API only in explicitly named remote recipes |
| `uv` / `uvx` | Running Python 3.12 (`UV_PYTHON_PREFERENCE=only-managed`) and `ruff` | Local workspace and `uv` toolchain/package cache |
| `openspec` | Validating `openspec/specs/` and inspecting OpenSpec changes | Local workspace (`OPENSPEC_NO_UPDATE_CHECK=1`, `OPENSPEC_TELEMETRY=0`) |
| `betterleaks` | Scanning working tree and commits for secrets | Local workspace and git history (read-only) |
| `pre-commit` | Running git commit/pre-push hooks locally | Local workspace and hook environments |
| `gh` | Inspecting PRs/workflows and running owner-approved GitHub operations | GitHub API for `hoshiori-dev/prototype-driven-development` |
| `git` | Branching, diffing, staging, committing, and querying commit history | Local `.git` database; `origin` only on explicit push |

Not provided on purpose: shipped plugin MCP servers, shipped hooks, or external Python package dependencies under `skills/`. When a shipped skill needs runtime automation, use Python 3.10+ standard library scripts only; do not add third-party dependencies.

## Files you must not change

Never change these; when one blocks the work, stop and report.

- Host files outside the workspace mount and container SSH/GitHub credential stores (outside container authority by convention).
- `LICENSE` and `plugin.json#version` without explicit human direction (human-only authority by convention).

Change these only under the rule in `.agents/knowledge/checks.md`:

- `.pre-commit-config.yaml` and `.github/workflows/*.yml`
- `.claude/settings.json` and `.codex/rules/authority.rules`
- `.agents/environment.json` and `.agents/setup_environment.sh`
- `scripts/check_*.py` and `scripts/spec_changes.py`

A refusal from a security rule, a read-only mount,
or the network is a policy boundary, not a fault:
do not retry it by another route; report it with the action that was refused.

## Non-interactive commands

Run project commands through `just` recipes; `justfile` exports `CI=true`, `PAGER=cat`, `GIT_PAGER=cat`, `GIT_TERMINAL_PROMPT=0`, `OPENSPEC_NO_UPDATE_CHECK=1`, `OPENSPEC_TELEMETRY=0`, `DO_NOT_TRACK=1`, `NO_COLOR=1`, and `UV_PYTHON_PREFERENCE=only-managed`. When running a tool directly, set those same variables on the command line.

`openspec validate` must always be passed `--strict --no-interactive`.
