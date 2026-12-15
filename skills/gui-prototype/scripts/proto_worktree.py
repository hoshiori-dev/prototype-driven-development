#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Manage isolated proto/<slug> git worktrees for disposable GUI prototypes."""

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

    def __init__(
        self,
        exit_code: int,
        path: str,
        reason: str,
        fix: str,
    ) -> None:
        super().__init__(reason)
        self.exit_code = exit_code
        self.path = path
        self.reason = reason
        self.fix = fix


def run_git(
    repo: Path,
    args: list[str],
) -> subprocess.CompletedProcess[str]:
    """Run a git command with argument list (never shell=True)."""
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
    """Validate --repo is an absolute path inside a git repository."""
    if not raw_repo or not os.path.isabs(raw_repo):
        raise CliError(
            2,
            raw_repo or "<empty>",
            "--repo must be an absolute path.",
            "Pass an absolute path to the git repository, e.g. --repo /path/to/repo.",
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
            "Initialize or point --repo to a valid git repository.",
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


def validate_target_path(raw_path: str | None, repo_root: Path, slug: str) -> Path:
    """Validate --path (or compute default) against traversal and repo overlap."""
    if raw_path is None:
        raw_path = str(repo_root.parent / f"{repo_root.name}-proto-{slug}")

    if not os.path.isabs(raw_path):
        raise CliError(
            2,
            raw_path,
            "--path must be an absolute path.",
            "Provide an absolute path outside the repository, or omit --path for the default.",
        )

    raw_parts = raw_path.replace("\\", "/").split("/")
    if ".." in raw_parts:
        raise CliError(
            2,
            raw_path,
            "Path traversal ('..') is not allowed in --path.",
            "Pass a clean absolute path without '..' segments.",
        )

    candidate = Path(raw_path)
    parent_resolved = candidate.parent.resolve()
    target_resolved = candidate.resolve()

    if not target_resolved.is_relative_to(parent_resolved):
        raise CliError(
            2,
            raw_path,
            "Target path resolves outside its parent directory (symlink escape).",
            "Remove the escaping symlink or choose a direct non-symlink path.",
        )

    if (
        target_resolved == repo_root
        or target_resolved.is_relative_to(repo_root)
        or repo_root.is_relative_to(target_resolved)
    ):
        raise CliError(
            2,
            raw_path,
            "Prototype worktree --path cannot equal, sit inside, or enclose --repo.",
            "Choose a sibling directory such as <repo_parent>/<repo_name>-proto-<slug>.",
        )

    return target_resolved


def parse_worktree_list(repo_root: Path) -> list[dict[str, str | bool]]:
    """Parse `git worktree list --porcelain` entries."""
    res = run_git(repo_root, ["worktree", "list", "--porcelain"])
    if res.returncode != 0:
        raise CliError(
            2,
            str(repo_root),
            f"Failed to list git worktrees: {res.stderr.strip()}",
            "Ensure git is healthy in the target repository.",
        )
    entries: list[dict[str, str | bool]] = []
    current: dict[str, str | bool] = {}
    for line in res.stdout.splitlines():
        if not line.strip():
            if current:
                entries.append(current)
                current = {}
            continue
        if line.startswith("worktree "):
            current["worktree"] = line[len("worktree ") :].strip()
        elif line.startswith("HEAD "):
            current["head"] = line[len("HEAD ") :].strip()
        elif line.startswith("branch "):
            current["branch"] = line[len("branch ") :].strip()
        elif line == "detached":
            current["detached"] = True
        elif line == "bare":
            current["bare"] = True
        elif line.startswith("prunable"):
            current["prunable"] = True
        elif line.startswith("locked"):
            current["locked"] = True
    if current:
        entries.append(current)
    return entries


def find_worktree_for_branch(
    worktrees: list[dict[str, str | bool]], branch_ref: str
) -> Path | None:
    """Return resolved worktree path attached to branch_ref, or None."""
    for wt in worktrees:
        if wt.get("branch") == branch_ref and "worktree" in wt:
            return Path(str(wt["worktree"])).resolve()
    return None


def cmd_create(args: argparse.Namespace) -> tuple[int, dict[str, object]]:
    """Handle `create` subcommand."""
    repo_root = validate_repo(args.repo)
    slug = validate_slug(args.slug)
    target_path = validate_target_path(args.path, repo_root, slug)

    branch_name = f"proto/{slug}"
    branch_ref = f"refs/heads/{branch_name}"
    worktrees = parse_worktree_list(repo_root)
    existing_wt = find_worktree_for_branch(worktrees, branch_ref)

    if existing_wt is not None:
        if existing_wt == target_path:
            return 0, {
                "ok": True,
                "status": "existing",
                "slug": slug,
                "branch": branch_name,
                "worktree_path": str(target_path),
            }
        raise CliError(
            1,
            str(existing_wt),
            (
                f"Worktree for {branch_name} already exists at {existing_wt}, "
                f"which differs from requested {target_path}."
            ),
            f"Use --path {existing_wt} or remove the existing worktree before recreating.",
        )

    if target_path.exists():
        if target_path.is_file() or any(target_path.iterdir()):
            raise CliError(
                1,
                str(target_path),
                "Target worktree path already exists and is non-empty.",
                "Remove or empty the target directory, or pass a different --path.",
            )

    ref_check = run_git(repo_root, ["show-ref", "--verify", "--quiet", branch_ref])
    branch_exists = ref_check.returncode == 0

    if branch_exists:
        add_res = run_git(repo_root, ["worktree", "add", str(target_path), branch_name])
        branch_created = False
    else:
        base_ref = args.base or "HEAD"
        base_check = run_git(
            repo_root, ["rev-parse", "--verify", f"{base_ref}^{{commit}}"]
        )
        if base_check.returncode != 0:
            raise CliError(
                2,
                str(repo_root),
                f"Base ref '{base_ref}' does not resolve to a valid commit.",
                "Pass a valid branch, tag, or commit SHA via --base (or omit for HEAD).",
            )
        add_res = run_git(
            repo_root,
            ["worktree", "add", "-b", branch_name, str(target_path), base_ref],
        )
        branch_created = True

    if add_res.returncode != 0:
        raise CliError(
            1,
            str(target_path),
            f"git worktree add failed: {add_res.stderr.strip() or add_res.stdout.strip()}",
            "Resolve any conflicting git branch or path state and retry.",
        )

    return 0, {
        "ok": True,
        "status": "created",
        "slug": slug,
        "branch": branch_name,
        "branch_created": branch_created,
        "worktree_path": str(target_path),
    }


def resolve_status_target(repo_root: Path, slug: str | None) -> tuple[str, Path]:
    """Determine (branch_name, worktree_path) for `status`."""
    worktrees = parse_worktree_list(repo_root)
    if slug is not None:
        valid_slug = validate_slug(slug)
        branch_name = f"proto/{valid_slug}"
        wt = find_worktree_for_branch(worktrees, f"refs/heads/{branch_name}")
        if wt is None:
            raise CliError(
                1,
                str(repo_root),
                f"No attached worktree found for branch {branch_name}.",
                f"Create it first with `proto_worktree.py create --repo {repo_root} --slug {valid_slug}`.",
            )
        return branch_name, wt

    head_res = run_git(repo_root, ["symbolic-ref", "--quiet", "--short", "HEAD"])
    if head_res.returncode == 0:
        cur_branch = head_res.stdout.strip()
        if cur_branch.startswith("proto/"):
            return cur_branch, repo_root

    proto_wts = [
        (str(wt["branch"])[len("refs/heads/") :], Path(str(wt["worktree"])).resolve())
        for wt in worktrees
        if str(wt.get("branch", "")).startswith("refs/heads/proto/")
        and "worktree" in wt
    ]
    if len(proto_wts) == 1:
        return proto_wts[0]
    if not proto_wts:
        raise CliError(
            1,
            str(repo_root),
            "No active proto/* worktree found.",
            "Pass --slug <name> or create a prototype worktree first.",
        )
    names = ", ".join(b for b, _ in proto_wts)
    raise CliError(
        2,
        str(repo_root),
        f"Multiple proto/* worktrees exist ({names}); --slug is required.",
        "Re-run with --slug <name> to select a specific prototype worktree.",
    )


def cmd_status(args: argparse.Namespace) -> tuple[int, dict[str, object]]:
    """Handle `status` subcommand."""
    repo_root = validate_repo(args.repo)
    branch_name, wt_path = resolve_status_target(repo_root, args.slug)

    if not wt_path.is_dir():
        raise CliError(
            1,
            str(wt_path),
            f"Worktree directory for {branch_name} is missing on disk.",
            "Run `git worktree prune` or recreate the worktree.",
        )

    porcelain = run_git(wt_path, ["status", "--porcelain", "--untracked-files=all"])
    if porcelain.returncode != 0:
        raise CliError(
            1,
            str(wt_path),
            f"Failed to read git status: {porcelain.stderr.strip()}",
            "Ensure the worktree directory is a valid git checkout.",
        )
    dirty_lines = [line for line in porcelain.stdout.splitlines() if line.strip()]
    dirty_count = len(dirty_lines)

    log_res = run_git(wt_path, ["log", "-1", "--format=%H%n%s"])
    latest_commit: dict[str, str] | None = None
    if log_res.returncode == 0 and log_res.stdout.strip():
        parts = log_res.stdout.splitlines()
        latest_commit = {
            "sha": parts[0].strip(),
            "subject": parts[1].strip() if len(parts) > 1 else "",
        }

    ckpt_res = run_git(wt_path, ["log", "-n", "500", "--format=%s"])
    latest_checkpoint: str | None = None
    if ckpt_res.returncode == 0:
        for subj in ckpt_res.stdout.splitlines():
            if subj.startswith("checkpoint:"):
                latest_checkpoint = subj
                break

    return 0, {
        "ok": True,
        "branch": branch_name,
        "worktree_path": str(wt_path),
        "clean": dirty_count == 0,
        "dirty_count": dirty_count,
        "latest_commit": latest_commit,
        "latest_checkpoint": latest_checkpoint,
    }


def cmd_list(args: argparse.Namespace) -> tuple[int, dict[str, object]]:
    """Handle `list` subcommand."""
    repo_root = validate_repo(args.repo)
    worktrees = parse_worktree_list(repo_root)
    wt_by_branch: dict[str, str] = {}
    for wt in worktrees:
        branch_ref = str(wt.get("branch", ""))
        if branch_ref.startswith("refs/heads/proto/") and "worktree" in wt:
            wt_by_branch[branch_ref] = str(Path(str(wt["worktree"])).resolve())

    refs_res = run_git(
        repo_root,
        [
            "for-each-ref",
            "--format=%(refname)%09%(refname:short)%09%(objectname)",
            "refs/heads/proto/",
        ],
    )
    if refs_res.returncode != 0:
        raise CliError(
            2,
            str(repo_root),
            f"Failed to list proto/* refs: {refs_res.stderr.strip()}",
            "Ensure git is healthy in the target repository.",
        )

    items: list[dict[str, object]] = []
    seen_refs: set[str] = set()
    for line in refs_res.stdout.splitlines():
        if not line.strip():
            continue
        parts = line.split("\t")
        if len(parts) < 3:
            continue
        full_ref, short_name, sha = parts[0], parts[1], parts[2]
        seen_refs.add(full_ref)
        slug = (
            short_name[len("proto/") :]
            if short_name.startswith("proto/")
            else short_name
        )
        items.append(
            {
                "slug": slug,
                "branch": short_name,
                "sha": sha,
                "worktree_path": wt_by_branch.get(full_ref),
            }
        )

    for branch_ref, wt_path in sorted(wt_by_branch.items()):
        if branch_ref not in seen_refs:
            short_name = branch_ref[len("refs/heads/") :]
            slug = short_name[len("proto/") :]
            items.append(
                {
                    "slug": slug,
                    "branch": short_name,
                    "sha": None,
                    "worktree_path": wt_path,
                }
            )

    return 0, {
        "ok": True,
        "repo": str(repo_root),
        "count": len(items),
        "items": items,
    }


def format_text(command: str, data: dict[str, object]) -> str:
    """Format payload as concise human-readable text."""
    if command == "create":
        return (
            f"status: {data['status']}\n"
            f"branch: {data['branch']}\n"
            f"worktree_path: {data['worktree_path']}"
        )
    if command == "status":
        commit = data.get("latest_commit")
        commit_str = (
            f"{commit['sha'][:12]} {commit['subject']}"
            if isinstance(commit, dict)
            else "none"
        )
        return (
            f"branch: {data['branch']}\n"
            f"worktree_path: {data['worktree_path']}\n"
            f"clean: {data['clean']} (dirty_count={data['dirty_count']})\n"
            f"latest_commit: {commit_str}\n"
            f"latest_checkpoint: {data['latest_checkpoint']}"
        )
    items = data.get("items", [])
    if not isinstance(items, list) or not items:
        return f"No proto/* branches or worktrees found in {data.get('repo')}."
    lines = [f"proto/* worktrees/branches ({len(items)}):"]
    for item in items:
        if isinstance(item, dict):
            wt = item.get("worktree_path") or "(branch only, no worktree)"
            sha = str(item.get("sha") or "")[:12]
            lines.append(f"- {item.get('branch')} [{sha}] -> {wt}")
    return "\n".join(lines)


def apply_truncation_text(text: str, full: bool, output_file: str | None) -> str:
    """Guard stdout text output at ~10,000 chars unless --full is passed."""
    if full or len(text) <= MAX_OUTPUT_CHARS:
        return text
    hint = "\n... [truncated at ~10,000 chars; re-run with --full or --output FILE for complete output]"
    limit = MAX_OUTPUT_CHARS - len(hint)
    cut = text.rfind("\n", 0, limit)
    if cut <= 0:
        cut = limit
    out = text[:cut] + hint
    if output_file:
        out += f"\nFull output written to: {output_file}"
    return out


def apply_truncation_json(
    data: dict[str, object], full: bool, output_file: str | None
) -> str:
    """Serialize JSON, bounding list items to <= 10,000 chars unless --full is set."""
    raw = json.dumps(data, indent=2)
    if full or len(raw) <= MAX_OUTPUT_CHARS:
        return raw
    items = data.get("items")
    if not isinstance(items, list):
        return raw
    trimmed = dict(data)
    kept = list(items)
    hint = "Output truncated to ~10,000 chars. Re-run with --full or --output FILE."
    if output_file:
        hint += f" Full output written to {output_file}."
    while kept:
        kept.pop()
        trimmed["items"] = kept
        trimmed["truncated"] = True
        trimmed["total_count"] = len(items)
        trimmed["shown_count"] = len(kept)
        trimmed["hint"] = hint
        candidate = json.dumps(trimmed, indent=2)
        if len(candidate) <= MAX_OUTPUT_CHARS:
            return candidate
    return json.dumps(trimmed, indent=2)


def emit_output(
    command: str,
    data: dict[str, object],
    use_json: bool,
    full: bool,
    output_file: str | None,
) -> None:
    """Write optional --output file and print bounded stdout."""
    full_rendered = (
        json.dumps(data, indent=2) if use_json else format_text(command, data)
    )
    if output_file:
        try:
            out_path = Path(output_file)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(full_rendered + "\n", encoding="utf-8")
        except OSError as exc:
            raise CliError(
                2,
                output_file,
                f"Failed to write --output file: {exc}",
                "Verify the output path is writable.",
            ) from exc

    if use_json:
        rendered = apply_truncation_json(data, full, output_file)
    else:
        rendered = apply_truncation_text(full_rendered, full, output_file)
    print(rendered)


def build_parser() -> argparse.ArgumentParser:
    """Construct CLI argument parser with concrete usage examples."""
    examples = (
        "Examples:\n"
        "  proto_worktree.py create --repo /abs/path/to/app --slug checkout-v2 --json\n"
        "  proto_worktree.py create --repo /abs/path/to/app --slug spike-db --base main "
        "--path /abs/path/to/app-proto-spike-db\n"
        "  proto_worktree.py status --repo /abs/path/to/app --slug checkout-v2 --json\n"
        "  proto_worktree.py list --repo /abs/path/to/app --json"
    )
    parser = argparse.ArgumentParser(
        prog="proto_worktree.py",
        description="Manage isolated proto/<slug> git worktrees for disposable GUI prototypes.",
        epilog=examples,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_create = sub.add_parser(
        "create",
        help="Create or attach an isolated proto/<slug> worktree.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Example:\n"
            "  proto_worktree.py create --repo /abs/repo --slug my-proto --base HEAD --json"
        ),
    )
    p_create.add_argument(
        "--repo", required=True, help="Absolute path to git repository."
    )
    p_create.add_argument(
        "--slug", required=True, help="Prototype slug (lowercase, hyphens)."
    )
    p_create.add_argument(
        "--base", default="HEAD", help="Base ref for new branch (default: HEAD)."
    )
    p_create.add_argument(
        "--path",
        default=None,
        help="Optional absolute target worktree path (default: <repo_parent>/<repo>-proto-<slug>).",
    )
    p_create.add_argument(
        "--json", action="store_true", help="Emit JSON output on stdout."
    )

    p_status = sub.add_parser(
        "status",
        help="Report status, latest commit, and latest checkpoint of a proto/<slug> worktree.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Example:\n"
            "  proto_worktree.py status --repo /abs/repo --slug my-proto --json"
        ),
    )
    p_status.add_argument(
        "--repo", required=True, help="Absolute path to git repository."
    )
    p_status.add_argument(
        "--slug", default=None, help="Prototype slug (optional if unambiguous)."
    )
    p_status.add_argument(
        "--json", action="store_true", help="Emit JSON output on stdout."
    )

    p_list = sub.add_parser(
        "list",
        help="List all proto/* worktrees and branches in the repository.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=("Example:\n  proto_worktree.py list --repo /abs/repo --json --full"),
    )
    p_list.add_argument(
        "--repo", required=True, help="Absolute path to git repository."
    )
    p_list.add_argument(
        "--json", action="store_true", help="Emit JSON output on stdout."
    )
    p_list.add_argument(
        "--full", action="store_true", help="Disable ~10,000 char output guard."
    )
    p_list.add_argument("--output", default=None, help="Write full output to FILE.")

    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint."""
    parser = build_parser()
    args = parser.parse_args(argv)
    use_json = bool(getattr(args, "json", False))
    full = bool(getattr(args, "full", False))
    output_file = getattr(args, "output", None)

    try:
        if args.command == "create":
            code, data = cmd_create(args)
        elif args.command == "status":
            code, data = cmd_status(args)
        elif args.command == "list":
            code, data = cmd_list(args)
        else:
            parser.error(f"Unknown subcommand: {args.command}")
            return 2
        emit_output(args.command, data, use_json, full, output_file)
        return code
    except CliError as err:
        print(f"Error [{err.path}]: {err.reason}\nFix: {err.fix}", file=sys.stderr)
        if use_json and err.exit_code == 1:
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
