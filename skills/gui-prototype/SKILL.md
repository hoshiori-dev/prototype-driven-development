---
name: gui-prototype
description: >-
  Builds and exercises disposable GUI prototypes in isolated proto/<slug> worktrees or workbenches using the production UI stack: Stage 2 frontend-only visual prototypes with deterministic mock fixtures, an in-app State Switcher, and exhaustive state-matrix captures; and Stage 3 functional prototypes or technical spikes measuring real local logic and pitfalls. Not for repo harness setup, contract handoff, or clean-room production code.
license: Apache-2.0
compatibility: Requires git and Python 3.10+ (or uv) to run bundled scripts.
---

# GUI Prototype

Builds and exercises disposable GUI prototypes inside isolated `proto/<slug>` worktrees or workbenches using the repository's production UI stack—covering Stage 2 frontend-only visual prototypes and Stage 3 functional prototypes or technical spikes—to answer the plan's Decision Questions empirically before handoff.

## Rules on every step

- **Strict isolation (never merged to default branch)**: `proto/<slug>` is a dedicated, disposable prototype branch that MUST NEVER be merged or rebased into the repository's default branch (`main`/`master`), keeping default-branch commit history clean. Follow the ordered workspace selection in Step 1.
- **Script invocation**: Always run `scripts/proto_worktree.py --help` first before using [proto_worktree.py](scripts/proto_worktree.py), and always invoke it via the relative path `scripts/proto_worktree.py` with `--repo <absolute-repo-path>`.
- **Production UI stack, sanitized data**: Use the repository's real UI framework, styling system, and component primitives so visuals and interactions reflect reality, but use only deterministic, sanitized mock fixtures or local sandboxes—never real auth tokens, PII, secrets, or remote production databases.
- **Honest visual reporting**: Report only visual results observed from actual rendered screenshots or running preview sessions; if headless native constraints block rendering, declare `visually unverified` and provide a human verification checklist.
- **Stop-Polishing Gate**: Re-check the plan's Decision Questions after every round; stop immediately once all questions have empirical answers and the human approves the baseline.
- **Portable handoff boundary**: Never compile production specs, edit production `src/` outside the isolated prototype, or reference workflow tools by client-specific tool names or sibling plugin names.

## 1. Select Isolated Workspace

Select workspace isolation in strict priority order—never pick randomly:

1. **Default — Git Worktree (`../<repo>-proto-<slug>`, branch `proto/<slug>`)**:
   - Inspect `scripts/proto_worktree.py --help` first.
   - Check existing prototypes if needed:
     `scripts/proto_worktree.py list --repo <absolute-repo-path> --json`
   - Create or re-attach the worktree:
     `scripts/proto_worktree.py create --repo <absolute-repo-path> --slug <slug> --json`
   - Verify clean status and latest checkpoint anytime with:
     `scripts/proto_worktree.py status --repo <absolute-repo-path> --slug <slug> --json`
2. **Fallback 1 — In-Place `proto/<slug>` Branch (Single-Path Native Toolchains Only)**:
   - Use ONLY when the native build toolchain binds a single fixed directory path (for example, Xcode workspace/scheme bindings or desktop IDE path locks) that prevents a sibling worktree.
   - Verify the primary working tree is completely clean (`git status --porcelain` is empty), then switch to or create `proto/<slug>` in place.
3. **Fallback 2 — Non-Git Directory (`prototypes/<slug>/`)**:
   - Use ONLY when the target project is not a git repository (`proto_worktree.py` exits `2`). Place all disposable prototype files under `prototypes/<slug>/`.

If `.agents/knowledge/prototype-workflow.md` exists in the repo, read it to reuse the project's configured workbench run command and visual-feedback command.

**Optional Remote Showcase (`proto/<slug>` only):** Prototype branches stay local by default. When human demo or team review requires sharing, the human (or agent only upon explicit user request, and only after verifying all fixtures are sanitized) may push `proto/<slug>` (`git push -u origin proto/<slug>`) so reviewers can pull and preview it—never open a merge PR into the default branch.

## 2. Mode A — Stage 2 Visual Prototype

Use Mode A when the plan routes through Stage 2 (frontend-only visual and interaction validation). Read [state-matrix-and-feedback.md](references/state-matrix-and-feedback.md) when designing mock fixtures, the floating State Switcher, exhaustive State Matrix captures, or visual feedback checks.

