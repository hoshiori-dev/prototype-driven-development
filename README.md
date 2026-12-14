# Prototype-Driven Development (`prototype-driven-development`)

An Agent Plugins v1.0.0 plugin for **GUI Prototype-Driven Development (PDD)**: set up lightweight PDD-only repo guardrails, route work by uncertainty, iterate on disposable visual and functional prototypes in isolated worktrees, and hand off clean-room, implementation-free contracts across a Chinese wall.

## Core Workflow

1. **Harness Setup (`prototype-harness-setup`)**: Install only PDD-specific guardrails—workflow contract, isolated workbench smoke commands, production contamination gate, and `archive/proto/*` read-deny rules.
2. **Planning & Stage Routing (`prototype-plan`)**: Clarify goals, Non-Goals, and 2–5 falsifiable Decision Questions; lock Stage 1 visual theme and design tokens; classify greenfield or brownfield strategy; and pick the lightest stage route.
3. **Visual & Functional Prototyping (`gui-prototype`)**: Isolate work in `proto/<slug>` via `proto_worktree.py`, build Stage 2 frontend-only visual prototypes with deterministic mock fixtures, an in-app State Switcher, and exhaustive state captures, or run Stage 3 functional spikes measuring real local behavior and pitfalls.
4. **Chinese-Wall Handoff (`prototype-handoff`)**: Detect the repository's spec carrier (`OpenSpec`, `Spec-Kit`, `SPEC.md`, or local handoff), compile Three-Lifespan implementation-free contracts, audit via `check_handoff.py`, archive and purge the prototype via `archive_proto.py`, and emit a fresh-session production kickoff brief.

## Shipped Skills & Scripts

| Skill | Purpose | Bundled Scripts |
|---|---|---|
| `prototype-harness-setup` | PDD-only repository guardrails and contamination gate | — |
| `prototype-plan` | Goal framing, Stage 1 theme/tokens, brownfield classification, stage routing | — |
| `gui-prototype` | Isolated Stage 2 visual prototypes and Stage 3 functional spikes | `skills/gui-prototype/scripts/proto_worktree.py` |
| `prototype-handoff` | Clean-room spec handoff, anti-anchoring audit, `proto/<slug>` archival | `skills/prototype-handoff/scripts/check_handoff.py`, `skills/prototype-handoff/scripts/archive_proto.py` |

All bundled scripts use Python 3.10+ standard library only (zero external runtime dependencies) with PEP 723 headers.

## Installation

- **Claude Code**:
  ```text
  /plugin marketplace add hoshiori-dev/prototype-driven-development
  /plugin install prototype-driven-development@prototype-driven-development
  ```
- **Codex**:
  ```bash
  codex plugin marketplace add .
  ```
  (Enabled for trusted checkouts via `.codex/config.toml`.)
- **Antigravity**: Install directly from the repository root or unpacked release archive (`dist/prototype-driven-development-<version>.zip`).

## Repository Development

```bash
just check-fast   # gen --check, ruff lint/format, check_plugin.py, pytest
just check        # check-fast + deterministic dist build + betterleaks scan
just gen          # regenerate .claude-plugin/ and .agents/plugins/ manifests
just dist         # build dist/<name>-<version>.zip, .tar.gz, and .sha256
```

## License

Apache-2.0 — see [LICENSE](LICENSE).
