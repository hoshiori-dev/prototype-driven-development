# Contract Anti-Anchoring and Chinese-Wall Rules

Reference guide for Step 2 (compiling implementation-free contracts) and Step 3 (auditing via `scripts/check_handoff.py`).

## 1. The 7-Dimension Cross-Wall Allow/Block Table

Every contract crossing from `proto/<slug>` to clean-room production MUST obey this boundary:

| Dimension | Allowed Across Wall (Implementation-Free) | Blocked Across Wall (Anchoring / Leakage) |
| --- | --- | --- |
| `brief` | Problem statement, Goals, Non-Goals, resolved Decision Questions with empirical verdicts | Prototype branch names (`proto/*`, `prototypes/*`, `archive/proto/*`), file paths inside prototype |
| `tokens` | Semantic color/spacing/typography/radius/motion tokens (JSON/JSONC/CSS custom properties) and `DESIGN.md` rules | Component-level CSS stylesheets, Tailwind class dumps, inline style props copied from prototype |
| `states` | Observable UI state names (`default`, `empty`, `loading`, `error`, overflow, min/max viewport, light/dark), state transitions, state captures | React/Vue/SwiftUI state hook names (`useState`, `useEffect`, `defineProps`, `createSignal`), internal store shapes |
| `interactions` | User triggers, observable feedback, latency expectations, focus/keyboard behavior, error recovery flows (`gherkin`, `mermaid`, prose) | Event handler code, DOM/widget tree structure, JSX/HTML/SwiftUI/Flutter markup (`Widget build`, `<div`, `<Button`) |
| `feasibility-and-pitfalls` | Empirical benchmarks (p50/p95 ms, FPS, RSS), platform constraints, required architectural guardrails, rejected alternatives + reasons | Prototype spike source files, copy-pasted helper functions, prototype module imports |
| `acceptance` | Testable behavioral requirements, boundary values, API/IPC payload schemas (`json`, `yaml`, `openapi`, `sql`, `gherkin`) | Prototype assertions tied to internal test IDs, component class names, or prototype-only fixtures |
| `delta` | Brownfield affected modules/surfaces, migration boundaries, legacy decoupling tasks queued for production | Direct diffs or patches lifted from `proto/<slug>` |

## 2. Anti-Anchoring Fence & Path Rules (Enforced by `check_handoff.py`)

`scripts/check_handoff.py` enforces two strict mechanical scans across all contract `.md` files:

1. **Path-Leak Hard Block (All Markdown lines)**:
   - Never mention `proto/<slug>`, `prototypes/<slug>`, or `archive/proto/<slug>` inside compiled contract documents.
   - Replace prototype references with implementation-neutral descriptions (e.g., "validated in the pre-spec spike" or state capture filenames in `.agents/handoff/<slug>/states/`).
2. **Implementation-Code Hard Block (Non-allowlisted fenced code blocks)**:
   - **Allowlisted fence languages** (safe for data/contract specs): `json`, `jsonc`, `yaml`, `yml`, `openapi`, `gherkin`, `mermaid`, `text`, `txt`, `plain`, `csv`, `sql`, `http`, `graphql`, `markdown`, `md`.
   - **Blocked languages and untagged fences**: Fences tagged `tsx`, `jsx`, `ts`, `js`, `vue`, `svelte`, `dart`, `swift`, `kotlin`, `html`, `css`, `python`—or untagged ``` blocks—MUST NOT contain `import ... from '...'`, `export [default] function|const|class`, `class X extends Y`, `Widget build(`, JSX/HTML tags (`<div>`, `<Button>`), or framework hooks (`useState(`, `useEffect(`, `useMemo(`, `useCallback(`, `useRef(`, `defineProps(`, `defineEmits(`, `createSignal(`).

## 3. Rewriting Examples (Prototype -> Clean-Room Contract)

- **Blocked (Anchoring)**:
  > In `proto/settings-v2`, `SettingsPanel.tsx` uses `const [items, setItems] = useState([])` inside `<div className="flex gap-4">` and calls `db.exec()` synchronously.
- **Allowed (Implementation-Free)**:
  > **Interactions & Pitfalls**: Filtering the list synchronously on the UI thread stalls rendering (`p95 = 68 ms` at 10,000 rows); production must run filtering off the UI thread and maintain `< 16.6 ms` frame time. Token spacing follows `space.md` (`16px`).

## 4. Fresh-Session Kickoff Brief Template

Emit a clean, copy-pasteable prompt at Step 5:

```markdown
Start a fresh clean-room production session for `<slug>`.

Read ONLY these approved handoff inputs:
- Spec Carrier Contract: `<contract-dir-path>`
- Design System & Tokens: `<tokens-path>` (and `DESIGN.md` if present)
- Verified Visual State Matrix: `<states-dir-path>`

Strict Chinese-Wall Constraint:
- Do NOT inspect, grep, read, or check out `archive/proto/*` or any archived prototype artifacts.
- Implement production code from the behavioral contracts, tokens, pitfalls, and acceptance criteria above using the repository's spec-driven approval and clean-room implementation workflow.
```
