#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Safely tag and archive disposable proto/<slug> worktrees and branches."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

SLUG_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]*[a-z0-9])?$")
MAX_OUTPUT_CHARS = 10_000


class CliError(Exception):
    """Structured CLI error carrying exit code, path, reason, and fix."""

    def __init__(self, exit_code: int, path: str, reason: str, fix: str) -> None:
        super().__init__(reason)
        self.exit_code = exit_code
        self.path = path
        self.reason = reason
        self.fix = fix


def run_git(repo: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    """Run a git command with argument list (no shell execution)."""
    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )


def validate_repo(raw_repo: str) -> Path:
    """Validate --repo is an absolute path inside a valid git repository."""
    if not raw_repo or not os.path.isabs(raw_repo):
        raise CliError(
            2,
            raw_repo or "<empty>",
            "--repo must be an absolute path.",
            "Pass an absolute path to the main git repository, e.g. --repo /path/to/repo.",
        )
    repo_path = Path(raw_repo)
    if not repo_path.is_dir():
        raise CliError(
            2,
            raw_repo,
            "Repository directory does not exist.",
            "Verify --repo points to an existing git repository directory.",
        )
    res = run_git(repo_path, ["rev-parse", "--show-toplevel"])
    if res.returncode != 0:
        detail = res.stderr.strip() or "not a git repository"
        raise CliError(
            2,
            raw_repo,
            f"Not inside a valid git repository ({detail}).",
            "Point --repo to a valid git repository.",
        )
    return Path(res.stdout.strip()).resolve()


def validate_slug(slug: str) -> str:
    """Validate prototype slug format and length."""
    if not slug or len(slug) > 64 or "--" in slug or not SLUG_RE.match(slug):
        raise CliError(
            2,
            slug or "<empty>",
            (
                "Invalid --slug: must be 1-64 chars matching "
                "^[a-z0-9](?:[a-z0-9-]*[a-z0-9])?$ without '--'."
            ),
            "Use lowercase alphanumeric words separated by single hyphens, e.g. checkout-v2.",
        )
    return slug


def resolve_ref_sha(repo_root: Path, full_ref: str) -> str | None:
    """Return commit SHA for exact ref if it exists, else None."""
    res = run_git(repo_root, ["show-ref", "--verify", full_ref])
    if res.returncode != 0 or not res.stdout.strip():
        return None
    sha = res.stdout.strip().split()[0]
    peel = run_git(repo_root, ["rev-parse", "--verify", f"{full_ref}^{{commit}}"])
    if peel.returncode == 0 and peel.stdout.strip():
        return peel.stdout.strip()
    return sha


def find_attached_worktree(repo_root: Path, branch_ref: str) -> Path | None:
    """Find worktree path currently attached to branch_ref."""
    res = run_git(repo_root, ["worktree", "list", "--porcelain"])
    if res.returncode != 0:
        raise CliError(
            2,
            str(repo_root),
            f"Failed to inspect git worktrees: {res.stderr.strip()}",
            "Ensure git worktree metadata is intact.",
        )
    current_wt: str | None = None
    current_branch: str | None = None
    for line in res.stdout.splitlines():
        if not line.strip():
            if current_wt and current_branch == branch_ref:
                return Path(current_wt).resolve()
            current_wt = None
            current_branch = None
            continue
        if line.startswith("worktree "):
            current_wt = line[len("worktree ") :].strip()
        elif line.startswith("branch "):
            current_branch = line[len("branch ") :].strip()
    if current_wt and current_branch == branch_ref:
        return Path(current_wt).resolve()
    return None


def count_dirty(path: Path) -> int:
    """Return number of dirty entries reported by `git status --porcelain --untracked-files=all`."""
    res = run_git(path, ["status", "--porcelain", "--untracked-files=all"])
    if res.returncode != 0:
        raise CliError(
            1,
            str(path),
            f"Failed to read git status: {res.stderr.strip()}",
            "Ensure the directory is a valid git working tree.",
        )
    return len([line for line in res.stdout.splitlines() if line.strip()])


def list_ignored_handoff_files(path: Path) -> list[str]:
    """Return sorted gitignored files under `.agents/handoff` inside a worktree."""
    handoff_dir = path / ".agents" / "handoff"
    if not handoff_dir.exists():
        return []
    res = run_git(
        path,
        [
            "status",
            "--porcelain",
            "-z",
            "--untracked-files=all",
            "--ignored=traditional",
            "--",
            ".agents/handoff",
        ],
    )
    if res.returncode != 0:
        raise CliError(
            1,
            str(path),
            f"Failed to check ignored handoff assets: {res.stderr.strip()}",
            "Ensure the directory is a valid git working tree.",
        )
    return sorted(
        entry[3:] for entry in res.stdout.split("\0") if entry.startswith("!! ")
    )


