Read this when changing repository settings, branch protection rulesets, merge methods, labels, or verifying what is live on GitHub.

# GitHub Platform Settings

Observed live on 2026-12-14 via `gh api` against `hoshiori-dev/prototype-driven-development`.

## Repository Defaults & Merge Policy

| Setting | Live Value | Source |
|---|---|---|
| Default branch | `main` | Repository settings |
| Merge methods | Squash only (`allow_squash_merge=true`, `allow_merge_commit=false`, `allow_rebase_merge=false`) | Repository settings |
| Squash commit default | `squash_merge_commit_title=PR_TITLE`, `squash_merge_commit_message=PR_BODY` | Repository settings |
| Head branch cleanup | `delete_branch_on_merge=true` | Repository settings |
| Review routing | `.github/CODEOWNERS` routes `*` to `@ryan-minato` | `.github/CODEOWNERS` |
| Security reporting | Public issue blank issues disabled; advisories URL configured | `.github/ISSUE_TEMPLATE/config.yml` |

## Active Ruleset: `default-branch` (`id: 29462623`)

- **Target / Enforcement**: branch `~DEFAULT_BRANCH`, `active`
- **Enabled rules**:
  - `deletion`: block deleting `main`
  - `non_fast_forward`: block force-pushes to `main`
  - `required_linear_history`: require linear history (compatible with Squash-only merges)
  - `pull_request`: `required_approving_review_count=0`, `dismiss_stale_reviews_on_push=true`, `require_code_owner_review=false`
- **Required status checks**: `pending human` (intentionally omitted during bootstrap because GitHub requires CI runs to report check contexts at least once before adding them to a ruleset).

### Pending Human Follow-Up After First CI Run

Once the first pull request completes CI runs on GitHub, run the command below to attach `checks / gate`, `checks / pr`, `checks / spec-archived`, and `secrets / scan` to ruleset `29462623`:

```bash
gh api -X PUT repos/hoshiori-dev/prototype-driven-development/rulesets/29462623 --input - <<'EOF'
{
  "name": "default-branch",
  "target": "branch",
  "enforcement": "active",
  "conditions": { "ref_name": { "include": ["~DEFAULT_BRANCH"], "exclude": [] } },
  "rules": [
    { "type": "deletion" },
    { "type": "non_fast_forward" },
    { "type": "required_linear_history" },
    {
      "type": "pull_request",
      "parameters": {
        "required_approving_review_count": 0,
        "dismiss_stale_reviews_on_push": true,
        "require_code_owner_review": false,
        "require_last_push_approval": false,
        "required_review_thread_resolution": false
      }
    },
    {
      "type": "required_status_checks",
      "parameters": {
        "strict_required_status_checks_policy": true,
        "required_status_checks": [
          { "context": "checks / gate" },
          { "context": "checks / pr" },
          { "context": "checks / spec-archived" },
          { "context": "secrets / scan" }
        ]
      }
    }
  ]
}
EOF
```

## Synced Labels

Applied via `just labels --apply` from `.github/labels.json`:

- `type:bug`, `type:feature`, `type:task`, `type:harness-drift`, `area:core`, `area:harness`, `area:docs` (`create: []`, `update: []` verified against live GitHub API; legacy default labels preserved outside `.github/labels.json`).
