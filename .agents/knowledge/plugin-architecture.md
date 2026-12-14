# Plugin Architecture

Read before adding, changing, or removing a shipped skill or bundled script, or when updating how the four Prototype-Driven Development (PDD) stages hand work to one another.

## Portable-Floor-Only Packaging

`prototype-driven-development` targets the portable floor of Agent Plugins v1.0.0:

- **Zero packaged agents** (`.claude-plugin/plugin.json` never declares `agents`).
- **Zero MCP servers** and **zero plugin hooks**.
- **Four portable skills** under `skills/<name>/SKILL.md`, each self-contained with relative links only.
- **Three zero-dependency Python 3.10+ scripts** invoked via relative paths inside their owning skills.

Client-specific discovery manifests (`.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `.agents/plugins/marketplace.json`) are generated solely from `plugin.json` via `scripts/gen_manifests.py`.

## Shipped Skills and Scripts

| Skill | Stage / Role | Bundled Scripts |
|---|---|---|
| `prototype-harness-setup` | PDD-only repo guardrails, workflow contract, workbench smoke, contamination gate, `archive/proto/*` deny rules | None |
| `prototype-plan` | Goals, Decision Questions, Stage 1 theme & design tokens, brownfield classification (A / B-Mockable / B-Legacy / C), uncertainty stage route | None |
| `gui-prototype` | Isolated `proto/<slug>` Stage 2 visual prototype (deterministic mocks, State Switcher, exhaustive State Matrix) and Stage 3 functional spike | `scripts/proto_worktree.py` |
| `prototype-handoff` | Chinese-wall reset: Spec Carrier detection, Three-Lifespan Contracts, anti-anchoring audit, `proto/<slug>` archival, fresh-session kickoff brief | `scripts/check_handoff.py`, `scripts/archive_proto.py` |

## Cross-Stage Contracts

1. **Uncertainty-driven stage routing**: routine copy/bugfix/CRUD skips prototypes; UI uncertainty starts at Stage 1 (theme/tokens) -> Stage 2 (visual prototype); cross-module logic uncertainty routes to Stage 3 (functional spike).
2. **Three-Lifespan Contracts**:
   - Persistent visual language & tokens (`DESIGN.md`, `tokens.json`)
   - Change-level implementation-free specs (`OpenSpec`, `Spec-Kit`, `SPEC.md`, or local handoff)
   - Heavy state-matrix captures (gitignored `.agents/handoff/<slug>/states/` or LFS)
3. **Chinese-wall clean-room reset**: `prototype-handoff` archives `proto/<slug>` as `archive/proto/<slug>`, verifies zero prototype code/path leakage via `check_handoff.py`, and starts production implementation in a fresh session forbidden from reading `archive/proto/*`.
