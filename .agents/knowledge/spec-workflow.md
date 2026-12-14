Read this when updating OpenSpec specifications or active changes, changing shipped skill behavior or script CLI contracts, running `just spec-check` or `just spec-status`, or preparing a change for review and archival.

# Specification Workflow

Specs here are the living description of the plugin's shipped behavior across multi-year releases.
Tool: **OpenSpec** (`openspec` CLI, `schema: spec-driven` configured in `openspec/config.yaml`), chosen over standalone `SPEC.md`/`PLAN.md` files for structured delta tracking and strict validation.

## Where specs live

- **Living specs**: `openspec/specs/skill/` (global invariants in `openspec/specs/skill/spec.md`, plus one `openspec/specs/skill/<skill>/spec.md` per shipped skill under `skills/`).
- **Changes in progress**: `openspec/changes/<change-id>/` (`proposal.md`, `design.md`, `specs/`, `tasks.md`).
- **Archived changes**: `openspec/changes/archive/YYYY-MM-DD-<change-id>/`.

Behaviour lives in the specs; this file, `AGENTS.md`, issues, and pull request bodies link to them and never restate them.

## What every change spec answers

1. How done is judged: testable OpenSpec `#### Scenario:` cases using `- **WHEN**` / `- **THEN**` and local `just check`, including no `checkpoint:` draft commits remaining.
2. What is not done: explicit Non-Goals in `proposal.md`.
3. What is delivered: pull request summary, verification outputs, and any pending decisions waiting on the maintainer.
4. Which irreversible actions are pre-authorised for the change: explicit branch pushes, PR updates, or archive authorisation.

Rules on spec text and verification:
- Every requirement has at least one externally observable scenario, plus edge/failure coverage.
- Describe observable behavior and CLI contracts, never the code diff.
- Run the checks and behavioral evals rather than trusting diff inspection alone.

## Mutability & Approval

- **Agreed before implementation**: `proposal.md` and `specs/` (the human maintainer reviews and agrees before production task execution begins; changes altering shipped skill contracts start with an OpenSpec change or agreed plan).
- **Agent-adjustable with reporting**: `design.md` (if implementation uncovers a stronger design, update `design.md` and report the change clearly in the task output).
- **Agent-owned**: `tasks.md` (updated cleanly as tasks complete).
- **Ready-Before-Archive workflow**:
  1. When the change is complete and `just check` passes, run `just publish-check`, `just pr-check`, and the clean-context review in `.agents/knowledge/review.md`.
  2. Push the branch and mark the PR ready **while keeping the OpenSpec change unarchived** under `openspec/changes/<id>/`. On a draft PR or a ready PR with active unarchived changes, the gate reports `checks / awaiting-archive` (green, zero red failure) and intentionally withholds `checks / spec-archived` until the PR is ready and archived.
  3. Once the human maintainer reviews and explicitly authorises archival, run `just spec-archive <id>` on the PR branch, commit the archive, push, wait for `checks / spec-archived` and `checks / gate`, and leave Squash merge to the human maintainer.

No automated job approves or archives a change; the human maintainer controls both.

## Changes that carry no spec

Maintenance changes limited to repository harness files, CI workflows, knowledge docs, tests, or internal tooling carry no OpenSpec change (`None` in PR `## Related work`). `just harness-check` verifies the repository harness invariants on every run.

## Checks while working

- After every small edit: `just check-fast` (or `just test-file <path>` for one test file).
- Before marking a task ready: `just check` and `just spec-check`.
- Before archiving: verify `git status` is clean outside the target change and confirm human authorisation before calling `just spec-archive <id>`.

## Handoff notes

Session scratch notes and prototype state-matrix captures stay outside git in temporary directories or gitignored `.agents/handoff/` paths so logs, environment details, or raw tokens never enter version control.
