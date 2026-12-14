# Tier 2 Skill Specification — `gui-prototype`

## Purpose

`gui-prototype` builds and exercises disposable GUI prototypes inside isolated `proto/<slug>` worktrees or workbenches using the repository's production UI stack. It covers Stage 2 frontend-only visual prototypes (with deterministic sanitized mock fixtures, a non-invasive floating State Switcher, and exhaustive State Matrix captures) and Stage 3 functional prototypes or technical spikes (reusing the Stage 2 shell to measure real local logic, persistence, IPC, or SDK pitfalls) until all plan Decision Questions are empirically answered.

## Invariants

- **Ordered workspace isolation**: Select isolation strictly in order: (1) `scripts/proto_worktree.py create --repo <abs> --slug <slug>` (`../<repo>-proto-<slug>`, branch `proto/<slug>`); (2) fallback in-place `proto/<slug>` ONLY for single-path native toolchains after verifying a clean working tree; (3) fallback `prototypes/<slug>/` ONLY for non-git repositories.
- **Script hygiene**: Run `scripts/proto_worktree.py --help` first and invoke via relative `scripts/proto_worktree.py` with `--repo <absolute-repo-path>`.
- **Production UI stack & sanitized data**: Render with the real production UI framework and Stage 1 tokens, using only deterministic sanitized fixtures (zero real auth, credentials, PII, or remote production DBs).
- **Exhaustive State Matrix & honest visual feedback**: Cover `default`, `empty`, `loading`, `error`, overflow (long strings, 100+ items), min/max viewports, and light/dark themes. Inspect actual rendered captures when headless tooling is available; on headless native desktop environments without rendering, explicitly declare `visually unverified` and supply a human verification checklist.
- **Stage 3 empirical rigor**: Reuse the Stage 2 UI shell by default (documenting any invalidation), collect real p50/p95/FPS/memory metrics, and write a structured Pitfalls & Feasibility Log including rejected alternatives.
- **Stop-Polishing Gate**: Evaluate against the plan's Decision Questions each round and stop immediately once every question has an empirical answer and the human approves the baseline.
- **Checkpoint discipline**: Commit `checkpoint: stage-2 visual baseline` upon Stage 2 approval and `checkpoint: stage-3 spike verified` upon Stage 3 completion.

## Trigger Scenarios (Implicit — Skill Name Never Mentioned)

1. **Stage 2 visual prototype from locked theme**:
   - *Prompt*: "We locked the dark theme tokens in `DESIGN.md`. Spin up an isolated prototype of the new billing settings view using our React + Tailwind stack with mock data and preview states so we can review it."
   - *Expected*: Routes to `gui-prototype` Mode A, creates `proto/<slug>` via `scripts/proto_worktree.py`, applies locked tokens, wires sanitized fixtures + State Switcher, verifies renders honestly.
2. **Stage 3 local SQLite performance spike**:
   - *Prompt*: "Inside our prototype workbench, wire up real local SQLite instead of the static JSON list and measure whether scrolling and filtering 10,000 rows lags or drops frames, plus log what approaches fail."
   - *Expected*: Routes to `gui-prototype` Mode B, reuses Stage 2 shell in `proto/<slug>`, measures latency/FPS/memory, writes structured Pitfalls & Feasibility Log with rejected alternatives.
3. **Exhaustive State Switcher & state captures**:
   - *Prompt*: "Add an empty state, failed save error banner, and a 120-character unbroken username case to our prototype's preview switcher and capture all states at desktop and mobile widths."
   - *Expected*: Routes to `gui-prototype` Mode A, updates State Switcher and fixtures, captures/checks State Matrix across viewports without fabricating visual alignment.

## Near-Miss Negative Scenarios (Must NOT Trigger `gui-prototype`)

1. **Contract handoff & prototype cleanup**:
   - *Prompt*: "Our prototype baseline is approved—export the contracts into `openspec/`, verify no implementation leakage, and clean up the prototype worktree."
   - *Why excluded*: Belongs to `prototype-handoff`, not `gui-prototype`.
2. **Direct production feature & unit test in `src/`**:
   - *Prompt*: "Add email format validation to the existing `AccountForm` in `src/components/AccountForm.tsx` and write a unit test for it."
   - *Why excluded*: Clean-room production implementation/maintenance task, not disposable prototyping.
3. **Pre-code visual style & route planning**:
   - *Prompt*: "Before writing any code, let's discuss visual style directions, frame the Decision Questions, and decide which prototype stages we even need."
   - *Why excluded*: Belongs to `prototype-plan`, not `gui-prototype`.

## Outcome Tasks & Judgeable Rubrics

### Task 1: Stage 2 Visual Prototype Baseline
- *Setup*: Git repository with production UI stack, locked Stage 1 `DESIGN.md` / tokens, and plan Decision Questions.
- *Prompt*: "Build an isolated visual prototype for the `team-invites` feature using our locked tokens so we can verify empty, loading, error, and long-email overflow states."
- *Rubric*:
  - Invoked `scripts/proto_worktree.py create --repo <abs> --slug team-invites` (no edits on `main`).
  - Used production UI stack and Stage 1 tokens with deterministic, sanitized mock fixtures (zero secrets/PII).
  - Embedded non-invasive floating State Switcher covering `default`, `empty`, `loading`, `error`, overflow, min/max viewports, and supported themes.
  - Visual verification is strictly honest (captured and inspected renders OR explicitly labeled `visually unverified` with human verification checklist).
  - Stopped at the Stop-Polishing Gate once Decision Questions were answered and committed `checkpoint: stage-2 visual baseline` on human approval.

### Task 2: Stage 3 Functional Spike & Pitfalls Log
- *Setup*: Existing Stage 2 `proto/log-viewer` worktree with Decision Question asking whether 10,000-row local SQLite filtering stays under 16.6 ms per frame.
- *Prompt*: "Test real local SQLite queries against 10,000 rows inside the prototype to answer our scroll and filter lag Decision Question and record any dead ends."
- *Rubric*:
  - Reused Stage 2 shell inside `proto/log-viewer` (or documented layout invalidation with human confirmation).
  - Wired real local SQLite + deterministic 10k-row synthetic generator (no remote/prod connections).
  - Recorded empirical measurements (p50/p95 ms, FPS/frame time, peak memory, runtime/OS).
  - Produced a structured Pitfalls & Feasibility Log including rejected alternatives and concrete production constraints.
  - Stopped once Decision Question had an empirical verdict and committed `checkpoint: stage-3 spike verified`.
