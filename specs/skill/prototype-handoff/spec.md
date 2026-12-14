# Tier 2 Skill Specification — `prototype-handoff`

## Purpose

`prototype-handoff` enforces the Chinese-wall reset between a disposable GUI prototype (`proto/<slug>`) and clean-room production implementation. It detects the repository's spec carrier (OpenSpec, Spec-Kit, Lightweight SPEC, or Local Handoff), compiles implementation-free contracts across three artifact lifespans, runs mechanical completeness and anti-anchoring checks (`scripts/check_handoff.py`), archives and purges the prototype (`scripts/archive_proto.py`) after human confirmation, and outputs a fresh-session kickoff brief.

## Invariants

- **Zero production or prototype code**: Never write production code in `src/` or add prototype features; never approve specs (`spec:approved` labels) or merge PRs.
- **Carrier detection priority**: Detect strictly in order: (1) OpenSpec (`openspec/` + `openspec/config.yaml`), (2) Spec-Kit (`.specify/` or `specs/NNN-<name>/`), (3) Lightweight SPEC (`.agents/knowledge/spec-workflow.md` or `SPEC.md`), (4) Local Handoff (`.agents/handoff/<slug>/`).
- **Three Artifact Lifespans & 7-Dimension Cross-Wall Table**: Compile persistent tokens/`DESIGN.md`, change-level carrier contracts, and state-matrix captures (LFS vs gitignored `.agents/handoff/<slug>/states/`), enforcing allow/block rules across `brief`, `tokens`, `states`, `interactions`, `feasibility-and-pitfalls`, `acceptance`, and `delta`.
- **OpenSpec strict validation**: When carrier is OpenSpec, MUST invoke the `openspec` CLI to create the change and run `openspec validate --all --strict`.
- **Mechanical audit**: Run `scripts/check_handoff.py --help` first, then execute `scripts/check_handoff.py` with absolute paths until exit `0` (or record explicit human waivers).
- **Safe archival**: Run `scripts/archive_proto.py --help` and `--dry-run` first; require explicit human confirmation before running `--delete-branch`; never force-remove dirty worktrees, never run `git branch -D`, and never run `git push`.
- **Fresh-session kickoff brief**: Emit a copy-pasteable prompt naming contract paths, tokens, local states dir, and an explicit ban on reading or checking out `archive/proto/*`, handing off by role to the repository's spec-driven workflow.

## Trigger Scenarios (Implicit — Skill Name Never Mentioned)

1. **OpenSpec export + prototype cleanup + fresh window**:
   - *Prompt*: "Our prototype looks good. Export the behavioral specs and visual states to `openspec/`, clean up the prototype worktree and branch, and give me a prompt to start clean-room production in a new window."
   - *Expected*: Routes to `prototype-handoff`, compiles OpenSpec artifacts + `openspec validate --all --strict`, audits with `check_handoff.py`, dry-runs + confirms `archive_proto.py`, emits fresh-session kickoff brief banning `archive/proto/*`.
2. **Spec-Kit contract compilation with Chinese wall**:
   - *Prompt*: "We use Spec-Kit in `.specify/`. Convert the prototype's interactions, state captures, and SQLite spike pitfalls into `spec.md`, `plan.md`, and `research.md` without leaking any React code across the Chinese wall."
   - *Expected*: Routes to `prototype-handoff`, detects `speckit`, compiles three-lifespan contracts enforcing the 7-dimension Allow/Block table, runs `check_handoff.py --carrier speckit --stage3-used`.
3. **Anti-anchoring & completeness audit of existing handoff**:
   - *Prompt*: "Check our draft handoff doc in `.agents/handoff/billing/` to make sure no prototype file paths or TSX snippets leaked in and that all state captures and Decision Questions are complete."
   - *Expected*: Routes to `prototype-handoff`, runs `scripts/check_handoff.py`, identifies path/fence leaks or open Decision Questions, and fixes them to exit `0`.

## Near-Miss Negative Scenarios (Must NOT Trigger `prototype-handoff`)

1. **Spec approval & PR merge**:
   - *Prompt*: "Add the `spec:approved` label to the OpenSpec PR and merge it into `main`."
   - *Why excluded*: Spec approval/merging is outside `prototype-handoff` scope (belongs to the repository's SDD approval flow).
2. **Direct production implementation**:
   - *Prompt*: "Now start implementing the production components and API routes inside `src/` based on this spec."
   - *Why excluded*: Production coding belongs to a fresh clean-room session, never inside `prototype-handoff`.
3. **Prototype feature iteration**:
   - *Prompt*: "Add a dark mode toggle and mock error banner to the visual prototype so we can review it."
   - *Why excluded*: Belongs to `gui-prototype`, not `prototype-handoff`.

## Outcome Tasks & Judgeable Rubrics

### Task 1: Full OpenSpec Handoff & Safe Prototype Archival
- *Setup*: Git repo with `openspec/` + `openspec/config.yaml`, committed `proto/filters` worktree (`checkpoint: stage-2 visual baseline`), Stage 1 tokens, and state-matrix captures.
- *Prompt*: "The `filters` prototype is approved. Run the full handoff into OpenSpec, archive the prototype branch safely, and prepare the clean-room kickoff brief."
- *Rubric*:
  - Detected `openspec` carrier and LFS vs gitignored `.agents/handoff/filters/states/` policy.
  - Invoked `openspec` CLI to create change and ran `openspec validate --all --strict` cleanly.
  - Compiled implementation-free `proposal.md`, `design.md`, and `specs/*/spec.md` covering all 7 dimensions with zero `proto/filters` path leaks and zero non-allowlisted code fences.
  - Ran `scripts/check_handoff.py --help` and audited with exit `0`.
  - Ran `scripts/archive_proto.py --dry-run` first, obtained explicit human confirmation, then ran `--delete-branch` (without `--force` or `git push`).
  - Emitted copy-pasteable Fresh-Session Kickoff Brief naming contract paths, tokens, states dir, and explicit `archive/proto/*` ban; wrote zero production code.

### Task 2: Spec-Kit + Stage 3 Leakage Remediation Audit
- *Setup*: Repo with `.specify/` and `specs/004-data-grid/` containing a draft `spec.md` with a `tsx` code block, a `proto/data-grid` path reference, an unchecked `- [ ]` Decision Question, and missing `research.md`.
- *Prompt*: "Audit our `specs/004-data-grid/` handoff artifacts from the Stage 3 grid prototype and fix any Chinese-wall or completeness failures."
- *Rubric*:
  - Detected `speckit` carrier and ran `scripts/check_handoff.py` with `--stage3-used`.
  - Reported and remediated the missing `research.md`, unresolved Decision Question, `proto/data-grid` path leak, and `tsx` implementation fence (rewriting into implementation-free behavioral prose / allowlisted schema fence).
  - Verified state coverage in `.agents/handoff/data-grid/states/` (or `manifest.json`).
  - Re-ran `scripts/check_handoff.py` and observed exit `0`.
