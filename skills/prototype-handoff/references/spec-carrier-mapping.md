# Spec Carrier Mapping and Asset Policy

Reference guide for Step 1 (Detect Spec Carrier & Asset Policy) and Step 2 (Compile Three-Lifespan Contracts) of `prototype-handoff`.

## 1. Carrier Detection Order

Inspect the repository root in strict priority order:

| Priority | Carrier | Detection Signals | Native Contract Directory & Required Files |
| --- | --- | --- | --- |
| 1 | `openspec` | `openspec/` directory AND `openspec/config.yaml` | `openspec/changes/<slug>/`: `proposal.md`, `design.md`, and `>= 1` `specs/<capability>/spec.md` |
| 2 | `speckit` | `.specify/` directory OR `specs/NNN-<name>/` | `specs/NNN-<name>/`: `spec.md`, `plan.md`, plus `research.md` when Stage 3 was used |
| 3 | `lightweight` | `.agents/knowledge/spec-workflow.md` OR repo-root `SPEC.md` | Repo root (or configured spec dir): `SPEC.md`, plus `PLAN.md` when Stage 3 was used |
| 4 | `local` | None of the above detected | `.agents/handoff/<slug>/`: `>= 1` contract `.md` file (e.g., `contract.md`, plus `feasibility.md` if Stage 3 used) |

## 2. Dimension-to-Carrier File Mapping

Map the 7 contract dimensions (`brief`, `tokens`, `states`, `interactions`, `feasibility-and-pitfalls`, `acceptance`, `delta`) cleanly into each carrier's native structure:

### OpenSpec (`openspec`)
1. Create the change directory using the `openspec` CLI per `openspec/config.yaml` (never invent an incompatible folder layout).
2. Populate files:
   - `proposal.md`: **Brief** (Goals, Non-Goals, resolved Decision Questions) and **Delta** (brownfield changes, files/modules affected, legacy coupling or migration queued).
   - `design.md`: **Tokens** pointer (reference to persistent `DESIGN.md` / tokens file), **States** matrix summary + pointer to state captures, **Interactions** (behavioral flows, edge cases, keyboard/focus rules), and **Feasibility & Pitfalls** (Stage 3 metrics, constraints, rejected alternatives).
   - `specs/<capability>/spec.md`: **Acceptance** (requirement statements and `Gherkin` / `Scenario:` verification criteria).
3. Run `openspec validate --all --strict` and resolve all validation errors before running `scripts/check_handoff.py`.

### Spec-Kit (`speckit`)
- `spec.md`: **Brief** (Goals, Non-Goals, resolved Decision Questions), **States**, **Interactions**, and **Acceptance**.
- `plan.md`: **Tokens** pointer (`DESIGN.md` / tokens file), **Delta** (brownfield integration/decoupling scope), and architectural constraints.
- `research.md` (required if Stage 3 was exercised): **Feasibility & Pitfalls** (empirical measurements, hardware/runtime bounds, rejected alternatives).

### Lightweight SPEC (`lightweight`)
- `SPEC.md`: **Brief**, **Tokens** pointer, **States**, **Interactions**, **Acceptance**, and **Delta**.
- `PLAN.md` (required if Stage 3 was exercised): **Feasibility & Pitfalls** and sequencing notes.

### Local Handoff (`local`)
- `.agents/handoff/<slug>/contract.md`: All 7 dimensions organized with clear `##` headings (`Brief`, `Decision Questions`, `Tokens`, `States Matrix`, `Interactions`, `Feasibility & Pitfalls`, `Acceptance`, `Delta`).

## 3. Visual Asset Policy & Three Artifact Lifespans

| Lifespan | Artifact | Storage Rule |
| --- | --- | --- |
| 1. Persistent | Design Tokens & `DESIGN.md` | Committed at repo design-system path (`.json`/`.jsonc` valid JSON after stripping `//` comments, or `.css` with `--token:` custom properties). |
| 2. Change-Level | Implementation-free Spec Contracts | Committed in the detected Spec Carrier path (or `.agents/handoff/<slug>/` for local handoff). |
| 3. Heavy Visuals | State-Matrix Captures | Check `.gitattributes` for `filter=lfs` on `*.png`/`*.webp`. If LFS-tracked, store in repo LFS design path; otherwise store in gitignored `.agents/handoff/<slug>/states/` (with `manifest.json` if headless native states were human-verified). |
