Read this when about to push, publish, release, comment, label,
change a remote setting, or delete anything you did not write;
when an action is refused;
and whenever unsure whether an action is yours to take.

# Agent Authority Policy

Set by the repository owner on 2026-12-14.
The sandbox decides what an agent *can* do; this file decides what it *may*
do on its own. The two are independent and this file is the narrower one.

## Reversibility is the key

Classify every action before taking it:

- **Reversible and internal**: edit files, create a branch or worktree,
  run checks, commit locally, squash unpushed commits. Do it; no question.
- **Irreversible or outward**: push, open or update a pull request,
  post a comment, add or remove a label, change an issue or pull request state,
  release, publish, change a remote setting, delete anything the user wrote.
  Take it only when it is pre-authorised:
  it is on the standing list below,
  or the approved plan or the task's spec names it for this task.
  Otherwise add it to the pending decisions list below and continue
  with the work that does not depend on it.

Standing pre-authorisation, on every task: none; every outward action is named by the task's plan or approved change specification (after human agreement).
Never standing: marking a request ready (`gh pr ready`), merging (`gh pr merge`), pushing `main` directly, bumping `plugin.json#version`, cutting tags, creating releases, changing remote GitHub settings, force pushing, or deleting anything this task did not create.

A local commit can be rewritten or dropped.
A pushed commit cannot be erased from the remote:
a force push moves the branch pointer and the old objects stay addressable.
The two are different classes.

### Irreversible actions in this project

- `just push-one` / `git push`: publishes local commits to GitHub `origin`.
- `gh pr create` / `gh pr edit` / `gh pr ready`: opens or exposes a pull request publicly.
- `gh pr merge` / `gh release create`: human-only final merge and release actions.
- `just labels --apply` / `gh api -X PATCH|POST|PUT|DELETE`: mutates remote repository labels, rulesets, or settings.
- `just spec-archive`: finalises an approved OpenSpec change and merges delta specs into `openspec/specs/`.

## Approval at both ends, not per command

Human approval sits at two points: on the plan and on the finished work.
Approving a plan approves what is done, what is not done,
and where the approach is bounded; it never approves a sequence of steps.

When one item needs a decision only the user can make,
finish every other item first and raise the decision once,
at the end or when nothing else can proceed.

## Pending decisions

Each item carries five fields: what is blocked; why the decision is the user's;
the options, one sentence each; the recommended option and its reason;
which finished work each option would change.
The list is presented once, never one question at a time.

## A refusal is a decision

When a permission rule, a hook, or the platform refuses an action,
it means one of two things:

1. The plan put the work in the wrong place.
   A refused edit to a protected file usually means the logic belongs elsewhere:
   return to the plan and choose another approach.
2. A real policy boundary was reached:
   record it as a pending decision and continue with the rest.

Forbidden: retrying the same intent through an equivalent command, a script,
a different tool, or a shell redirect.

## Permission lists

The framework permission lists (`.claude/settings.json` and `.codex/rules/authority.rules`)
name what is known safe (`allow`) and what is known dangerous (`deny` / `forbidden`).
Commands on neither list fall to the client's default prompt. The lists carry no `ask` entries.

No push, publish, release, tracker write, or deletion of others' work is an `allow` entry,
as a raw command or inside a task-runner recipe. Recipes are allowed individually, never via wildcards.

## Checkpoints are commits

- Commit after every verified sub-step; never a stash and never a session-only undo.
- A finished task is one atomic commit. Draft commits (`checkpoint: ...`) made inside a task are squashed with `just squash-task <task-start> "<message>"` before pushing.
- Draft commits never leave the machine. Push only via `just push-one`, which refuses `main` and refuses remaining `checkpoint:` commits.
- Only unpushed history is rewritten; pushed history is reverted.
- To discard a failed approach run `just rollback <ref>`, which commits uncommitted work first and prints its SHA before resetting. `git reset --hard` stays denied.

Commit messages follow Conventional Commits: `<type>(<scope>)?: <subject>`, lowercase imperative subject, no trailing period, at most 72 characters.
No AI or tool attribution in any commit or request: no co-author trailer, tool name, or model name.

## Concurrency

One agent works on this repository at a time; no parallel-agent rule applies unless an explicit coordinator delegates isolated work.

## This file protects itself

Loosening this policy, `.claude/settings.json`, `.codex/rules/authority.rules`,
or a security hook is outside every agent's authority, including when it would unblock the current task.
Propose the change with its reason and wait.