def execute_archive(args: argparse.Namespace) -> tuple[int, dict[str, object]]:
    """Run archive validation, dry-run preview, or safe tag/remove/delete."""
    repo_root = validate_repo(args.repo)
    slug = validate_slug(args.slug)

    branch_name = f"proto/{slug}"
    branch_ref = f"refs/heads/{branch_name}"
    tag_name = f"archive/proto/{slug}"
    tag_ref = f"refs/tags/{tag_name}"

    head_res = run_git(repo_root, ["symbolic-ref", "--quiet", "HEAD"])
    if head_res.returncode == 0 and head_res.stdout.strip() == branch_ref:
        raise CliError(
            1,
            str(repo_root),
            f"--repo is currently checked out on {branch_name}.",
            f"Switch {repo_root} to main/default branch or run against the main repo checkout.",
        )

    attached_wt = find_attached_worktree(repo_root, branch_ref)
    if attached_wt is not None and attached_wt == repo_root:
        raise CliError(
            1,
            str(repo_root),
            f"--repo is the prototype worktree for {branch_name}.",
            "Run archive_proto.py pointing --repo to the main repository checkout.",
        )

    branch_sha = resolve_ref_sha(repo_root, branch_ref)
    existing_tag_sha = resolve_ref_sha(repo_root, tag_ref)

    if existing_tag_sha is not None and branch_sha is None and attached_wt is None:
        main_clean = count_dirty(repo_root) == 0
        return 0, {
            "ok": True,
            "status": "already_archived",
            "slug": slug,
            "tag": tag_name,
            "sha": existing_tag_sha,
            "main_repo_clean": main_clean,
        }

    if branch_sha is None and existing_tag_sha is None:
        raise CliError(
            1,
            str(repo_root),
            f"Neither branch '{branch_name}' nor archive tag '{tag_name}' exists.",
            "Verify --slug matches an existing prototype branch or archived tag.",
        )

    target_sha = branch_sha if branch_sha is not None else str(existing_tag_sha)

    if existing_tag_sha is not None and existing_tag_sha != target_sha:
        raise CliError(
            1,
            str(repo_root),
            (
                f"Archive tag '{tag_name}' already exists at {existing_tag_sha[:12]}, "
                f"which differs from branch SHA {target_sha[:12]}."
            ),
            "Inspect the existing archive tag conflict before proceeding; refusing to overwrite.",
        )

    if attached_wt is not None:
        if not attached_wt.is_dir():
            raise CliError(
                1,
                str(attached_wt),
                f"Attached worktree directory for {branch_name} is missing on disk.",
                "Run `git worktree prune` or inspect worktree state before archiving.",
            )
        wt_dirty = count_dirty(attached_wt)
        if wt_dirty > 0:
            raise CliError(
                1,
                str(attached_wt),
                f"Attached prototype worktree has {wt_dirty} uncommitted change(s).",
                (
                    f"Commit a checkpoint in {attached_wt} first "
                    "(e.g. `git commit -m 'checkpoint: pre-archive'`) before archiving."
                ),
            )
        ignored_handoff = list_ignored_handoff_files(attached_wt)
        if ignored_handoff:
            sample = ", ".join(ignored_handoff[:3])
            more = (
                f" (+{len(ignored_handoff) - 3} more)"
                if len(ignored_handoff) > 3
                else ""
            )
            raise CliError(
                1,
                str(attached_wt / ".agents" / "handoff"),
                (
                    f"Attached prototype worktree contains {len(ignored_handoff)} "
                    f"gitignored handoff file(s) ({sample}{more}) that "
                    "`git worktree remove` would permanently delete."
                ),
                (
                    f"Relocate them to the main repository checkout under "
                    f"{repo_root / '.agents' / 'handoff'} (for example, "
                    f"{repo_root / '.agents' / 'handoff' / slug / 'states'}) "
                    "before archiving."
                ),
            )

    main_clean = count_dirty(repo_root) == 0

    if args.dry_run:
        return 0, {
            "ok": True,
            "status": "dry_run",
            "slug": slug,
            "tag": tag_name,
            "sha": target_sha,
            "worktree_to_remove": str(attached_wt) if attached_wt is not None else None,
            "branch_to_delete": branch_name
            if (args.delete_branch and branch_sha)
            else None,
            "main_repo_clean": main_clean,
        }

    if existing_tag_sha is None:
        tag_res = run_git(repo_root, ["tag", tag_name, target_sha])
        if tag_res.returncode != 0:
            raise CliError(
                1,
                str(repo_root),
                f"Failed to create lightweight tag '{tag_name}': {tag_res.stderr.strip()}",
                "Ensure git refs are writable and no conflicting tag exists.",
            )

    removed_wt: str | None = None
    if attached_wt is not None:
        rm_res = run_git(
            repo_root,
            [
                "-c",
                "status.showUntrackedFiles=all",
                "worktree",
                "remove",
                str(attached_wt),
            ],
        )
        if rm_res.returncode != 0:
            raise CliError(
                1,
                str(attached_wt),
                f"git worktree remove failed: {rm_res.stderr.strip() or rm_res.stdout.strip()}",
                "Ensure the worktree is clean and has no locked files, then retry.",
            )
        removed_wt = str(attached_wt)

    deleted_branch: str | None = None
    if args.delete_branch and branch_sha is not None:
        del_res = run_git(repo_root, ["update-ref", "-d", branch_ref, target_sha])
        if del_res.returncode != 0:
            raise CliError(
                1,
                str(repo_root),
                f"Atomic branch delete failed for {branch_ref}: {del_res.stderr.strip()}",
                "Verify the branch did not advance concurrently and retry.",
            )
        deleted_branch = branch_name

    main_clean_after = count_dirty(repo_root) == 0
    return 0, {
        "ok": True,
        "status": "archived",
        "slug": slug,
        "tag": tag_name,
        "sha": target_sha,
        "worktree_removed": removed_wt,
        "branch_deleted": deleted_branch,
        "main_repo_clean": main_clean_after,
    }


