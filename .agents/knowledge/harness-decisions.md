Read this when checking or changing the harness itself, or when a premise in AGENTS.md no longer holds.

# Harness Premises & Key Decisions

Settled on 2026-12-14.

## Conditions this harness was designed for

| Condition | Value | How it was settled |
|---|---|---|
| Maintainers | One maintainer owning the public repository and reviewing external contributions | answered |
| Oversight | Human reviews between tasks and approves specs, PRs, and releases | answered |
| Goal clarity | Shipped skills and scripts follow agreed specs first; small repository maintenance proceeds directly | answered |
| Lifespan | Multi-year public repository across ongoing releases | answered |
| Platform and contributors | Public GitHub repository accepting external issues and fork pull requests | observed via git remote and platform inspection |
| Target agent clients | Claude Code, Codex, and Antigravity on the Agent Plugins v1.0.0 Portable Floor | answered |
| Weakest model tier | Mid-tier reasoning models | answered |

## Key Decisions & Rationale

| Decision | Why |
|---|---|
| Single root `AGENTS.md` without a competing root `CLAUDE.md` | Keeps one authoritative entrypoint across Claude Code, Codex, and Antigravity within the 120-line budget so instructions and `.agents/knowledge/` routing never drift between clients. |
| `plugin.json` single source of truth + `just gen` | Generating `.claude-plugin/*` and `.agents/plugins/marketplace.json` deterministically from `plugin.json` prevents multi-manifest version and metadata drift while keeping `just gen --check` mechanical. |
| Portable-Floor-Only `skills/` (zero packaged agents, MCP servers, hooks, or external PyPI deps) | Restricting shipped artifacts to portable skills and Python 3.10+ stdlib scripts ensures Agent Plugins v1.0.0 compatibility across all target clients, avoids install-time dependency failures, and keeps validation and packaging deterministic. |
| OpenSpec SDD on shipped skills vs. spec-less maintenance | Requiring `openspec/specs/skill/` agreement before altering shipped skill or script contracts protects users across releases, while letting repository harness, CI, test, and doc maintenance move directly without spec ceremony. |
| Explicit plan-based outward authority without `"ask"` permission fatigue | Separating safe local work (`allow`) from irreversible outward actions (`deny` or unapproved) lets agents finish local edits and checks uninterrupted, while keeping pushes, PR exposure, label syncs, and releases gated on human-approved plans or consolidated pending decisions. |
| Clean-context independent review | Briefing a fresh read-only subagent with component rows from `.agents/knowledge/review.md` and `.agents/knowledge/reviewer-brief.md` eliminates author framing bias and catches security, pipeline, and implementation defects before a PR is marked ready. |

## Left out on purpose

- **Packaged client agents, MCP servers, and plugin hooks**: omitted from `skills/` and `plugin.json` while targeting the Agent Plugins v1.0.0 Portable Floor (tracked in `.agents/knowledge/compatibility-watch.md`).
- **External PyPI dependencies in shipped scripts**: omitted so `skills/*/scripts/*.py` run with Python 3.10+ stdlib and `uv` only, avoiding third-party runtime breaks on user machines.
- **Compulsory OpenSpec proposals for internal harness/CI maintenance**: omitted so non-shipped repo work does not stall on spec overhead.
- **Mid-task `"ask"` permission prompts**: replaced by upfront plan approval, standing `allow`/`deny` rules in `.claude/settings.json` and `.codex/rules/authority.rules`, and consolidated `Pending decisions` lists.

## Source of truth

The entrypoint's premises and this file say the same; when the project's situation changes, both change in the same edit, made after the user agrees to it.
