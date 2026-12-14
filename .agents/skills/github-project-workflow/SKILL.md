---
name: github-project-workflow
description: >-
  Guides branching, checkpoint squashing, pre-publication checks, pull request
  authoring, and CI failure triage for prototype-driven-development on GitHub.
  Internal repository skill only.
metadata:
  internal: "true"
---

# GitHub Project Workflow

Follow `.agents/knowledge/authority.md` and `.agents/knowledge/github-workflow.md`.

## Preparing Work for a Pull Request

1. Branch from up-to-date `main`; record the starting SHA before making checkpoints.
2. During iteration, capture intermediate snapshots with `just checkpoint "<summary>"`; never use `git stash`.
3. Before pushing, squash local draft commits into clean Conventional Commits with `just squash-task <start> "<type>(<scope>): <subject>"`.
4. Run full local verification (`just check`).
5. Assemble the PR title, body (from `.github/pull_request_template.md`), commit list, and diff into a temporary directory outside the repository, then run both `just publish-check` and `just pr-check`, followed by an independent clean-context publish review.
6. Push only the current task branch via `just push-one` (never push `main`) once outward action is authorised.
7. Open the pull request as a Draft (`gh pr create --draft`) unless ready-for-review transition was explicitly pre-authorised. Leave merging to the human maintainer.

## Investigating CI Failures

1. Inspect the failed run id with `gh run list --branch <branch> --limit 5`.
2. Run `just ci-log <run-id>` to get failed job names, steps, and trimmed log tails.
3. Reproduce and fix failures locally via `just check-fast` or `just test-file <path>` before pushing another commit.