def format_text(data: dict[str, object]) -> str:
    """Format archive result as concise human-readable text."""
    lines = [
        f"status: {data.get('status')}",
        f"tag: {data.get('tag')}",
        f"sha: {data.get('sha')}",
    ]
    if data.get("status") == "dry_run":
        lines.append(f"worktree_to_remove: {data.get('worktree_to_remove')}")
        lines.append(f"branch_to_delete: {data.get('branch_to_delete')}")
    elif data.get("status") == "archived":
        lines.append(f"worktree_removed: {data.get('worktree_removed')}")
        lines.append(f"branch_deleted: {data.get('branch_deleted')}")
    lines.append(f"main_repo_clean: {data.get('main_repo_clean')}")
    text = "\n".join(lines)
    if len(text) > MAX_OUTPUT_CHARS:
        text = (
            text[: MAX_OUTPUT_CHARS - 40] + "\n... [output truncated at ~10,000 chars]"
        )
    return text


def build_parser() -> argparse.ArgumentParser:
    """Construct CLI parser with concrete usage examples."""
    examples = (
        "Examples:\n"
        "  archive_proto.py --repo /abs/path/to/app --slug checkout-v2 --delete-branch --dry-run --json\n"
        "  archive_proto.py --repo /abs/path/to/app --slug checkout-v2 --delete-branch --json"
    )
    parser = argparse.ArgumentParser(
        prog="archive_proto.py",
        description=(
            "Create a lightweight archive/proto/<slug> tag, safely remove the prototype "
            "worktree, and optionally delete the proto/<slug> branch atomically."
        ),
        epilog=examples,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--repo", required=True, help="Absolute path to main git repository."
    )
    parser.add_argument(
        "--slug", required=True, help="Prototype slug (lowercase, hyphens)."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview archive actions without modifying git refs or worktrees.",
    )
    parser.add_argument(
        "--delete-branch",
        action="store_true",
        help="Atomically delete refs/heads/proto/<slug> after tagging and removing worktree.",
    )
    parser.add_argument(
        "--json", action="store_true", help="Emit JSON output on stdout."
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint."""
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        code, data = execute_archive(args)
        if args.json:
            print(json.dumps(data, indent=2))
        else:
            print(format_text(data))
        return code
    except CliError as err:
        print(f"Error [{err.path}]: {err.reason}\nFix: {err.fix}", file=sys.stderr)
        if args.json and err.exit_code == 1:
            print(
                json.dumps(
                    {
                        "ok": False,
                        "status": "error",
                        "path": err.path,
                        "reason": err.reason,
                        "fix": err.fix,
                    },
                    indent=2,
                )
            )
        return err.exit_code


if __name__ == "__main__":
    raise SystemExit(main())
