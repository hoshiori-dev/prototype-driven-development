---
name: prototype-handoff
description: >-
  Enforces the Chinese-wall reset from GUI prototype to clean-room production: detects the repo's spec carrier (OpenSpec, Spec-Kit, Lightweight SPEC, or local handoff), compiles implementation-free contracts across three artifact lifespans, runs anti-anchoring and completeness checks, archives proto/<slug>, and outputs a fresh-session kickoff brief. Not for writing prototype or production code, or approving/merging specs.
license: Apache-2.0
compatibility: Requires git and Python 3.10+ (or uv) to run bundled scripts.
---

# Prototype Handoff

Enforces the Chinese-wall reset from a disposable GUI prototype (`proto/<slug>`) to clean-room production implementation by detecting the repository's spec carrier, compiling implementation-free behavioral contracts across three artifact lifespans, auditing for completeness and anti-anchoring leakage, archiving the prototype branch and worktree, and emitting a fresh-session kickoff brief.

## Rules on every step

- **Zero production or prototype code**: Never write production code in `src/` (or equivalent), never add prototype features, and never approve or merge specs (such as adding approval labels or merging pull requests).
- **Script invocation**: Always run `scripts/check_handoff.py --help` and `scripts/archive_proto.py --help` first before using [check_handoff.py](scripts/check_handoff.py) or [archive_proto.py](scripts/archive_proto.py), and always invoke them via relative `scripts/<name>.py` with resolved absolute target paths (`--repo`, `--contract-dir`, `--tokens`, `--states-dir`).
- **Chinese Wall enforcement**: Contracts may describe visual tokens, observable states, interactions, empirical pitfalls, acceptance criteria, and brownfield deltas—never prototype file paths (`proto/<slug>`, `prototypes/<slug>`, `archive/proto/*`), framework code snippets, or component trees.
- **No unconfirmed deletion or push**: Always run `scripts/archive_proto.py` with `--dry-run` first, wait for explicit human confirmation before running `--delete-branch`, never force-remove dirty worktrees, and never run `git push`.
- **Portable handoff**: Refer to downstream spec approval and clean-room implementation workflows strictly by role (for example, "the repository's spec-driven approval and implementation workflow"), never by sibling plugin names or client-specific tool names.

## 1. Detect Spec Carrier & Asset Policy

Read [spec-carrier-mapping.md](references/spec-carrier-mapping.md) when mapping the detected spec carrier to exact file paths and asset storage locations.

1. **Detect Spec Carrier** in priority order:
   - **OpenSpec**: `openspec/` directory and `openspec/config.yaml` exist.
   - **Spec-Kit**: `.specify/` directory or `specs/NNN-<name>/` layout exists.
   - **Lightweight SPEC**: `.agents/knowledge/spec-workflow.md` or repository-root `SPEC.md` exists.
   - **Local Handoff**: Fallback when none of the above exist; target `.agents/handoff/<slug>/`.
2. **Detect Visual Asset Policy**:
   - Check `.gitattributes` for Git LFS tracking on images (`*.png`, `*.webp`, `*.jpg`).
   - If LFS is enabled for images, store verified state-matrix captures in the repo's LFS-tracked handoff/design asset directory.
   - Otherwise, store heavy state-matrix captures in the main repository checkout's gitignored `.agents/handoff/<slug>/states/` (outside the disposable `proto/<slug>` worktree) so raw screenshots never bloat regular git history and survive worktree archival.

## 2. Compile Three-Lifespan Contracts

Read [contract-anti-anchoring.md](references/contract-anti-anchoring.md) when translating prototype findings across the Chinese wall, checking the 7-dimension allow/block rules, and sanitizing code fences.

Compile artifacts across the **Three Artifact Lifespans**:

1. **Lifespan 1 — Persistent Design Tokens / `DESIGN.md`**: Write or update the repository's persistent visual token file (`.json`/`.jsonc` or `.css` custom properties) and `DESIGN.md` with the locked Stage 1 visual system.
2. **Lifespan 2 — Change-Level Contracts in Native Spec Carrier**:
   - **OpenSpec**: MUST invoke the `openspec` CLI to create the change under `openspec/changes/<slug>/` (`proposal.md`, `design.md`, and `specs/<capability>/spec.md`), populate all required sections, and run `openspec validate --all --strict` to verify strict schema compliance.
   - **Spec-Kit**: Populate `spec.md`, `plan.md`, and (if Stage 3 was exercised) `research.md` inside `specs/NNN-<name>/`.
   - **Lightweight SPEC**: Populate `SPEC.md` and (if Stage 3 was exercised) `PLAN.md`.
   - **Local Handoff**: Populate implementation-free contract markdown under `.agents/handoff/<slug>/`.