1. **Apply Stage 1 Tokens**: Load the locked theme tokens (`DESIGN.md` / `tokens.json` / CSS variables) into the isolated workbench using the production UI stack.
2. **Wire Deterministic Sanitized Fixtures**: Build local, deterministic fixture data covering normal, edge, and failure payloads. Never use production credentials, real user PII, live cookies, or remote write endpoints.
3. **Embed Floating State Switcher**: Add a non-invasive floating corner pill or collapsible dev overlay (with zero layout impact on the target UI) that switches cleanly across the full **State Matrix**:
   - `default` (realistic nominal content)
   - `empty` (zero items, first-run empty state)
   - `loading` (skeletons, progress indicators, disabled actions)
   - `error` (validation, load/IPC failure, recovery CTA)
   - `overflow` (long unbroken strings, multi-line wrapping, 100+ list items)
   - `viewport` (minimum and maximum supported viewport dimensions)
   - `theme` (light and dark color modes, if both are supported)
4. **Exercise Honest Visual Feedback**:
   - Where a headless browser, dev server, or screenshot utility is available, render and capture every state in the matrix, inspect the captures directly, and fix clipping, contrast, or overflow defects.
   - On headless native desktop environments where automated GUI rendering is unavailable, explicitly mark the build `visually unverified`, emit a concrete human verification checklist covering every matrix state, viewport, and theme, and never claim visual alignment from code reading alone.
5. **Commit Visual Checkpoint**: After the human reviews and approves the Stage 2 visual baseline, commit inside the isolated `proto/<slug>` workspace with subject:
   `checkpoint: stage-2 visual baseline`

## 3. Mode B — Stage 3 Functional Prototype / Technical Spike

Use Mode B when the plan routes to Stage 3 (validating real local logic, persistence, IPC, performance, or SDK feasibility). Read [functional-spike-and-pitfalls.md](references/functional-spike-and-pitfalls.md) when wiring local runtime logic, measuring performance/memory, or writing the Pitfalls & Feasibility Log.

1. **Reuse Stage 2 Shell by Default**: Start from the approved Stage 2 UI shell unless a technical finding directly invalidates the layout or interaction model. If invalidated, document why and confirm with the user before restructuring.
2. **Wire Real Local Logic**: Connect real local algorithms, IPC bridges, local persistence (such as SQLite, IndexedDB, or local files), or local SDK calls. Keep external remote production services mocked or pointed at disposable local sandboxes.
3. **Measure Empirical Signals**: Run realistic stress workloads matching the plan's Decision Questions and record observed numbers (p50/p95 latency, FPS or frame time, peak memory/RSS, startup or payload cost) along with OS/runtime conditions.
4. **Write Structured Pitfalls & Feasibility Log**: Record a structured log in the prototype workspace (for example `.proto-notes/feasibility-and-pitfalls.md`) containing:
   - Verdict per Decision Question (`Feasible`, `Feasible with constraints`, or `Infeasible / Pivot`)
   - Empirical measurement table and workload parameters
   - Discovered technical pitfalls and hard constraints (implementation-neutral framing of *what* fails and *why*)
   - **Rejected alternatives** with the concrete reason each failed or was ruled out
5. **Commit Spike Checkpoint**: Commit inside `proto/<slug>` (e.g., `checkpoint: stage-3 spike verified`) once measurements and the log are complete.

## 4. Stop-Polishing Gate

After every iteration round, evaluate all **Decision Questions** from the prototype plan:

- If any Decision Question lacks an empirical answer (verified state capture, human checklist sign-off, or measured benchmark), run the smallest targeted round needed to answer it.
- As soon as every Decision Question has an empirical answer and the human approves the baseline, **stop immediately**—do not keep refactoring or polishing prototype code.
- Present a concise summary of each Decision Question answer, the `proto/<slug>` checkpoint SHA, state capture locations, and Pitfalls & Feasibility Log path, then hand off by role to the repository's prototype-to-spec handoff workflow.

## Gotchas

- **Editing on the main branch**: Always confirm `scripts/proto_worktree.py status --repo <abs> --slug <slug>` before writing files; working in the main checkout breaks isolation and blocks clean archiving.
- **Guessing visual quality without renders**: Inspecting JSX/CSS/SwiftUI source is not visual verification. When no display or screenshot capture is available, explicitly declare `visually unverified`.
- **Leaking real data into fixtures**: Brownfield snapshots or copied payloads often hide emails, tokens, or internal URLs. Sanitize all fixtures deterministically before committing checkpoints.
- **Over-polishing past Decision Questions**: Prototype code will be archived and discarded across the Chinese wall; time spent polishing unrequested abstractions is wasted.
- **Uncommitted work at handoff**: The handoff archive script refuses dirty worktrees. Always finish with a clean `checkpoint: ...` commit inside `proto/<slug>`.
