<div align="center">

<h1>Prototype-Driven Development</h1>

<p><strong>Isolated GUI prototyping in throwaway worktrees with clean-room spec handoff.</strong></p>

<img src="https://img.shields.io/badge/Agent_Plugins-v1.0.0-111827?style=flat-square" alt="" title="Agent Plugins v1.0.0">&nbsp;<img src="https://img.shields.io/badge/clients-Codex_%C2%B7_Antigravity_%C2%B7_Claude_Code-2563EB?style=flat-square" alt="" title="clients: Codex · Antigravity · Claude Code">&nbsp;<a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache--2.0-16A34A?style=flat-square" alt="" title="license: Apache-2.0"></a>

English · [简体中文](README.zh.md)

<a href="#installation">Installation</a> · <a href="#entry-points--scenarios">Entry Points &amp; Scenarios</a> · <a href="#why-prototypes-stay-isolated">Why Prototypes Stay Isolated</a> · <a href="#whats-included">What's Included</a>

</div>

---

`prototype-driven-development` is an Agent Plugins v1.0.0 plugin with four portable skills and three zero-dependency Python scripts.
It lets you test GUI layout directions and runtime feasibility in throwaway `proto/<slug>` Git worktrees using your project's real UI stack, without letting exploratory code reach `main`.

Once the prototype settles its Decision Questions, the plugin compiles implementation-free contracts across three artifact lifespans, audits them for prototype leakage, archives the worktree behind an `archive/proto/*` Chinese wall, and emits a clean-room kickoff prompt for a fresh production session.

## Installation

### Codex

Add the marketplace:

```text
codex plugin marketplace add hoshiori-dev/prototype-driven-development
```

Install the plugin:

```text
codex plugin add prototype-driven-development@prototype-driven-development
```

### Antigravity

```text
agy plugin install https://github.com/hoshiori-dev/prototype-driven-development
```

### Other Agent Plugins Clients

Build a release archive locally with `just dist` (or download `prototype-driven-development-<version>.zip` from a tagged release), unpack it, and point your client at the extracted directory containing `plugin.json` and `skills/`.

### Claude Code

```text
/plugin install prototype-driven-development --marketplace hoshiori-dev/prototype-driven-development
```

<details>
<summary>Claude Code before v2.1.275 (two-step marketplace install)</summary>

```text
/plugin marketplace add hoshiori-dev/prototype-driven-development
```

```text
/plugin install prototype-driven-development@prototype-driven-development
```

</details>

> [!NOTE]
> **Requirements**: `git` and Python 3.10+ (or `uv`) to run the three bundled scripts (`proto_worktree.py`, `check_handoff.py`, `archive_proto.py`).
> All scripts use the Python standard library only, with zero third-party packages.

## Entry Points & Scenarios

### Explicit Entry Points

Invoke any skill directly by name, or let your client route to it from context:

- `prototype-harness-setup` — run once per repository to add PDD workflow rules, an isolated workbench smoke entry, a production contamination gate, and `archive/proto/*` read-deny rules.
- `prototype-plan` — frame Goals, Non-Goals, and 2–5 falsifiable Decision Questions, lock Stage 1 visual tokens, classify greenfield vs. brownfield strategy, and pick the lightest stage route.
- `gui-prototype` — create an isolated `proto/<slug>` worktree and build a Stage 2 visual shell (sanitized fixtures, floating State Switcher, exhaustive State Matrix) or a Stage 3 functional spike.
- `prototype-handoff` — detect the repository's spec carrier, compile Three-Lifespan contracts, run `check_handoff.py`, archive `proto/<slug>`, and print the fresh-session kickoff brief.

### Typical Scenarios

| What you want to do | Prompt or skill | What the plugin does |
|---|---|---|
| Prepare a GUI repo for PDD | `Use prototype-harness-setup to audit and add PDD guardrails.` | Inspects stack and task runner read-only, then installs only the five PDD increments after approval. |
| Scope a new interface or redesign | `Use prototype-plan to frame Decision Questions and pick a stage route for the alert queue.` | Locks 2–5 testable questions, extracts or drafts Stage 1 tokens, and chooses Stage 2, Stage 3, or Skip. |
| Build and inspect UI states in isolation | `Use gui-prototype to build Stage 2 in proto/alert-queue.` | Opens a `proto/alert-queue` worktree, adds a State Switcher, and captures default, empty, loading, error, and overflow states. |
| Stress-test local performance or IPC | `Use gui-prototype in Stage 3 to benchmark 10k-row filtering.` | Measures p50/p95 latency, FPS, and peak memory, then logs verdicts and rejected options. |
| Hand off to clean-room production | `Use prototype-handoff to export contracts and archive proto/alert-queue.` | Audits anti-anchoring rules, archives the branch as `archive/proto/alert-queue`, and outputs a clean-room prompt. |

### When to Use vs. Skip