3. **Lifespan 3 — Heavy State-Matrix Captures**: Ensure `.agents/handoff/<slug>/states/` (or LFS path) holds verified captures for `default`, `empty`, `loading`, `error`, overflow, viewport, and theme cells—or a `manifest.json` recording human-verified states when native headless rendering was unavailable.

Enforce the **7-Dimension Cross-Wall Allow/Block Table** across all compiled contracts:
- `brief`, `tokens`, `states`, `interactions`, `feasibility-and-pitfalls`, `acceptance`, `delta`.
- Every Decision Question from the plan must be resolved (zero unchecked `- [ ]`, `TBD`, `TODO`, or `[OPEN]` markers).

## 3. Audit via check_handoff.py

Run `scripts/check_handoff.py --help` first, then run the read-only completeness and anti-anchoring audit:

`scripts/check_handoff.py --repo <abs-repo> --contract-dir <abs-contract-dir> [--carrier openspec|speckit|lightweight|local] [--stage3-used] [--tokens <abs-tokens>] [--states-dir <abs-states-dir>] --json`

- If the script exits non-zero, resolve every reported path/line/rule finding (missing carrier files, unresolved Decision Questions, missing state captures, `proto/*` path leaks, or implementation code inside non-allowlisted fences) and re-run until `check_handoff.py` exits `0`.
- If a check cannot be satisfied mechanically (for example, a platform-specific visual exception), record an explicit human waiver with rationale in the handoff record only after human approval.

## 4. Archive & Purge Prototype

Only proceed after the human explicitly confirms that the contracts are complete and the disposable prototype may be archived:

1. Run `scripts/archive_proto.py --help` first.
2. Execute a dry run and present the exact plan (`tag`, `sha`, `worktree_to_remove`, `branch_to_delete`, `main_repo_clean`):
   `scripts/archive_proto.py --repo <abs-repo> --slug <slug> --delete-branch --dry-run --json`
3. If the worktree is dirty or still holds gitignored handoff captures under `.agents/handoff/`, stop and ask the user to commit a checkpoint in the prototype worktree and relocate those ignored captures to the main repository checkout first—never force-remove dirty worktrees.
4. Once the human explicitly confirms the dry-run summary, run:
   `scripts/archive_proto.py --repo <abs-repo> --slug <slug> --delete-branch --json`
   (For non-git `prototypes/<slug>/` fallback projects, confirm manual removal or archival with the user rather than forcing deletion.)
5. Never merge `proto/<slug>` into the default branch (`main`/`master`), and never run `git push`, `git worktree remove --force`, or `git branch -D`. `archive/proto/<slug>` stays local by default; if `proto/<slug>` was previously pushed to a remote for demo or review, remind the human to delete that remote preview branch (`git push origin --delete proto/<slug>`) after archival.

## 5. Emit Fresh-Session Kickoff Brief & Role Handoff

End the handoff by printing a single copy-pasteable **Fresh-Session Kickoff Brief** for a brand-new clean-room session, explicitly stating:

- **Spec Carrier Contract Paths**: exact paths to `openspec/changes/<slug>/...`, `specs/NNN-<name>/...`, `SPEC.md`, or `.agents/handoff/<slug>/...`
- **Persistent Tokens & Design System Path**: path to `tokens` file / `DESIGN.md`
- **Local State Captures Directory**: path to `.agents/handoff/<slug>/states/` (or LFS asset directory)
- **Chinese-Wall Rule**: explicit ban forbidding the fresh session from reading, inspecting, grepping, or checking out `archive/proto/*` or any archived prototype artifacts
- **Next Role Step**: instruct the user to open a fresh session and invoke the repository's spec-driven approval and clean-room production implementation workflow against the compiled contract

Write ZERO production code in this session.

## Gotchas

- **Using implementation fences in contract docs**: Fences tagged `tsx`, `jsx`, `ts`, `js`, `vue`, `svelte`, `html`, `css`, `python`, or untagged fences with imports/components fail `check_handoff.py`. Use `json`, `yaml`, `openapi`, `gherkin`, `mermaid`, or `text`.
- **Forgetting `openspec validate --all --strict`**: OpenSpec repositories reject malformed deltas or missing `proposal.md` / `design.md` / `specs/*/spec.md` during downstream approval.
- **Unresolved Decision Questions**: Leaving `- [ ]`, `TBD`, `TODO`, or `[OPEN]` inside the Decision Questions section fails completeness checks.
- **Archiving before human confirmation or with dirty worktree**: `archive_proto.py` intentionally exits `1` on dirty worktrees; always verify `--dry-run` and obtain explicit human confirmation first.
- **Writing production code in the prototype/handoff context**: Continuing directly into `src/` implementation defeats the Chinese-wall reset by carrying prototype anchoring bias into production.
