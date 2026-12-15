"""Unit tests for skills/gui-prototype/scripts/proto_worktree.py."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "skills" / "gui-prototype" / "scripts" / "proto_worktree.py"


def run_cli(
    args: list[str],
    python_bin: str | None = None,
) -> subprocess.CompletedProcess[str]:
    """Execute proto_worktree.py via the selected Python interpreter."""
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


def test_help_and_examples() -> None:
    res = run_cli(["--help"])
    assert res.returncode == 0
    assert "Examples:" in res.stdout
    assert "proto_worktree.py create" in res.stdout

    if Path("/usr/bin/python3").exists():
        res_sys = run_cli(["--help"], python_bin="/usr/bin/python3")
        assert res_sys.returncode == 0


def test_exit_2_invalid_repo_and_slug(tmp_path: Path) -> None:
    non_git = tmp_path / "plain-dir"
    non_git.mkdir()

    # Relative --repo
    res = run_cli(["create", "--repo", "relative/path", "--slug", "demo"])
    assert res.returncode == 2

    # Non-git --repo
    res = run_cli(["create", "--repo", str(non_git), "--slug", "demo"])
    assert res.returncode == 2

    repo = tmp_path / "app"
    init_git_repo(repo)

    bad_slugs = [
        "BadUpper",
        "double--hyphen",
        "-leading",
        "trailing-",
        "has_underscore",
        "a" * 65,
    ]
    for slug in bad_slugs:
        res_slug = run_cli(["create", "--repo", str(repo), "--slug", slug])
        assert res_slug.returncode == 2, f"Expected exit 2 for slug {slug!r}"


def test_exit_2_path_traversal_and_overlap(tmp_path: Path) -> None:
    repo = tmp_path / "app"
    init_git_repo(repo)

    # Relative --path
    res_rel = run_cli(
        ["create", "--repo", str(repo), "--slug", "demo", "--path", "rel-wt"]
    )
    assert res_rel.returncode == 2

    # Traversal '..' in raw --path
    res_dotdot = run_cli(
        [
            "create",
            "--repo",
            str(repo),
            "--slug",
            "demo",
            "--path",
            f"{tmp_path}/x/../demo-wt",
        ]
    )
    assert res_dotdot.returncode == 2

    # Equal to --repo
    res_eq = run_cli(
        ["create", "--repo", str(repo), "--slug", "demo", "--path", str(repo)]
    )
    assert res_eq.returncode == 2

    # Inside --repo
    res_in = run_cli(
        [
            "create",
            "--repo",
            str(repo),
            "--slug",
            "demo",
            "--path",
            str(repo / "nested"),
        ]
    )
    assert res_in.returncode == 2

    # Enclosing --repo
    res_parent = run_cli(
        ["create", "--repo", str(repo), "--slug", "demo", "--path", str(tmp_path)]
    )
    assert res_parent.returncode == 2

    # Symlink escape outside parent
    outside = tmp_path / "outside"
    outside.mkdir()
    wt_parent = tmp_path / "wt-parent"
    wt_parent.mkdir()
    escaping_link = wt_parent / "escape"
    os.symlink(outside, escaping_link)
    res_sym = run_cli(
        ["create", "--repo", str(repo), "--slug", "demo", "--path", str(escaping_link)]
    )
    assert res_sym.returncode == 2


def test_create_idempotent_and_conflict(tmp_path: Path) -> None:
    repo = tmp_path / "app"
    init_git_repo(repo)

    # Default path creation
    res1 = run_cli(["create", "--repo", str(repo), "--slug", "checkout-v2", "--json"])
    assert res1.returncode == 0, res1.stderr
    data1 = json.loads(res1.stdout)
    expected_wt = tmp_path / "app-proto-checkout-v2"
    assert data1["status"] == "created"
    assert data1["branch"] == "proto/checkout-v2"
    assert Path(data1["worktree_path"]) == expected_wt.resolve()
    assert (expected_wt / "README.md").is_file()

    # Idempotent re-run at same path
    res2 = run_cli(["create", "--repo", str(repo), "--slug", "checkout-v2", "--json"])
    assert res2.returncode == 0
    data2 = json.loads(res2.stdout)
    assert data2["status"] == "existing"

    # Different path -> exit 1
    other_wt = tmp_path / "other-location"
    res3 = run_cli(
        [
            "create",
            "--repo",
            str(repo),
            "--slug",
            "checkout-v2",
            "--path",
            str(other_wt),
            "--json",
        ]
    )
    assert res3.returncode == 1
    assert "Fix:" in res3.stderr

    # Non-empty target path -> exit 1
    occupied = tmp_path / "occupied"
    occupied.mkdir()
    (occupied / "blocker.txt").write_text("hi", encoding="utf-8")
    res4 = run_cli(
        ["create", "--repo", str(repo), "--slug", "fresh-slug", "--path", str(occupied)]
    )
    assert res4.returncode == 1
    assert "non-empty" in res4.stderr

    # Attach existing branch without worktree
    subprocess.run(
        ["git", "-C", str(repo), "branch", "proto/preexisting"],
        check=True,
        capture_output=True,
    )
    res5 = run_cli(["create", "--repo", str(repo), "--slug", "preexisting", "--json"])
    assert res5.returncode == 0
    data5 = json.loads(res5.stdout)
    assert data5["status"] == "created"
    assert data5["branch_created"] is False


def test_status_commits_and_checkpoints(tmp_path: Path) -> None:
    repo = tmp_path / "app"
    init_git_repo(repo)

    run_cli(["create", "--repo", str(repo), "--slug", "ui-spike", "--json"])
    wt = tmp_path / "app-proto-ui-spike"

    # Initial status: clean, no checkpoint
    st1 = run_cli(["status", "--repo", str(repo), "--slug", "ui-spike", "--json"])
    assert st1.returncode == 0
    d1 = json.loads(st1.stdout)
    assert d1["branch"] == "proto/ui-spike"
    assert d1["clean"] is True
    assert d1["dirty_count"] == 0
    assert d1["latest_commit"]["subject"] == "chore: initial commit"
    assert d1["latest_checkpoint"] is None

    # Make checkpoint commit, then regular commit, then dirty file
    (wt / "proto.txt").write_text("v1\n", encoding="utf-8")
    subprocess.run(
        ["git", "-C", str(wt), "add", "proto.txt"], check=True, capture_output=True
    )
    subprocess.run(
        ["git", "-C", str(wt), "commit", "-m", "checkpoint: stage-2 visual baseline"],
        check=True,
        capture_output=True,
    )
    (wt / "notes.txt").write_text("followup\n", encoding="utf-8")
    subprocess.run(
        ["git", "-C", str(wt), "add", "notes.txt"], check=True, capture_output=True
    )
    subprocess.run(
        ["git", "-C", str(wt), "commit", "-m", "wip: notes"],
        check=True,
        capture_output=True,
    )
    (wt / "dirty.txt").write_text("uncommitted\n", encoding="utf-8")

    # Also test omitting --slug when unambiguous
    st2 = run_cli(["status", "--repo", str(repo), "--json"])
    assert st2.returncode == 0
    d2 = json.loads(st2.stdout)
    assert d2["clean"] is False
    assert d2["dirty_count"] == 1
    assert d2["latest_commit"]["subject"] == "wip: notes"
    assert d2["latest_checkpoint"] == "checkpoint: stage-2 visual baseline"

    # Untracked files remain reported even when status.showUntrackedFiles=no
    subprocess.run(
        ["git", "-C", str(repo), "config", "status.showUntrackedFiles", "no"],
        check=True,
        capture_output=True,
    )
    st3 = run_cli(["status", "--repo", str(repo), "--slug", "ui-spike", "--json"])
    assert st3.returncode == 0
    d3 = json.loads(st3.stdout)
    assert d3["clean"] is False
    assert d3["dirty_count"] == 1


def test_list_truncation_full_and_output(tmp_path: Path) -> None:
    repo = tmp_path / "app"
    init_git_repo(repo)

    # Create many proto/* branches to exceed 10,000 chars in list output
    for i in range(95):
        slug = f"proto-branch-long-identifier-{i:03d}-example"
        subprocess.run(
            ["git", "-C", str(repo), "branch", f"proto/{slug}"],
            check=True,
            capture_output=True,
        )

    res_trunc = run_cli(["list", "--repo", str(repo), "--json"])
    assert res_trunc.returncode == 0
    assert len(res_trunc.stdout) <= 10_050
    parsed_trunc = json.loads(res_trunc.stdout)
    assert parsed_trunc["truncated"] is True
    assert parsed_trunc["total_count"] == 95
    assert parsed_trunc["shown_count"] < 95

    out_file = tmp_path / "list-full.json"
    res_full = run_cli(
        ["list", "--repo", str(repo), "--json", "--full", "--output", str(out_file)]
    )
    assert res_full.returncode == 0
    assert len(res_full.stdout) > 10_000
    parsed_full = json.loads(res_full.stdout)
    assert parsed_full["count"] == 95
    assert len(parsed_full["items"]) == 95
    assert json.loads(out_file.read_text(encoding="utf-8"))["count"] == 95