| Primary uncertainty | Route | Rationale |
|---|---|---|
| Routine copy edit, 4px spacing fix, minor bugfix, or standard CRUD form | **Skip prototype** -> production | Existing components and layout already answer the design; prototyping adds pure overhead. |
| Visual direction, layout hierarchy, or information density | **Stage 1 -> Stage 2 -> Handoff** | Lock tokens first, test edge states and viewport bounds visually, and skip Stage 3. |
| Runtime latency, IPC/SDK limits, or cross-panel state sync (visuals settled) | **Stage 3 only -> Handoff** | Skip Stage 1–2 visual exploration and measure real local behavior directly. |
| Both UI structure and runtime feasibility are unproven | **Stage 1 -> Stage 2 -> Stage 3 -> Handoff** | Validate the visual shell first, then reuse it for local benchmarks before handoff. |
| Legacy brownfield redesign with tangled host globals | **Stage 1 -> Stage 2 (`B-Legacy` workbench) [-> Stage 3] -> Handoff** | Isolate the redesign against sanitized snapshots and log decoupling work in `delta`. |

```mermaid
flowchart LR
  setup["Harness Setup"] --> plan["Plan & Stage Route"]
  plan -->|"Routine change"| skip["Skip to Production"]
  plan -->|"Visual risk"| s2["Stage 2: Visual Prototype"]
  plan -->|"Runtime risk"| s3["Stage 3: Functional Spike"]
  s2 -->|"Needs spike"| s3
  s2 -->|"Questions answered"| handoff["Chinese-Wall Handoff"]
  s3 --> handoff
  handoff -->|"Archive proto/*"| clean["Fresh Production Session"]
```

> [!TIP]
> Write falsifiable Decision Questions before touching code (for example, *"Can an operator filter 50 alerts at 1280px without horizontal scroll?"*).
> As soon as every question has an empirical answer, the Stop-Polishing Gate ends prototyping and moves straight to handoff.

## Why Prototypes Stay Isolated

**Route by uncertainty, not ceremony.**
Not every task needs a prototype.
`prototype-plan` routes routine CRUD and small styling fixes directly to production, reserving Stage 2 visual shells for layout risk and Stage 3 spikes for latency, persistence, or IPC risk.

**Keep `proto/<slug>` off `main`.**
`gui-prototype` defaults to a sibling Git worktree (`../<repo>-proto-<slug>`), falling back to an in-place branch only for single-path native toolchains or `prototypes/<slug>/` outside Git.
Prototypes build on your real UI primitives with sanitized, deterministic fixtures so visual checks reflect production rendering, while a repository contamination gate blocks production files from importing prototype paths.

**Cross the Chinese wall with specs, not prototype code.**
`prototype-handoff` translates visual baselines and benchmark findings across three artifact lifespans:
persistent tokens and `DESIGN.md`, change-level contracts in your repository's native spec carrier (`OpenSpec`, `Spec-Kit`, `SPEC.md`, or `.agents/handoff/`), and gitignored or LFS-tracked state captures.
`check_handoff.py` rejects `proto/*` path leaks and implementation code fences, `archive_proto.py` tags and deletes the worktree cleanly, and the fresh production session starts with an explicit ban on reading `archive/proto/*`.

## What's Included

| Skill | Invocation | Bundled scripts | Purpose |
|---|---|---|---|
| [`prototype-harness-setup`](skills/prototype-harness-setup/SKILL.md) | Explicit or intent-triggered | — | Installs only the five PDD repo guardrails after inspecting the stack and getting approval. |
| [`prototype-plan`](skills/prototype-plan/SKILL.md) | Explicit or intent-triggered | — | Frames Decision Questions, locks Stage 1 tokens, classifies brownfield strategy, and picks a stage route. |
| [`gui-prototype`](skills/gui-prototype/SKILL.md) | Explicit or intent-triggered | [`proto_worktree.py`](skills/gui-prototype/scripts/proto_worktree.py) | Manages `proto/<slug>` worktrees and runs Stage 2 visual shells or Stage 3 functional spikes. |
| [`prototype-handoff`](skills/prototype-handoff/SKILL.md) | Explicit or intent-triggered | [`check_handoff.py`](skills/prototype-handoff/scripts/check_handoff.py), [`archive_proto.py`](skills/prototype-handoff/scripts/archive_proto.py) | Compiles Three-Lifespan contracts, audits anti-anchoring rules, archives prototypes, and emits a clean-room brief. |

<details>
<summary>Development &amp; Contributing</summary>

`plugin.json` is the source of truth for plugin metadata; generated client manifests under `.claude-plugin/` and `.agents/plugins/` are updated via `just gen` and never edited by hand.
See [AGENTS.md](https://github.com/hoshiori-dev/prototype-driven-development/blob/main/AGENTS.md) for repository conventions, harness rules, and workflow policies.

Run the fast verification suite (manifest drift, internal skill markers, `ruff`, plugin validator, harness check, and unit tests):

```text
just check-fast
```

Run the full suite (fast checks plus deterministic release archives, archive link checks, and `betterleaks` secret scan):

```text
just check
```

</details>

## License

Apache-2.0 — see [LICENSE](LICENSE).
