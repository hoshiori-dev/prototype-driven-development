"""Unit tests for skills/prototype-handoff/scripts/archive_proto.py."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "skills" / "prototype-handoff" / "scripts" / "archive_proto.py"
WORKTREE_SCRIPT = (
    REPO_ROOT / "skills" / "gui-prototype" / "scripts" / "proto_worktree.py"
)


def run_cli(
    args: list[str],
    python_bin: str | None = None,
) -> subprocess.CompletedProcess[str]:
    """Execute archive_proto.py via the selected Python interpreter."""
    exe = python_bin or sys.executable
    return subprocess.run(
        [exe, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        check=False,
    )


def init_git_repo(repo_dir: Path) -> None:
    """Create a minimal git repo with an initial commit."""
    repo_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["git", "init", "-b", "main", str(repo_dir)], check=True, capture_output=True
    )
    subprocess.run(
        ["git", "-C", str(repo_dir), "config", "user.email", "test@example.com"],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "-C", str(repo_dir), "config", "user.name", "Test User"],
        check=True,
        capture_output=True,
    )
    (repo_dir / "README.md").write_text("# Demo\n", encoding="utf-8")
    subprocess.run(
        ["git", "-C", str(repo_dir), "add", "README.md"],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "-C", str(repo_dir), "commit", "-m", "chore: initial commit"],
        check=True,
        capture_output=True,
    )


def test_help_and_safety_invariants() -> None:
    res = run_cli(["--help"])
    assert res.returncode == 0
    assert "Examples:" in res.stdout
    assert "archive_proto.py" in res.stdout

    if Path("/usr/bin/python3").exists():
        res_sys = run_cli(["--help"], python_bin="/usr/bin/python3")
        assert res_sys.returncode == 0

    src = SCRIPT.read_text(encoding="utf-8")
    assert "shell=True" not in src
    assert "input(" not in src
    assert "--force" not in src
    assert '"-D"' not in src
    assert '"push"' not in src


def test_exit_2_invalid_args(tmp_path: Path) -> None:
    non_git = tmp_path / "plain"
    non_git.mkdir()

    assert run_cli(["--repo", "relative", "--slug", "demo"]).returncode == 2
    assert run_cli(["--repo", str(non_git), "--slug", "demo"]).returncode == 2

    repo = tmp_path / "app"
    init_git_repo(repo)
    assert run_cli(["--repo", str(repo), "--slug", "Bad--Slug"]).returncode == 2


def test_missing_branch_and_repo_on_proto_branch(tmp_path: Path) -> None:
    repo = tmp_path / "app"
    init_git_repo(repo)

    # Neither branch nor tag exists -> exit 1
    res_missing = run_cli(["--repo", str(repo), "--slug", "missing", "--json"])
    assert res_missing.returncode == 1
    assert "Fix:" in res_missing.stderr

    # Checkout proto/in-place inside --repo -> exit 1
    subprocess.run(
        ["git", "-C", str(repo), "checkout", "-b", "proto/in-place"],
        check=True,
        capture_output=True,
    )
    res_inplace = run_cli(["--repo", str(repo), "--slug", "in-place", "--json"])
    assert res_inplace.returncode == 1
    assert "proto/in-place" in res_inplace.stderr


def test_dirty_worktree_rejected(tmp_path: Path) -> None:
    repo = tmp_path / "app"
    init_git_repo(repo)

    create_res = subprocess.run(
        [
            sys.executable,
            str(WORKTREE_SCRIPT),
            "create",
            "--repo",
            str(repo),
            "--slug",
            "dirty-ui",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    assert create_res.returncode == 0
    wt = tmp_path / "app-proto-dirty-ui"
    (wt / "uncommitted.txt").write_text("draft\n", encoding="utf-8")
    (wt / "uncommitted2.txt").write_text("draft2\n", encoding="utf-8")

    res = run_cli(["--repo", str(repo), "--slug", "dirty-ui", "--json"])
    assert res.returncode == 1
    assert "2 uncommitted" in res.stderr
    assert "checkpoint" in res.stderr.lower()
    assert wt.exists()


def test_dry_run_archive_and_idempotence(tmp_path: Path) -> None:
    repo = tmp_path / "app"
    init_git_repo(repo)

    subprocess.run(
        [
            sys.executable,
            str(WORKTREE_SCRIPT),
            "create",
            "--repo",
            str(repo),
            "--slug",
            "checkout",
        ],
        check=True,
        capture_output=True,
    )
    wt = tmp_path / "app-proto-checkout"
    (wt / "proto.txt").write_text("final proto\n", encoding="utf-8")
    subprocess.run(
        ["git", "-C", str(wt), "add", "proto.txt"], check=True, capture_output=True
    )
    subprocess.run(
        ["git", "-C", str(wt), "commit", "-m", "checkpoint: stage-2 visual baseline"],
        check=True,
        capture_output=True,
    )
    proto_sha = subprocess.run(
        ["git", "-C", str(wt), "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()

    # 1. Dry-run preview
    dry = run_cli(
        [
            "--repo",
            str(repo),
            "--slug",
            "checkout",
            "--dry-run",
            "--delete-branch",
            "--json",
        ]
    )
    assert dry.returncode == 0, dry.stderr
    d_dry = json.loads(dry.stdout)
    assert d_dry["status"] == "dry_run"
    assert d_dry["tag"] == "archive/proto/checkout"
    assert d_dry["sha"] == proto_sha
    assert Path(d_dry["worktree_to_remove"]) == wt.resolve()
    assert d_dry["branch_to_delete"] == "proto/checkout"
    assert d_dry["main_repo_clean"] is True
    assert wt.exists()

    # 2. Real archive with --delete-branch
    real = run_cli(
        ["--repo", str(repo), "--slug", "checkout", "--delete-branch", "--json"]
    )
    assert real.returncode == 0, real.stderr
    d_real = json.loads(real.stdout)
    assert d_real["status"] == "archived"
    assert d_real["tag"] == "archive/proto/checkout"
    assert d_real["sha"] == proto_sha
    assert d_real["branch_deleted"] == "proto/checkout"
    assert d_real["main_repo_clean"] is True
    assert not wt.exists()

    # Verify lightweight tag exists at proto_sha and branch is gone
    tag_sha = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "refs/tags/archive/proto/checkout"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    assert tag_sha == proto_sha
    branch_check = subprocess.run(
        ["git", "-C", str(repo), "show-ref", "--verify", "refs/heads/proto/checkout"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert branch_check.returncode != 0

    # 3. Idempotent re-run -> already_archived
    again = run_cli(
        ["--repo", str(repo), "--slug", "checkout", "--delete-branch", "--json"]
    )
    assert again.returncode == 0
    d_again = json.loads(again.stdout)
    assert d_again["status"] == "already_archived"
    assert d_again["sha"] == proto_sha


def test_tag_conflict_refused(tmp_path: Path) -> None:
    repo = tmp_path / "app"
    init_git_repo(repo)
    base_sha = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()

    subprocess.run(
        ["git", "-C", str(repo), "tag", "archive/proto/conflict", base_sha],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "-C", str(repo), "checkout", "-b", "proto/conflict"],
        check=True,
        capture_output=True,
    )
    (repo / "extra.txt").write_text("new\n", encoding="utf-8")
    subprocess.run(
        ["git", "-C", str(repo), "add", "extra.txt"], check=True, capture_output=True
    )
    subprocess.run(
        ["git", "-C", str(repo), "commit", "-m", "checkpoint: advance"],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "-C", str(repo), "checkout", "main"], check=True, capture_output=True
    )

    res = run_cli(["--repo", str(repo), "--slug", "conflict", "--json"])
    assert res.returncode == 1
    assert "differs from branch SHA" in res.stderr


def test_untracked_worktree_rejected_when_show_untracked_files_no(
    tmp_path: Path,
) -> None:
    repo = tmp_path / "app"
    init_git_repo(repo)
    subprocess.run(
        ["git", "-C", str(repo), "config", "status.showUntrackedFiles", "no"],
        check=True,
        capture_output=True,
    )

    create_res = subprocess.run(
        [
            sys.executable,
            str(WORKTREE_SCRIPT),
            "create",
            "--repo",
            str(repo),
            "--slug",
            "untracked-guard",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    assert create_res.returncode == 0
    wt = tmp_path / "app-proto-untracked-guard"
    draft = wt / "draft.txt"
    draft.write_text("unsaved prototype draft\n", encoding="utf-8")

    res = run_cli(
        ["--repo", str(repo), "--slug", "untracked-guard", "--delete-branch", "--json"]
    )
    assert res.returncode == 1
    assert "1 uncommitted" in res.stderr
    assert wt.exists()
    assert draft.is_file()
    branch_check = subprocess.run(
        [
            "git",
            "-C",
            str(repo),
            "show-ref",
            "--verify",
            "refs/heads/proto/untracked-guard",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert branch_check.returncode == 0


def test_ignored_handoff_captures_preserved_before_removal(tmp_path: Path) -> None:
    repo = tmp_path / "app"
    init_git_repo(repo)
    (repo / ".gitignore").write_text(
        ".agents/handoff/*/states/\nnode_modules/\n", encoding="utf-8"
    )
    subprocess.run(
        ["git", "-C", str(repo), "add", ".gitignore"], check=True, capture_output=True
    )
    subprocess.run(
        ["git", "-C", str(repo), "commit", "-m", "chore: ignore handoff states"],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "-C", str(repo), "config", "status.showUntrackedFiles", "no"],
        check=True,
        capture_output=True,
    )

    create_res = subprocess.run(
        [
            sys.executable,
            str(WORKTREE_SCRIPT),
            "create",
            "--repo",
            str(repo),
            "--slug",
            "captures",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    assert create_res.returncode == 0

    wt = tmp_path / "app-proto-captures"
    (wt / "proto.txt").write_text("prototype screen\n", encoding="utf-8")
    subprocess.run(
        ["git", "-C", str(wt), "add", "proto.txt"], check=True, capture_output=True
    )
    subprocess.run(
        ["git", "-C", str(wt), "commit", "-m", "checkpoint: stage-2 visual baseline"],
        check=True,
        capture_output=True,
    )

    wt_states = wt / ".agents" / "handoff" / "captures" / "states"
    (wt_states / "dark").mkdir(parents=True)
    default_png = wt_states / "default.png"
    empty_png = wt_states / "dark" / "empty.png"
    default_png.write_bytes(b"png-default")
    empty_png.write_bytes(b"png-empty")

    ignored_nm = wt / "node_modules" / "pkg" / "index.js"
    ignored_nm.parent.mkdir(parents=True)
    ignored_nm.write_text("export {};\n", encoding="utf-8")

    # Dry run must refuse removal while ignored handoff files remain in worktree
    dry_res = run_cli(
        [
            "--repo",
            str(repo),
            "--slug",
            "captures",
            "--delete-branch",
            "--dry-run",
            "--json",
        ]
    )
    assert dry_res.returncode == 1
    assert "gitignored handoff" in dry_res.stderr
    assert "Relocate" in dry_res.stderr
    assert wt.exists()
    assert default_png.is_file()
    assert empty_png.is_file()
    assert (
        subprocess.run(
            [
                "git",
                "-C",
                str(repo),
                "show-ref",
                "--verify",
                "refs/tags/archive/proto/captures",
            ],
            capture_output=True,
            check=False,
        ).returncode
        != 0
    )

    # Real archive must also refuse without creating tag, deleting wt, or deleting branch
    refused_res = run_cli(
        ["--repo", str(repo), "--slug", "captures", "--delete-branch", "--json"]
    )
    assert refused_res.returncode == 1
    assert wt.exists()
    assert default_png.is_file()
    assert empty_png.is_file()
    assert (
        subprocess.run(
            [
                "git",
                "-C",
                str(repo),
                "show-ref",
                "--verify",
                "refs/heads/proto/captures",
            ],
            capture_output=True,
            check=False,
        ).returncode
        == 0
    )
    assert (
        subprocess.run(
            [
                "git",
                "-C",
                str(repo),
                "show-ref",
                "--verify",
                "refs/tags/archive/proto/captures",
            ],
            capture_output=True,
            check=False,
        ).returncode
        != 0
    )

    # Relocate captures to main checkout, leaving empty states/dark dir and node_modules in wt
    main_states = repo / ".agents" / "handoff" / "captures" / "states"
    (main_states / "dark").mkdir(parents=True)
    moved_default = main_states / "default.png"
    moved_empty = main_states / "dark" / "empty.png"
    default_png.rename(moved_default)
    empty_png.rename(moved_empty)
    assert (wt_states / "dark").is_dir()
    assert ignored_nm.is_file()

    ok_res = run_cli(
        ["--repo", str(repo), "--slug", "captures", "--delete-branch", "--json"]
    )
    assert ok_res.returncode == 0, ok_res.stderr
    assert json.loads(ok_res.stdout)["status"] == "archived"
    assert not wt.exists()
    assert (
        subprocess.run(
            [
                "git",
                "-C",
                str(repo),
                "show-ref",
                "--verify",
                "refs/tags/archive/proto/captures",
            ],
            capture_output=True,
            check=False,
        ).returncode
        == 0
    )
    assert (
        subprocess.run(
            [
                "git",
                "-C",
                str(repo),
                "show-ref",
                "--verify",
                "refs/heads/proto/captures",
            ],
            capture_output=True,
            check=False,
        ).returncode
        != 0
    )
    assert moved_default.read_bytes() == b"png-default"
    assert moved_empty.read_bytes() == b"png-empty"
