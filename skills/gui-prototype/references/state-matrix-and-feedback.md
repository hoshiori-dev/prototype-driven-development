# State Matrix and Honest Visual Feedback

Reference guide for Mode A (Stage 2 Visual Prototype): deterministic mock fixtures, floating State Switcher design, exhaustive State Matrix captures, and honest visual verification.

## 1. Deterministic Sanitized Mock Fixtures

- **Zero live secrets or PII**: Never copy `.env` credentials, OAuth tokens, session cookies, real customer emails/names, or remote production database URLs into prototype fixtures.
- **Deterministic seeds**: Use fixed JSON/TypeScript/local fixture objects with stable IDs, predictable timestamps, and reproducible sort order so screenshot diffs and repeated state checks produce identical output.
- **Brownfield sanitized snapshots**: When prototyping against an existing feature, capture schema-representative shapes with synthetic values (e.g., `user-001`, `Alex Rivera`, `example.invalid`) rather than raw exported records.

## 2. Non-Invasive Floating State Switcher

The State Switcher lets reviewers and automated capture tools inspect every UI state without modifying source code or triggering real network/IPC errors:

- **Placement**: Fixed floating corner pill or collapsible bottom-right/top-right drawer (`z-index` above app overlays, minimal footprint, collapsible to a single compact badge so it never obscures target UI during capture).
- **Deterministic state driving**: Support both interactive click selection and URL query/hash or dev-store overrides (e.g., `?protoState=error&protoTheme=dark`) so automated scripts can snapshot each state cleanly.
- **Zero layout interference**: Mount the switcher in a portal/root wrapper outside the main app shell's flex/grid container so toggling it never shifts layout geometry.

## 3. Exhaustive State Matrix

Every Stage 2 prototype must cover and verify all applicable dimensions below:

| State / Dimension | What to Fixture & Verify |
| --- | --- |
| `default` | Realistic populated dataset matching typical production density. |
| `empty` | Zero items, first-run onboarding state, clear primary empty-state action. |
| `loading` | Initial load skeleton/spinner, incremental refresh indicator, disabled/pending submit controls. |
| `error` | Inline field validation error, failed fetch/IPC banner, retry/dismiss affordance. |
| `overflow` | Long unbroken strings (`aaaaaaaaaaaaaaaaaaaa...`), multi-line titles, 100+ list rows, nested scroll containers. |
| `viewport` | Minimum supported viewport (e.g., `375x667` mobile or min desktop window) and maximum supported viewport (e.g., `1440x900`+ wide desktop). |
| `theme` | Both light and dark themes (when supported by Stage 1 tokens), checking surface contrast and focus rings. |

## 4. Honest Visual Feedback Protocol

### When automated rendering is available (Web / Electron / Headless Browser)

1. Boot the isolated workbench dev server from `proto/<slug>` (using the command in `.agents/knowledge/prototype-workflow.md` if present).
2. Drive each State Matrix cell (`default`, `empty`, `loading`, `error`, `overflow`, min/max `viewport`, `theme`) and save screenshots under the main repository checkout's local staging directory (e.g., `<main-repo>/.agents/handoff/<slug>/states/<state>.png`), outside the disposable `proto/<slug>` worktree so worktree archival never deletes gitignored captures.
3. Inspect the actual rendered images for:
   - Text truncation, clipping, or overlapping elements
   - Horizontal scrollbars at minimum supported viewport
   - Contrast legibility in both light and dark modes
   - Sticky headers, scroll traps, or z-index collisions
4. Fix defects and re-capture until every matrix cell is clean.

### When automated rendering is unavailable (Headless Native Desktop)

Native toolkits (e.g., macOS AppKit/SwiftUI, Windows WinUI/WPF, Linux GTK/Qt without an active display server or screenshot harness) cannot be visually verified in a headless environment:

1. **Explicitly declare `visually unverified`** in your round report and checkpoint notes. Never claim layout, spacing, or alignment is verified based on code inspection.
2. **Emit a Human Verification Checklist** enumerating:
   - Exact build/run command inside `proto/<slug>`
   - Each state in the State Switcher (`default`, `empty`, `loading`, `error`, `overflow`)
   - Minimum and maximum window sizes to resize and check
   - Light and dark appearance toggles
   - Specific visual risk areas (e.g., sidebar collapse, table horizontal overflow, modal focus ring)
3. Record human sign-off in a local `manifest.json` (or handoff checklist) before committing `checkpoint: stage-2 visual baseline`.
