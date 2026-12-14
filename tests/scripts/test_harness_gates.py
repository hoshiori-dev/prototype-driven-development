"""Tests for client registry, isolation gates, check_dist, check_version, release_plan, and internal-skill markers."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import zipfile

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from semver import compare_semver, is_prerelease, parse_semver  # noqa: E402
from test_repo_scripts import make_valid_repo, run_script  # noqa: E402

CHECK_SCRIPT = SCRIPTS_DIR / "check_plugin.py"
DIST_SCRIPT = SCRIPTS_DIR / "build_dist.py"
CHECK_DIST_SCRIPT = SCRIPTS_DIR / "check_dist.py"
GEN_SCRIPT = SCRIPTS_DIR / "gen_manifests.py"
CHECK_VERSION_SCRIPT = SCRIPTS_DIR / "check_version.py"
RELEASE_PLAN_SCRIPT = SCRIPTS_DIR / "release_plan.py"
MARK_INTERNAL_SCRIPT = SCRIPTS_DIR / "mark_internal_skills.py"


def git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
    )


def init_git_repo(repo: Path) -> str:
    git(repo, "init", "-b", "main")
    git(repo, "config", "user.name", "Test User")
    git(repo, "config", "user.email", "test@example.com")
    git(repo, "add", "-A")
    git(repo, "commit", "-m", "chore: initial commit")
    return git(repo, "rev-parse", "HEAD").stdout.strip()


def add_specs_and_manifests(repo: Path) -> None:
    (repo / "openspec" / "specs" / "skill" / "demo-skill").mkdir(
        parents=True, exist_ok=True
    )
    (repo / "openspec" / "specs" / "skill" / "spec.md").write_text(
        "# Tier 1\n", encoding="utf-8"
    )
    (repo / "openspec" / "specs" / "skill" / "demo-skill" / "spec.md").write_text(
        "# Tier 2\n", encoding="utf-8"
    )
    res = run_script(GEN_SCRIPT, "--repo", str(repo))
    assert res.returncode == 0, res.stderr


def test_footprint_cli_and_unknown_client() -> None:
    for cid, expected in (
        ("claude-code", ".claude-plugin/plugin.json"),
        ("codex", ".agents/plugins/marketplace.json"),
        ("antigravity", None),
    ):
        res = run_script(
            CHECK_SCRIPT, "--repo", str(REPO_ROOT), "--footprint", cid, "--json"
        )
        assert res.returncode == 0, res.stderr
        data = json.loads(res.stdout)
        assert data["client"] == cid
        if expected is not None:
            assert expected in data["paths"]
        else:
            assert data["paths"] == []

    bad = run_script(CHECK_SCRIPT, "--repo", str(REPO_ROOT), "--footprint", "unknown")
    assert bad.returncode == 2


def test_check_plugin_new_isolation_gates(tmp_path: Path) -> None:
    repo = make_valid_repo(tmp_path, with_script=True)
    add_specs_and_manifests(repo)

    # 1. Skill name collision between .agents/skills/ and skills/
    colliding = repo / ".agents" / "skills" / "demo-skill"
    colliding.mkdir(parents=True)
    (colliding / "SKILL.md").write_text(
        '---\nname: demo-skill\ndescription: Colliding.\nlicense: Apache-2.0\nmetadata:\n  internal: "true"\n---\n# Collide\n',
        encoding="utf-8",
    )
    res = run_script(CHECK_SCRIPT, "--repo", str(repo), "--json")
    assert res.returncode == 1
    rules = {f["rule"] for f in json.loads(res.stdout)["findings"]}
    assert "skill-name-collision" in rules
    (colliding / "SKILL.md").unlink()
    colliding.rmdir()

    # 2. Unexpected com.* dir, root agents/ dir, and competing CLAUDE.md
    (repo / "com.example").mkdir()
    (repo / "agents").mkdir()
    (repo / "CLAUDE.md").write_text("# Competing\n", encoding="utf-8")
    res = run_script(CHECK_SCRIPT, "--repo", str(repo), "--json")
    assert res.returncode == 1
    rules = {f["rule"] for f in json.loads(res.stdout)["findings"]}
    assert {
        "unexpected-client-dir",
        "unexpected-root-agents",
        "competing-claude-md",
    } <= rules
    (repo / "com.example").rmdir()
    (repo / "agents").rmdir()
    (repo / "CLAUDE.md").unlink()

    # 3. Cross-skill script path forbidden in SKILL.md
    skill_md = repo / "skills" / "demo-skill" / "SKILL.md"
    orig_text = skill_md.read_text(encoding="utf-8")
    skill_md.write_text(
        orig_text + "\nRun `../other-skill/scripts/leak.py`.\n",
        encoding="utf-8",
    )
    res = run_script(CHECK_SCRIPT, "--repo", str(repo), "--json")
    assert res.returncode == 1
    rules = {f["rule"] for f in json.loads(res.stdout)["findings"]}
    assert "cross-skill-script-path" in rules
    skill_md.write_text(orig_text, encoding="utf-8")

    # 4. Symlink inside skills/ rejected
    secret_outside = tmp_path / "outside.txt"
    secret_outside.write_text("outside", encoding="utf-8")
    symlink_path = repo / "skills" / "demo-skill" / "references" / "leak.md"
    os.symlink(secret_outside, symlink_path)
    res = run_script(CHECK_SCRIPT, "--repo", str(repo), "--json")
    assert res.returncode == 1
    rules = {f["rule"] for f in json.loads(res.stdout)["findings"]}
    assert "payload-symlink" in rules


def test_check_dist_pass_and_failures(tmp_path: Path) -> None:
    repo = make_valid_repo(tmp_path, with_script=True)
    add_specs_and_manifests(repo)
    (repo / "README.md").write_text(
        "# Demo Plugin\n\nSee [LICENSE](LICENSE) and [docs](https://example.com).\n",
        encoding="utf-8",
    )

    build = run_script(DIST_SCRIPT, "--repo", str(repo))
    assert build.returncode == 0, build.stderr

    ok = run_script(CHECK_DIST_SCRIPT, "--repo", str(repo), "--json")
    assert ok.returncode == 0, ok.stderr
    assert json.loads(ok.stdout)["ok"] is True

    # Tamper .sha256
    sha_path = repo / "dist" / "demo-plugin-0.1.0.sha256"
    orig_sha = sha_path.read_text(encoding="utf-8")
    sha_path.write_text("0" * 64 + "  demo-plugin-0.1.0.zip\n", encoding="utf-8")
    bad_sha = run_script(CHECK_DIST_SCRIPT, "--repo", str(repo), "--json")
    assert bad_sha.returncode == 1
    assert "dist-sha-mismatch" in {
        f["rule"] for f in json.loads(bad_sha.stdout)["findings"]
    }
    sha_path.write_text(orig_sha, encoding="utf-8")

    # Broken packaged README link to excluded internal file
    (repo / "README.md").write_text(
        "# Demo Plugin\n\nSee [AGENTS](AGENTS.md).\n", encoding="utf-8"
    )
    assert run_script(DIST_SCRIPT, "--repo", str(repo)).returncode == 0
    bad_readme = run_script(CHECK_DIST_SCRIPT, "--repo", str(repo), "--json")
    assert bad_readme.returncode == 1
    assert "readme-broken-link" in {
        f["rule"] for f in json.loads(bad_readme.stdout)["findings"]
    }

    # Forbidden file or symlink injected into zip
    zip_path = repo / "dist" / "demo-plugin-0.1.0.zip"
    with zipfile.ZipFile(zip_path, "a") as zf:
        zf.writestr("demo-plugin/scripts/secret.py", "print('leak')\n")
        zf.writestr("demo-plugin/skills/../escape.txt", "bad\n")
    bad_zip = run_script(CHECK_DIST_SCRIPT, "--repo", str(repo), "--json")
    assert bad_zip.returncode == 1
    rules = {f["rule"] for f in json.loads(bad_zip.stdout)["findings"]}
    assert "archive-forbidden-entry" in rules
    assert "archive-path-traversal" in rules


def test_semver_precedence_and_version_release_gates(tmp_path: Path) -> None:
    assert parse_semver("0.2.0-rc.1") is not None
    assert parse_semver("v0.2.0") is None
    assert parse_semver("01.0.0") is None
    assert is_prerelease("1.0.0-rc.1") is True
    assert is_prerelease("1.0.0") is False
    assert compare_semver("0.2.0-rc.1", "0.2.0") < 0
    assert compare_semver("0.10.0", "0.2.0") > 0
    assert compare_semver("1.0.0-alpha.1", "1.0.0-alpha.beta") < 0

    repo = make_valid_repo(tmp_path, with_script=False)
    c1 = init_git_repo(repo)
    git(repo, "tag", "v0.1.0")

    # Unchanged version on dispatch -> should_release=false; check_version -> ok
    assert (
        run_script(CHECK_VERSION_SCRIPT, "--repo", str(repo), "--base", c1).returncode
        == 0
    )
    disp_same = run_script(
        RELEASE_PLAN_SCRIPT, "--repo", str(repo), "--dispatch", "--json"
    )
    assert disp_same.returncode == 0
    assert json.loads(disp_same.stdout)["should_release"] is False

    # Bump to prerelease 0.2.0-rc.1
    plugin_json = repo / "plugin.json"
    data = json.loads(plugin_json.read_text(encoding="utf-8"))
    data["version"] = "0.2.0-rc.1"
    plugin_json.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    git(repo, "add", "plugin.json")
    git(repo, "commit", "-m", "chore: bump to 0.2.0-rc.1")

    gh_out = tmp_path / "gh_output.txt"
    plan_bump = run_script(
        RELEASE_PLAN_SCRIPT,
        "--repo",
        str(repo),
        "--before",
        c1,
        "--github-output",
        str(gh_out),
        "--json",
    )
    assert plan_bump.returncode == 0, plan_bump.stderr
    plan = json.loads(plan_bump.stdout)
    assert plan["should_release"] is True
    assert plan["prerelease"] is True
    assert plan["tag"] == "v0.2.0-rc.1"
    out_text = gh_out.read_text(encoding="utf-8")
    assert "should_release=true\n" in out_text
    assert "prerelease=true\n" in out_text

    # Downgrade below v0.1.0 -> check_version & release_plan fail with exit 1
    data["version"] = "0.0.9"
    plugin_json.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    git(repo, "add", "plugin.json")
    git(repo, "commit", "-m", "chore: downgrade test")

    assert (
        run_script(CHECK_VERSION_SCRIPT, "--repo", str(repo), "--base", c1).returncode
        == 1
    )
    assert (
        run_script(RELEASE_PLAN_SCRIPT, "--repo", str(repo), "--before", c1).returncode
        == 1
    )


def test_mark_internal_skills_check_and_idempotent_write(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    skill_md = repo / ".agents" / "skills" / "openspec-sync" / "SKILL.md"
    skill_md.parent.mkdir(parents=True)
    skill_md.write_text(
        "---\nname: openspec-sync\ndescription: Syncs specs.\n---\n\n# Sync\n\nBody.\n",
        encoding="utf-8",
    )

    chk1 = run_script(MARK_INTERNAL_SCRIPT, "--repo", str(repo), "--check", "--json")
    assert chk1.returncode == 1
    assert ".agents/skills/openspec-sync/SKILL.md" in json.loads(chk1.stdout)["missing"]

    apply1 = run_script(MARK_INTERNAL_SCRIPT, "--repo", str(repo), "--json")
    assert apply1.returncode == 0, apply1.stderr
    assert json.loads(apply1.stdout)["updated"] == [
        ".agents/skills/openspec-sync/SKILL.md"
    ]

    # Second write is idempotent
    apply2 = run_script(MARK_INTERNAL_SCRIPT, "--repo", str(repo), "--json")
    assert apply2.returncode == 0
    assert json.loads(apply2.stdout)["updated"] == []

    chk2 = run_script(MARK_INTERNAL_SCRIPT, "--repo", str(repo), "--check")
    assert chk2.returncode == 0
    assert "# Sync\n\nBody.\n" in skill_md.read_text(encoding="utf-8")


def test_release_plan_and_check_version_bootstrap_guard(tmp_path: Path) -> None:
    repo = tmp_path / "bootstrap"
    repo.mkdir()
    (repo / "README.md").write_text("# Init\n", encoding="utf-8")
    c0 = init_git_repo(repo)

    (repo / "plugin.json").write_text(
        json.dumps({"name": "demo", "version": "0.1.0"}, indent=2) + "\n",
        encoding="utf-8",
    )
    git(repo, "add", "plugin.json")
    git(repo, "commit", "-m", "feat: add plugin.json")

    chk = run_script(CHECK_VERSION_SCRIPT, "--repo", str(repo), "--base", c0, "--json")
    assert chk.returncode == 0, chk.stderr
    assert json.loads(chk.stdout)["ok"] is True

    plan = run_script(
        RELEASE_PLAN_SCRIPT, "--repo", str(repo), "--before", c0, "--json"
    )
    assert plan.returncode == 0, plan.stderr
    data = json.loads(plan.stdout)
    assert data["should_release"] is False
    assert "initial plugin.json introduction" in data["reason"]
    assert parse_semver("1.2.3\n") is None
    assert parse_semver("1.2.3+build.7") is None
