Read this when creating a branch, preparing commits, writing a pull request,
checking CI failures, syncing labels, or inspecting GitHub issue/PR conventions.

# GitHub Workflow

## Issues, Labels, and Intake

- Bug reports, feature requests, and planned tasks use `.github/ISSUE_TEMPLATE/{bug,feature,task}.yml`; blank issues are disabled and security reports route to private GitHub Security Advisories (`.github/ISSUE_TEMPLATE/config.yml`).
- Committed label taxonomy lives in `.github/labels.json`:
  - `type:bug`, `type:feature`, `type:task`, `type:harness-drift`
  - `area:core`, `area:harness`, `area:docs`
- `.github/workflows/labels.yml` syncs `.github/labels.json` on pushes to `main`. Agents may run `just labels` (dry-run) freely; `--apply` requires human approval.

## Branching & Pull Requests

- Default branch is `main`, protected by a GitHub Ruleset allowing **Squash merge only** and deleting head branches automatically after merge.
- All changes enter `main` through a branch and pull request (`feat/...`, `fix/...`, `chore/...`, `docs/...`), never by direct push to `main`.
- Draft PRs use `.github/pull_request_template.md`, a Conventional Commit title (`<= 72` chars, lowercase imperative subject, no trailing period), and must pass `just check`, `just publish-check`, and `just pr-check` before publishing or marking ready.
- Only the human maintainer runs `gh pr merge` (or approves an unblocked PR ready step when pre-authorised); for specification changes, archive the OpenSpec change (`just spec-archive`) only after review approval and before Squash merge.

## CI Diagnostics

- On PR/push workflow failure, summarize failed jobs with `just ci-log <run-id>` rather than streaming unbounded raw logs.

## Ownership

- `.github/CODEOWNERS` routes review requests to `@ryan-minato`. Check syntax validity with `gh api repos/hoshiori-dev/prototype-driven-development/codeowners/errors`.
