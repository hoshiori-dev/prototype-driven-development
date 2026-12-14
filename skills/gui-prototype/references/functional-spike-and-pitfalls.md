# Functional Spike and Pitfalls Log

Reference guide for Mode B (Stage 3 Functional Prototype / Technical Spike): reusing the Stage 2 UI shell, wiring real local logic, collecting empirical benchmarks, and recording rejected alternatives.

## 1. Reusing the Stage 2 Shell

- **Default rule**: Branch or continue directly from the approved Stage 2 checkpoint (`checkpoint: stage-2 visual baseline`) inside `proto/<slug>` so functional wiring is tested against real layout constraints.
- **When invalidation occurs**: Only alter the Stage 2 shell if a technical discovery makes the design unviable (for example, a 10,000-row list requires fixed-height virtualization rather than variable auto-sized cards, or drag-and-drop requires an alternative hit-testing container). Document the invalidation clearly in the Pitfalls & Feasibility Log and confirm the change with the user.

## 2. Wiring Real Local Logic Safely

- **Local-only runtime targets**: Wire real local persistence (SQLite, IndexedDB, local filesystem), local IPC/FFI channels, worker threads, or local SDK mocks.
- **Isolation guardrails**:
  - Never point spike code at production databases, live billing/auth endpoints, or real user directories.
  - Seed large stress datasets (e.g., 10,000 synthetic rows or 50 MB local fixtures) deterministically via a local generator script inside `proto/<slug>`.
  - Keep spike code strictly disposable—optimize for fast, honest measurement of Decision Questions rather than production code architecture.

## 3. Empirical Measurement Protocol

Measure what each Decision Question asks to falsify:

1. **Define the workload**: Record exact dataset size, operation type (initial load, filter keystroke, scroll sweep, drag reorder, cold vs. warm cache), and hardware/OS/runtime version.
2. **Collect repeated samples**: Measure at least 5–10 iterations (or a continuous 5-second scroll/interaction window) and report **p50**, **p95**, and **worst-case** values rather than a single lucky run.
3. **Key metrics to capture when applicable**:
   - **Latency**: UI-thread block time, query/IPC round-trip ms, debounce-to-paint ms
   - **Frame pacing**: Average FPS, dropped frames (`> 16.6 ms` at 60 Hz), longest single main-thread stall
   - **Memory**: Idle RSS / JS heap vs. peak RSS / heap under stress workload, leak check after closing/reopening views

## 4. Structured Pitfalls & Feasibility Log Template

Store the log in the prototype workspace (e.g., `.proto-notes/feasibility-and-pitfalls.md`) using this structure, keeping descriptions implementation-neutral enough to transfer cleanly across the Chinese wall during handoff:

```markdown
# Feasibility & Pitfalls Log — <feature-slug>

## Environment & Workload
- Runtime / OS / Hardware: <details>
- Workload: <e.g., 10,000 synthetic rows, cold + warm runs>

## Decision Question Verdicts
- **DQ-1**: <Question> -> **Verdict**: Feasible | Feasible with constraints | Infeasible / Pivot
  - Evidence: <p50 / p95 / FPS / memory numbers>

## Measurements
| Operation | Target Budget | Measured p50 | Measured p95 | Peak Memory | Notes |
| --- | --- | --- | --- | --- | --- |
| ... | ... | ... | ... | ... | ... |

## Discovered Pitfalls & Production Constraints
- **Constraint**: <Behavioral/technical constraint, e.g., synchronous main-thread decoding exceeds 16 ms above 1,500 items>
  - **Impact**: <What breaks or degrades>
  - **Required Production Guardrail**: <e.g., offload parsing to background worker and paginate/virtualize visible window>

## Rejected Alternatives
- **Alternative**: <Approach evaluated or prototyped>
  - **Why Rejected**: <Empirical measurement or platform limitation observed>
```

## 5. Stop-Polishing & Checkpoint

Once every Stage 3 Decision Question has an empirical verdict and all rejected alternatives are logged:

1. Stop refining the spike implementation immediately.
2. Commit the spike code and `.proto-notes/feasibility-and-pitfalls.md` in `proto/<slug>` (e.g., `checkpoint: stage-3 spike verified`).
3. Present the summary and proceed to human approval before handoff.
