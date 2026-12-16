"""Tests for repository management scripts: gen_manifests, check_plugin, build_dist."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import zipfile

REPO_ROOT = Path(__file__).resolve().parents[2]
GEN_SCRIPT = REPO_ROOT / "scripts" / "gen_manifests.py"
CHECK_SCRIPT = REPO_ROOT / "scripts" / "check_plugin.py"
DIST_SCRIPT = REPO_ROOT / "scripts" / "build_dist.py"
CHECK_DIST_SCRIPT = REPO_ROOT / "scripts" / "check_dist.py"


def run_script(script: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(script), *args],
        capture_output=True,
        text=True,
        check=False,
    )


def make_plugin_json(
    repo: Path,
    *,
    name: str = "demo-plugin",
    version: str = "0.1.0",
    extra: dict[str, object] | None = None,
    include_category: bool = True,
) -> dict[str, object]:
    data: dict[str, object] = {
        "$schema": "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json",
        "name": name,
        "version": version,
        "description": "Demo GUI prototyping plugin.",
        "author": {"name": "hoshiori-dev", "url": "https://github.com/hoshiori-dev"},
        "homepage": f"https://github.com/hoshiori-dev/{name}",
        "repository": f"https://github.com/hoshiori-dev/{name}",
        "license": "Apache-2.0",
        "keywords": ["agent-plugins", "gui"],
    }
    if include_category:
        data["extensions"] = {
            "com.openai": {
                "interface": {
                    "displayName": "Demo Plugin",
                    "shortDescription": "Demo short description.",
                    "developerName": "hoshiori-dev",
                    "category": "Developer Tools",
                    "websiteURL": f"https://github.com/hoshiori-dev/{name}",
                }
            }
        }
    if extra:
        data.update(extra)
    (repo / "plugin.json").write_text(
        json.dumps(data, indent=2) + "\n", encoding="utf-8"
    )
    return data


def make_valid_repo(tmp_path: Path, *, with_script: bool = True) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir(parents=True)
    make_plugin_json(repo)
    (repo / "LICENSE").write_text("Apache License 2.0\n", encoding="utf-8")
    (repo / "README.md").write_text("# Demo Plugin\n", encoding="utf-8")
    (repo / "justfile").write_text(
        'default:\n    @just --list\n\nvalidate:\n    echo ok\n\nsecrets-commits range="":\n    echo "$1"\n',
        encoding="utf-8",
    )
    (repo / "AGENTS.md").write_text(
        "# Demo\n\nSee [README](README.md) and `justfile`.\nRun `just validate` and `just secrets-commits`.\n",
        encoding="utf-8",
    )

    internal_skill = repo / ".agents" / "skills" / "internal-helper"
    internal_skill.mkdir(parents=True)
    (internal_skill / "SKILL.md").write_text(
        '---\nname: internal-helper\ndescription: Internal helper.\nlicense: Apache-2.0\nmetadata:\n  internal: "true"\n---\n\n# Internal\n',
        encoding="utf-8",
    )

    skill_dir = repo / "skills" / "demo-skill"
    (skill_dir / "references").mkdir(parents=True)
    (skill_dir / "references" / "guide.md").write_text(
        "# Guide\n\nDetails.\n", encoding="utf-8"
    )

    compat_line = "compatibility: Requires Python 3.10+.\n" if with_script else ""
    script_ref = "Run [helper.py](scripts/helper.py).\n" if with_script else ""
    (skill_dir / "SKILL.md").write_text(
        "---\n"
        "name: demo-skill\n"
        "description: Builds demo prototypes. Not for production apps.\n"
        "license: Apache-2.0\n"
        f"{compat_line}"
        "---\n\n"
        "# Demo Skill\n\n"
        "Concise purpose paragraph.\n\n"
        "## Rules on every step\n\n"
        "- Follow rules.\n\n"
        "## Workflow\n\n"
        "Read [guide.md](references/guide.md) when details are needed.\n"
        f"{script_ref}\n"
        "## Gotchas\n\n"
        "- Watch out for edge cases.\n",
        encoding="utf-8",
    )

    if with_script:
        scripts_dir = skill_dir / "scripts"
        scripts_dir.mkdir(parents=True)
        script_path = scripts_dir / "helper.py"
        script_path.write_text(
            "#!/usr/bin/env -S uv run --script\n"
            "# /// script\n"
            '# requires-python = ">=3.10"\n'
            "# dependencies = []\n"
            "# ///\n"
            "import sys\n"
            'if __name__ == "__main__":\n'
            "    sys.exit(0)\n",
            encoding="utf-8",
        )
        os.chmod(script_path, 0o755)
        tests_dir = repo / "tests" / "scripts"
        tests_dir.mkdir(parents=True)
        (tests_dir / "test_helper.py").write_text("def test_ok():\n    assert True\n")

    (repo / "openspec" / "specs" / "skill" / "demo-skill").mkdir(parents=True)
    (repo / "openspec" / "specs" / "skill" / "spec.md").write_text(
        "# Tier 1\n", encoding="utf-8"
    )
    (repo / "openspec" / "specs" / "skill" / "demo-skill" / "spec.md").write_text(
        "# Tier 2\n", encoding="utf-8"
    )

    res = run_script(GEN_SCRIPT, "--repo", str(repo))
    assert res.returncode == 0, res.stderr
    return repo


# --- gen_manifests.py ---


def test_gen_manifests_help_and_list(tmp_path: Path) -> None:
    help_res = run_script(GEN_SCRIPT, "--help")
    assert help_res.returncode == 0
    assert "--check" in help_res.stdout

    repo = tmp_path / "repo"
    repo.mkdir()
    make_plugin_json(repo)
    list_res = run_script(GEN_SCRIPT, "--repo", str(repo), "--list")
    assert list_res.returncode == 0
    assert list_res.stdout.splitlines() == [
        ".agents/plugins/marketplace.json",
        ".claude-plugin/marketplace.json",
        ".claude-plugin/plugin.json",
    ]


def test_gen_manifests_generate_and_check_drift(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    make_plugin_json(repo)

    # Missing files fail --check
    missing_check = run_script(GEN_SCRIPT, "--repo", str(repo), "--check")
    assert missing_check.returncode == 1

    # Generate writes all 3 files without agents field
    gen_res = run_script(GEN_SCRIPT, "--repo", str(repo))
    assert gen_res.returncode == 0, gen_res.stderr

    claude_plugin = json.loads((repo / ".claude-plugin" / "plugin.json").read_text())
    assert "agents" not in claude_plugin
    assert claude_plugin["name"] == "demo-plugin"

    codex_mkt = json.loads(
        (repo / ".agents" / "plugins" / "marketplace.json").read_text()
    )
    assert codex_mkt["plugins"][0]["category"] == "Developer Tools"

    ok_check = run_script(GEN_SCRIPT, "--repo", str(repo), "--check")
    assert ok_check.returncode == 0

    # Mutating a generated file causes --check to fail
    (repo / ".claude-plugin" / "plugin.json").write_text(
        '{"name":"stale"}\n', encoding="utf-8"
    )
    stale_check = run_script(GEN_SCRIPT, "--repo", str(repo), "--check")
    assert stale_check.returncode == 1


def test_gen_manifests_rejects_bad_manifest_and_missing_repo(tmp_path: Path) -> None:
    missing = run_script(GEN_SCRIPT, "--repo", str(tmp_path / "nope"))
    assert missing.returncode == 2

    repo = tmp_path / "bad_repo"
    repo.mkdir()
    make_plugin_json(repo, extra={"unknownField": True})
    res = run_script(GEN_SCRIPT, "--repo", str(repo))
    assert res.returncode == 1

    repo2 = tmp_path / "no_cat"
    repo2.mkdir()
    make_plugin_json(repo2, include_category=False)
    res2 = run_script(GEN_SCRIPT, "--repo", str(repo2))
    assert res2.returncode == 1


# --- check_plugin.py ---


def test_check_plugin_help_and_valid_repo(tmp_path: Path) -> None:
    help_res = run_script(CHECK_SCRIPT, "--help")
    assert help_res.returncode == 0

    missing = run_script(CHECK_SCRIPT, "--repo", str(tmp_path / "does-not-exist"))
    assert missing.returncode == 2

    repo = make_valid_repo(tmp_path)
    res = run_script(CHECK_SCRIPT, "--repo", str(repo), "--json")
    assert res.returncode == 0, res.stderr + res.stdout
    data = json.loads(res.stdout)
    assert data["ok"] is True
    assert data["skills"] == ["demo-skill"]
    assert data["finding_count"] == 0


def test_check_plugin_rejects_bad_plugin_json_and_agents(tmp_path: Path) -> None:
    repo = make_valid_repo(tmp_path)
    make_plugin_json(repo, version="v1.0", extra={"bogus": 1})
    res = run_script(CHECK_SCRIPT, "--repo", str(repo), "--json")
    assert res.returncode == 1
    rules = {f["rule"] for f in json.loads(res.stdout)["findings"]}
    assert "plugin-manifest-keys" in rules
    assert "plugin-manifest-version" in rules

    # Portable-Floor-Only rejects agents in .claude-plugin/plugin.json
    repo2 = make_valid_repo(tmp_path / "r2")
    claude_path = repo2 / ".claude-plugin" / "plugin.json"
    claude_data = json.loads(claude_path.read_text())
    claude_data["agents"] = ["./agents/x.md"]
    claude_path.write_text(json.dumps(claude_data), encoding="utf-8")
    res2 = run_script(CHECK_SCRIPT, "--repo", str(repo2), "--json")
    assert res2.returncode == 1
    assert "portable-floor-only" in {
        f["rule"] for f in json.loads(res2.stdout)["findings"]
    }


def test_check_plugin_skill_rules_and_forbidden_tokens(tmp_path: Path) -> None:
    repo = make_valid_repo(tmp_path, with_script=False)
    skill_md = repo / "skills" / "demo-skill" / "SKILL.md"
    # Break multiple rules: missing Not for, compatibility without scripts, internal true,
    # missing ## Gotchas, link escape, forbidden tokens, unreferenced reference file.
    skill_md.write_text(
        "---\n"
        "name: wrong-name\n"
        "description: Too generic without negative boundary.\n"
        "license: MIT\n"
        "compatibility: should not be here\n"
        "metadata:\n"
        '  internal: "true"\n'
        "---\n\n"
        "No H1 here.\n\n"
        "## Rules on every step\n\n"
        "Read [escape](../../README.md) and ${PLUGIN_ROOT} and /home/user and harness-md.\n"
        "Use invoke_subagent and AskUserQuestion.\n",
        encoding="utf-8",
    )
    res = run_script(CHECK_SCRIPT, "--repo", str(repo), "--json")
    assert res.returncode == 1
    rules = {f["rule"] for f in json.loads(res.stdout)["findings"]}
    assert {
        "skill-name",
        "skill-description-not-for",
        "skill-license",
        "skill-compatibility-forbidden",
        "skill-shipped-internal",
        "skill-h1",
        "skill-gotchas-section",
        "skill-link-escape",
        "skill-unreferenced-asset",
        "skill-forbidden-token",
        "skill-forbidden-name",
    } <= rules


def test_check_plugin_script_hygiene_and_specs_and_agents(tmp_path: Path) -> None:
    repo = make_valid_repo(tmp_path, with_script=True)
    helper = repo / "skills" / "demo-skill" / "scripts" / "helper.py"
    os.chmod(helper, 0o644)
    helper.write_text(
        "#!/usr/bin/env python3\n"
        "import subprocess\n"
        "subprocess.run('ls', shell=True)\n"
        "val = input('x')\n",
        encoding="utf-8",
    )
    (repo / "tests" / "scripts" / "test_helper.py").unlink()
    (repo / "openspec" / "specs" / "skill" / "demo-skill" / "spec.md").unlink()
    (repo / "AGENTS.md").write_text(
        "# Demo\n\nBad [link](missing.md) and `skills/nope.md` and `just missing-recipe`.\n",
        encoding="utf-8",
    )
    (repo / ".agents" / "skills" / "internal-helper" / "SKILL.md").write_text(
        "---\nname: internal-helper\ndescription: missing internal flag\n---\n# Internal\n",
        encoding="utf-8",
    )

    res = run_script(CHECK_SCRIPT, "--repo", str(repo), "--json")
    assert res.returncode == 1
    rules = {f["rule"] for f in json.loads(res.stdout)["findings"]}
    assert {
        "script-executable",
        "script-shebang",
        "script-pep723",
        "script-no-shell-true",
        "script-no-input",
        "script-missing-test",
        "spec-tier2-missing",
        "agents-link-missing",
        "agents-path-missing",
        "agents-just-recipe",
        "internal-skill-marker",
    } <= rules


def test_check_plugin_rejects_unquoted_colon_in_yaml_scalar(tmp_path: Path) -> None:
    repo = make_valid_repo(tmp_path / "bad_yaml", with_script=False)
    skill_md = repo / "skills" / "demo-skill" / "SKILL.md"
    skill_md.write_text(
        "---\n"
        "name: demo-skill\n"
        "description: Builds prototypes: Stage 2 visual shell. Not for production apps.\n"
        "license: Apache-2.0\n"
        "---\n\n"
        "# Demo Skill\n\n"
        "Purpose.\n\n"
        "## Rules on every step\n\n"
        "Read [guide.md](references/guide.md) when needed.\n\n"
        "## Gotchas\n\n"
        "- None.\n",
        encoding="utf-8",
    )
    bad_res = run_script(CHECK_SCRIPT, "--repo", str(repo), "--json")
    assert bad_res.returncode == 1
    bad_rules = {f["rule"] for f in json.loads(bad_res.stdout)["findings"]}
    assert "skill-frontmatter-yaml" in bad_rules

    # Folded block scalar >- allows ': ' safely
    skill_md.write_text(
        "---\n"
        "name: demo-skill\n"
        "description: >-\n"
        "  Builds prototypes: Stage 2 visual shell. Not for production apps.\n"
        "license: Apache-2.0\n"
        "---\n\n"
        "# Demo Skill\n\n"
        "Purpose.\n\n"
        "## Rules on every step\n\n"
        "Read [guide.md](references/guide.md) when needed.\n\n"
        "## Gotchas\n\n"
        "- None.\n",
        encoding="utf-8",
    )
    ok_res = run_script(CHECK_SCRIPT, "--repo", str(repo), "--json")
    assert ok_res.returncode == 0, ok_res.stdout + ok_res.stderr


# --- build_dist.py ---


def test_build_dist_deterministic_and_strict_allowlist(tmp_path: Path) -> None:
    help_res = run_script(DIST_SCRIPT, "--help")
    assert help_res.returncode == 0

    repo = make_valid_repo(tmp_path, with_script=True)
    # Add files that MUST be excluded from distribution archives
    script_dir = repo / "skills" / "demo-skill" / "scripts"
    (script_dir / "__pycache__").mkdir()
    (script_dir / "__pycache__" / "helper.cpython-312.pyc").write_bytes(b"\x00\x01")
    (script_dir / "junk.pyc").write_bytes(b"\x00")
    (script_dir / "test_inline.py").write_text("assert True\n", encoding="utf-8")
    (script_dir / "inline_test.py").write_text("assert True\n", encoding="utf-8")

    out1 = tmp_path / "out1"
    out2 = tmp_path / "out2"
    r1 = run_script(
        DIST_SCRIPT,
        "--repo",
        str(repo),
        "--out-dir",
        str(out1),
        "--tag",
        "v0.1.0",
        "--json",
    )
    r2 = run_script(
        DIST_SCRIPT,
        "--repo",
        str(repo),
        "--out-dir",
        str(out2),
        "--tag",
        "v0.1.0",
        "--json",
    )
    assert r1.returncode == 0, r1.stderr
    assert r2.returncode == 0, r2.stderr

    zip1 = out1 / "demo-plugin-0.1.0.zip"
    zip2 = out2 / "demo-plugin-0.1.0.zip"
    tar1 = out1 / "demo-plugin-0.1.0.tar.gz"
    tar2 = out2 / "demo-plugin-0.1.0.tar.gz"
    sha1 = out1 / "demo-plugin-0.1.0.sha256"

    # Byte-for-byte determinism across independent invocations
    assert zip1.read_bytes() == zip2.read_bytes()
    assert tar1.read_bytes() == tar2.read_bytes()

    with zipfile.ZipFile(zip1, "r") as zf:
        names = zf.namelist()
        assert "demo-plugin/plugin.json" in names
        assert "demo-plugin/LICENSE" in names
        assert "demo-plugin/README.md" in names
        assert "demo-plugin/.claude-plugin/plugin.json" in names
        assert "demo-plugin/.claude-plugin/marketplace.json" in names
        assert "demo-plugin/.agents/plugins/marketplace.json" in names
        assert "demo-plugin/skills/demo-skill/SKILL.md" in names
        assert "demo-plugin/skills/demo-skill/scripts/helper.py" in names
        # Excluded non-allowlist and test/cache paths
        assert not any(
            "AGENTS.md" in n or "tests/" in n or ".agents/skills" in n for n in names
        )
        assert not any(
            "__pycache__" in n
            or n.endswith(".pyc")
            or "test_inline" in n
            or "inline_test" in n
            for n in names
        )
        helper_info = zf.getinfo("demo-plugin/skills/demo-skill/scripts/helper.py")
        assert helper_info.date_time == (2020, 1, 1, 0, 0, 0)
        assert ((helper_info.external_attr >> 16) & 0o111) != 0

    with tarfile.open(tar1, "r:gz") as tf:
        tar_names = tf.getnames()
        assert "demo-plugin/skills/demo-skill/scripts/helper.py" in tar_names
        helper_ti = tf.getmember("demo-plugin/skills/demo-skill/scripts/helper.py")
        assert helper_ti.mode == 0o755

    # Verify .sha256 contents match actual file digests
    sha_lines = sha1.read_text(encoding="utf-8").splitlines()
    assert len(sha_lines) == 2
    for line in sha_lines:
        digest, fname = line.split("  ", 1)
        actual = hashlib.sha256((out1 / fname).read_bytes()).hexdigest()
        assert digest == actual


def test_build_dist_tag_and_missing_file_errors(tmp_path: Path) -> None:
    repo = make_valid_repo(tmp_path)
    bad_tag = run_script(DIST_SCRIPT, "--repo", str(repo), "--tag", "not-a-tag")
    assert bad_tag.returncode == 2

    mismatch_tag = run_script(DIST_SCRIPT, "--repo", str(repo), "--tag", "v9.9.9")
    assert mismatch_tag.returncode == 1

    (repo / "LICENSE").unlink()
    missing_license = run_script(DIST_SCRIPT, "--repo", str(repo))
    assert missing_license.returncode == 1


def test_optional_readme_zh_packaging_and_link_validation(tmp_path: Path) -> None:
    repo = make_valid_repo(tmp_path, with_script=True)
    (repo / "README.md").write_text(
        "# Demo Plugin\n\n[简体中文](README.zh.md) · [LICENSE](LICENSE)\n",
        encoding="utf-8",
    )
    (repo / "README.zh.md").write_text(
        "# 示例插件\n\n[English](README.md) · [Skill](skills/demo-skill/SKILL.md)\n",
        encoding="utf-8",
    )

    assert run_script(CHECK_SCRIPT, "--repo", str(repo)).returncode == 0
    out_dir = tmp_path / "dist_out"
    build_ok = run_script(
        DIST_SCRIPT, "--repo", str(repo), "--out-dir", str(out_dir), "--json"
    )
    assert build_ok.returncode == 0, build_ok.stderr
    assert "README.zh.md" in json.loads(build_ok.stdout)["files"]

    with zipfile.ZipFile(out_dir / "demo-plugin-0.1.0.zip", "r") as zf:
        assert "demo-plugin/README.zh.md" in zf.namelist()
    with tarfile.open(out_dir / "demo-plugin-0.1.0.tar.gz", "r:gz") as tf:
        assert "demo-plugin/README.zh.md" in tf.getnames()

    dist_ok = run_script(
        CHECK_DIST_SCRIPT, "--repo", str(repo), "--dist-dir", str(out_dir), "--json"
    )
    assert dist_ok.returncode == 0, dist_ok.stdout + dist_ok.stderr
    assert json.loads(dist_ok.stdout)["ok"] is True

    # Broken internal link in README.zh.md must be caught by check_dist.py
    (repo / "README.zh.md").write_text(
        "# 示例插件\n\n参见 [AGENTS](AGENTS.md)。\n", encoding="utf-8"
    )
    assert (
        run_script(
            DIST_SCRIPT, "--repo", str(repo), "--out-dir", str(out_dir)
        ).returncode
        == 0
    )
    bad_zh = run_script(
        CHECK_DIST_SCRIPT, "--repo", str(repo), "--dist-dir", str(out_dir), "--json"
    )
    assert bad_zh.returncode == 1
    findings = json.loads(bad_zh.stdout)["findings"]
    assert any(
        f["rule"] == "readme-broken-link" and "README.zh.md:" in f["target"]
        for f in findings
    )

    # Symlinked README.zh.md must be rejected by both build_dist.py and check_plugin.py
    (repo / "README.zh.md").unlink()
    (repo / "README.zh.md").symlink_to(repo / "README.md")
    assert run_script(DIST_SCRIPT, "--repo", str(repo)).returncode == 1
    sym_check = run_script(CHECK_SCRIPT, "--repo", str(repo), "--json")
    assert sym_check.returncode == 1
    assert "payload-symlink" in {
        f["rule"] for f in json.loads(sym_check.stdout)["findings"]
    }
