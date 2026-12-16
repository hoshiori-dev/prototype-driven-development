#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Validate plugin manifest, shipped skills, scripts, specs, and repo harness."""

from __future__ import annotations

import argparse
import ast
from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
import re
import stat
import sys

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from clients import all_generated_files, client_by_id, client_footprint  # noqa: E402
from semver import SEMVER_RE  # noqa: E402

SCHEMA_URL = "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json"
VENDORED_SCHEMA_REL = "scripts/schemas/agent-plugins/1.0.0/plugin.schema.json"
PORTABLE_NAME_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]*[a-z0-9])?$")
SKILL_NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
CROSS_SKILL_SCRIPT_RE = re.compile(r"\.\./[a-z0-9-]+/scripts/")
ALLOWED_TOP_KEYS = frozenset(
    {
        "$schema",
        "name",
        "version",
        "description",
        "author",
        "homepage",
        "repository",
        "license",
        "keywords",
        "extensions",
    }
)
ALLOWED_AUTHOR_KEYS = frozenset({"name", "email", "url"})
LINK_RE = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
CODE_SPAN_RE = re.compile(r"`([^`\n]+)`")
JUST_RECIPE_MENTION_RE = re.compile(r"`just ([a-z][a-z0-9-]*)")
JUSTFILE_RECIPE_RE = re.compile(r"^([a-z][a-z0-9-]*)(?:\s+[^:]*)?:(?!=)")
FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})")

FORBIDDEN_EXACT = (
    "${PLUGIN_ROOT}",
    "/home/",
    "/Users/",
    "/workspaces/",
    "invoke_subagent",
    "ask_question",
    "AskUserQuestion",
    "Agent(",
)
FORBIDDEN_CASE_INSENSITIVE = ("harness-md", "superpowers")


@dataclass
class Finding:
    file: str
    rule: str
    message: str
    fix: str
    line: int | None = None


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="check_plugin.py",
        description="Validate plugin.json, shipped skills, scripts, specs, and AGENTS.md.",
        epilog=(
            "Examples:\n"
            "  scripts/check_plugin.py\n"
            "  scripts/check_plugin.py --repo /path/to/repo --json"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--repo",
        default=".",
        help="Repository root to validate (default: current directory).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON output on stdout.",
    )
    parser.add_argument(
        "--footprint",
        default=None,
        help="Print repository paths owned by a target client (claude-code | codex | antigravity) and exit.",
    )
    return parser.parse_args(argv)


def _is_quoted(val: str) -> bool:
    return len(val) >= 2 and (
        (val[0] == '"' and val[-1] == '"') or (val[0] == "'" and val[-1] == "'")
    )


def _unquote(val: str) -> str:
    val = val.strip()
    if _is_quoted(val):
        return val[1:-1]
    return val


def find_unquoted_colon_scalars(text: str) -> list[tuple[int, str]]:
    """Return (1-based line, key) for YAML frontmatter plain scalars containing ': '."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return []

    end_idx: int | None = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        return []

    errors: list[tuple[int, str]] = []
    i = 1
    while i < end_idx:
        raw = lines[i]
        stripped = raw.strip()
        if (
            not stripped
            or stripped.startswith("#")
            or raw.startswith((" ", "\t"))
            or ":" not in raw
        ):
            i += 1
            continue

        key, rest = raw.split(":", 1)
        key = key.strip()
        val = rest.strip()

        if val in {"|", "|-", ">", ">-"}:
            j = i + 1
            while j < end_idx and (
                lines[j].strip() == "" or lines[j].startswith((" ", "\t"))
            ):
                j += 1
            i = j
            continue

        if val == "":
            j = i + 1
            while j < end_idx:
                nxt = lines[j]
                nxt_strip = nxt.strip()
                if not nxt_strip or nxt_strip.startswith("#"):
                    j += 1
                    continue
                if nxt.startswith((" ", "\t")) and ":" in nxt_strip:
                    nkey, nval = nxt_strip.split(":", 1)
                    nval = nval.strip()
                    if not _is_quoted(nval) and (": " in nval or nval.endswith(":")):
                        errors.append((j + 1, f"{key}.{nkey.strip()}"))
                    j += 1
                    continue
                break
            i = j
            continue

        if not _is_quoted(val) and (": " in val or val.endswith(":")):
            errors.append((i + 1, key))
        i += 1

    return errors


def parse_frontmatter(text: str) -> tuple[dict[str, object] | None, str]:
    """Parse minimal YAML frontmatter (scalars, block scalars, 2-space nested maps)."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, text

    end_idx: int | None = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        return None, text

    fm_lines = lines[1:end_idx]
    body = "\n".join(lines[end_idx + 1 :])
    data: dict[str, object] = {}
    i = 0
    while i < len(fm_lines):
        raw = fm_lines[i]
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            i += 1
            continue
        if raw.startswith((" ", "\t")):
            i += 1
            continue
        if ":" not in raw:
            i += 1
            continue

        key, rest = raw.split(":", 1)
        key = key.strip()
        val = rest.strip()

        if val in {"|", "|-", ">", ">-"}:
            block: list[str] = []
            j = i + 1
            while j < len(fm_lines):
                nxt = fm_lines[j]
                if nxt.strip() == "":
                    block.append("")
                    j += 1
                    continue
                if nxt.startswith((" ", "\t")):
                    block.append(nxt.lstrip())
                    j += 1
                    continue
                break
            joiner = " " if val.startswith(">") else "\n"
            data[key] = joiner.join(block).strip()
            i = j
            continue

        if val == "":
            nested: dict[str, str] = {}
            j = i + 1
            while j < len(fm_lines):
                nxt = fm_lines[j]
                nxt_strip = nxt.strip()
                if not nxt_strip or nxt_strip.startswith("#"):
                    j += 1
                    continue
                if nxt.startswith((" ", "\t")) and ":" in nxt_strip:
                    nkey, nval = nxt_strip.split(":", 1)
                    nested[nkey.strip()] = _unquote(nval)
                    j += 1
                    continue
                break
            data[key] = nested if nested else ""
            i = j
            continue

        data[key] = _unquote(val)
        i += 1

    return data, body


def strip_fenced_lines(text: str) -> list[tuple[int, str]]:
    """Return (1-based line_num, line_text) pairs outside fenced code blocks."""
    out: list[tuple[int, str]] = []
    in_fence = False
    fence_char = ""
    fence_len = 0
    for idx, line in enumerate(text.splitlines(), start=1):
        match = FENCE_RE.match(line)
        if match:
            marker = match.group(1)
            if not in_fence:
                in_fence = True
                fence_char = marker[0]
                fence_len = len(marker)
                continue
            if (
                marker[0] == fence_char
                and len(marker) >= fence_len
                and line.strip() == marker
            ):
                in_fence = False
                continue
        if not in_fence:
            out.append((idx, line))
    return out


def check_plugin_manifest(repo: Path, findings: list[Finding]) -> None:
    manifest_path = repo / "plugin.json"
    if not manifest_path.is_file():
        findings.append(
            Finding(
                file="plugin.json",
                rule="plugin-manifest-missing",
                message="plugin.json is missing.",
                fix="create plugin.json conforming to Agent Plugins 1.0.0.",
            )
        )
        return

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        findings.append(
            Finding(
                file="plugin.json",
                rule="plugin-manifest-json",
                message=f"plugin.json is not valid JSON: {exc}",
                fix="fix JSON syntax in plugin.json.",
            )
        )
        return

    if not isinstance(manifest, dict):
        findings.append(
            Finding(
                file="plugin.json",
                rule="plugin-manifest-object",
                message="plugin.json must be a JSON object.",
                fix="replace root value with a JSON object.",
            )
        )
        return

    unknown = sorted(set(manifest.keys()) - ALLOWED_TOP_KEYS)
    vendored_schema_path = repo / VENDORED_SCHEMA_REL
    schema_const = SCHEMA_URL
    if (
        repo / "scripts" / "check_plugin.py"
    ).is_file() and not vendored_schema_path.is_file():
        findings.append(
            Finding(
                file=VENDORED_SCHEMA_REL,
                rule="vendored-schema-missing",
                message="vendored Agent Plugins v1.0.0 JSON schema is missing.",
                fix="restore scripts/schemas/agent-plugins/1.0.0/plugin.schema.json (or run `just schemas-update`).",
            )
        )
    elif vendored_schema_path.is_file():
        try:
            schema_doc = json.loads(vendored_schema_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            findings.append(
                Finding(
                    file=VENDORED_SCHEMA_REL,
                    rule="vendored-schema-invalid",
                    message=f"vendored JSON schema is invalid: {exc}",
                    fix="fix or re-download scripts/schemas/agent-plugins/1.0.0/plugin.schema.json.",
                )
            )
        else:
            props = (
                schema_doc.get("properties") if isinstance(schema_doc, dict) else None
            )
            if isinstance(props, dict):
                schema_keys = frozenset(props.keys())
                unknown = sorted(set(manifest.keys()) - schema_keys)
                schema_prop = props.get("$schema")
                if isinstance(schema_prop, dict) and isinstance(
                    schema_prop.get("const"), str
                ):
                    schema_const = schema_prop["const"]

    if unknown:
        findings.append(
            Finding(
                file="plugin.json",
                rule="plugin-manifest-keys",
                message=f"unknown top-level keys: {', '.join(unknown)}",
                fix="remove non-schema top-level fields from plugin.json.",
            )
        )

    if manifest.get("$schema") != schema_const:
        findings.append(
            Finding(
                file="plugin.json",
                rule="plugin-manifest-schema",
                message=f'$schema must equal "{schema_const}".',
                fix=f'set "$schema": "{schema_const}".',
            )
        )

    name = manifest.get("name")
    if (
        not isinstance(name, str)
        or not name
        or len(name) > 64
        or "--" in name
        or not PORTABLE_NAME_RE.match(name)
    ):
        findings.append(
            Finding(
                file="plugin.json",
                rule="plugin-manifest-name",
                message="name must be 1-64 chars of lowercase letters, digits, and single hyphens.",
                fix="use a valid portable plugin name.",
            )
        )

    version = manifest.get("version")
    if not isinstance(version, str) or not SEMVER_RE.match(version):
        findings.append(
            Finding(
                file="plugin.json",
                rule="plugin-manifest-version",
                message=f'version "{version}" is missing or not valid SemVer (X.Y.Z).',
                fix='set version to a valid SemVer string such as "0.1.0".',
            )
        )

    author = manifest.get("author")
    if author is not None:
        if not isinstance(author, dict) or (set(author.keys()) - ALLOWED_AUTHOR_KEYS):
            findings.append(
                Finding(
                    file="plugin.json",
                    rule="plugin-manifest-author",
                    message="author must be an object with only name, email, and url keys.",
                    fix="fix author object keys in plugin.json.",
                )
            )
        elif any(not isinstance(v, str) for v in author.values()):
            findings.append(
                Finding(
                    file="plugin.json",
                    rule="plugin-manifest-author",
                    message="author fields must be strings.",
                    fix="use string values for author fields.",
                )
            )

    keywords = manifest.get("keywords")
    if keywords is not None and (
        not isinstance(keywords, list) or any(not isinstance(k, str) for k in keywords)
    ):
        findings.append(
            Finding(
                file="plugin.json",
                rule="plugin-manifest-keywords",
                message="keywords must be an array of strings.",
                fix="ensure keywords is a list of strings.",
            )
        )

    extensions = manifest.get("extensions")
    if extensions is not None and (
        not isinstance(extensions, dict)
        or any(not isinstance(v, dict) for v in extensions.values())
    ):
        findings.append(
            Finding(
                file="plugin.json",
                rule="plugin-manifest-extensions",
                message="extensions must map namespace strings to JSON objects.",
                fix="ensure extensions values are JSON objects.",
            )
        )

    claude_plugin_path = repo / ".claude-plugin" / "plugin.json"
    if claude_plugin_path.is_file():
        try:
            claude_manifest = json.loads(claude_plugin_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            findings.append(
                Finding(
                    file=".claude-plugin/plugin.json",
                    rule="claude-manifest-json",
                    message=f"invalid JSON: {exc}",
                    fix="run scripts/gen_manifests.py.",
                )
            )
        else:
            if isinstance(claude_manifest, dict) and "agents" in claude_manifest:
                findings.append(
                    Finding(
                        file=".claude-plugin/plugin.json",
                        rule="portable-floor-only",
                        message="must not declare an agents field (Portable-Floor-Only).",
                        fix="regenerate via scripts/gen_manifests.py without agents.",
                    )
                )

    for mcp_rel in (
        "mcp.json",
        "mcp_config.json",
        "com.anthropic.claude-code/mcp.json",
    ):
        if (repo / mcp_rel).exists():
            findings.append(
                Finding(
                    file=mcp_rel,
                    rule="mcp-unsupported",
                    message="plugin ships no MCP server.",
                    fix=f"remove {mcp_rel}.",
                )
            )


def check_forbidden_strings(
    skill_dir: Path, repo: Path, findings: list[Finding]
) -> None:
    for root_str, dirnames, filenames in os.walk(skill_dir):
        dirnames[:] = sorted(
            d for d in dirnames if not d.startswith(".") and d != "__pycache__"
        )
        root_path = Path(root_str)
        for fname in sorted(filenames):
            if fname.startswith(".") or fname.endswith((".pyc", ".pyo")):
                continue
            fpath = root_path / fname
            rel = fpath.relative_to(repo).as_posix()
            try:
                content = fpath.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue

            for idx, line in enumerate(content.splitlines(), start=1):
                if CROSS_SKILL_SCRIPT_RE.search(line):
                    findings.append(
                        Finding(
                            file=rel,
                            line=idx,
                            rule="cross-skill-script-path",
                            message="cross-skill script path '../<other>/scripts/' is forbidden.",
                            fix="invoke only this skill's own scripts/<file> via skill-root relative paths and delegate across skills at the skill level.",
                        )
                    )
                for needle in FORBIDDEN_EXACT:
                    if needle in line:
                        findings.append(
                            Finding(
                                file=rel,
                                line=idx,
                                rule="skill-forbidden-token",
                                message=f'contains forbidden token "{needle}".',
                                fix=f'remove "{needle}" and use portable relative paths or role wording.',
                            )
                        )
                lowered = line.lower()
                for needle in FORBIDDEN_CASE_INSENSITIVE:
                    if needle in lowered:
                        findings.append(
                            Finding(
                                file=rel,
                                line=idx,
                                rule="skill-forbidden-name",
                                message=f'contains forbidden sibling plugin name "{needle}".',
                                fix="refer to sibling workflows by role rather than plugin name.",
                            )
                        )


def check_skill_links(
    md_path: Path, skill_dir: Path, repo: Path, findings: list[Finding]
) -> set[Path]:
    """Validate relative links in md_path stay inside skill_dir and resolve; return targets."""
    resolved_targets: set[Path] = set()
    skill_real = skill_dir.resolve()
    rel_doc = md_path.relative_to(repo).as_posix()
    text = md_path.read_text(encoding="utf-8")

    for line_no, line in strip_fenced_lines(text):
        cleaned = CODE_SPAN_RE.sub("", line)
        for match in LINK_RE.finditer(cleaned):
            raw_target = match.group(1)
            if raw_target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            target_no_frag = raw_target.split("#", 1)[0]
            if not target_no_frag:
                continue
            if target_no_frag.startswith("/"):
                findings.append(
                    Finding(
                        file=rel_doc,
                        line=line_no,
                        rule="skill-link-absolute",
                        message=f"absolute link target {raw_target} is forbidden.",
                        fix="use a relative path inside the skill directory.",
                    )
                )
                continue

            candidate = (md_path.parent / target_no_frag).resolve()
            try:
                candidate.relative_to(skill_real)
            except ValueError:
                findings.append(
                    Finding(
                        file=rel_doc,
                        line=line_no,
                        rule="skill-link-escape",
                        message=f"link target {raw_target} escapes {skill_dir.name}/.",
                        fix="keep all skill links self-contained inside the skill directory.",
                    )
                )
                continue

            if not candidate.exists():
                findings.append(
                    Finding(
                        file=rel_doc,
                        line=line_no,
                        rule="skill-link-missing",
                        message=f"link target {raw_target} does not exist.",
                        fix="fix the relative link or add the missing file.",
                    )
                )
                continue
            resolved_targets.add(candidate)

    return resolved_targets


def check_script_hygiene(
    script_path: Path, repo: Path, findings: list[Finding]
) -> None:
    rel = script_path.relative_to(repo).as_posix()
    mode = script_path.stat().st_mode
    if not (mode & (stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)):
        findings.append(
            Finding(
                file=rel,
                rule="script-executable",
                message="shipped script is not executable.",
                fix=f"run chmod +x {rel}.",
            )
        )

    try:
        text = script_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        findings.append(
            Finding(
                file=rel,
                rule="script-read",
                message=f"cannot read script as UTF-8: {exc}",
                fix="save script as valid UTF-8.",
            )
        )
        return

    lines = text.splitlines()
    if not lines or lines[0].strip() != "#!/usr/bin/env -S uv run --script":
        findings.append(
            Finding(
                file=rel,
                line=1,
                rule="script-shebang",
                message="first line must be '#!/usr/bin/env -S uv run --script'.",
                fix="set shebang to '#!/usr/bin/env -S uv run --script'.",
            )
        )

    pep_match = re.search(
        r"^# /// script\s*\n(.*?)^# ///\s*$",
        text,
        flags=re.MULTILINE | re.DOTALL,
    )
    if not pep_match:
        findings.append(
            Finding(
                file=rel,
                rule="script-pep723",
                message="missing PEP 723 '# /// script' metadata block.",
                fix='add # /// script block with requires-python = ">=3.10" and dependencies = [].',
            )
        )
    else:
        block = pep_match.group(1)
        if not re.search(r'requires-python\s*=\s*["\']>=3\.10["\']', block):
            findings.append(
                Finding(
                    file=rel,
                    rule="script-pep723-python",
                    message='PEP 723 block must declare requires-python = ">=3.10".',
                    fix='set # requires-python = ">=3.10".',
                )
            )
        if not re.search(r"dependencies\s*=\s*\[\s*\]", block):
            findings.append(
                Finding(
                    file=rel,
                    rule="script-pep723-deps",
                    message="PEP 723 block must declare dependencies = [].",
                    fix="set # dependencies = [] (zero external dependencies).",
                )
            )

    try:
        tree = ast.parse(text, filename=rel)
    except SyntaxError as exc:
        findings.append(
            Finding(
                file=rel,
                line=exc.lineno,
                rule="script-syntax",
                message=f"Python syntax error: {exc.msg}",
                fix="fix Python syntax.",
            )
        )
    else:
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name) and node.func.id == "input":
                    findings.append(
                        Finding(
                            file=rel,
                            line=node.lineno,
                            rule="script-no-input",
                            message="interactive input() call is forbidden.",
                            fix="accept CLI flags/arguments instead of calling input().",
                        )
                    )
                for kw in node.keywords:
                    if (
                        kw.arg == "shell"
                        and isinstance(kw.value, ast.Constant)
                        and kw.value.value is True
                    ):
                        findings.append(
                            Finding(
                                file=rel,
                                line=node.lineno,
                                rule="script-no-shell-true",
                                message="shell=True in subprocess call is forbidden.",
                                fix="pass an explicit argument list with shell=False.",
                            )
                        )

    sibling_test = repo / "tests" / "scripts" / f"test_{script_path.stem}.py"
    if not sibling_test.is_file():
        findings.append(
            Finding(
                file=rel,
                rule="script-missing-test",
                message=f"missing sibling unit test tests/scripts/test_{script_path.stem}.py.",
                fix=f"add tests/scripts/test_{script_path.stem}.py.",
            )
        )


def check_skills(repo: Path, findings: list[Finding]) -> list[str]:
    skills_dir = repo / "skills"
    if not skills_dir.is_dir():
        findings.append(
            Finding(
                file="skills/",
                rule="skills-dir-missing",
                message="skills/ directory is missing.",
                fix="add shipped skills under skills/<skill-name>/SKILL.md.",
            )
        )
        return []

    skill_dirs = sorted(
        p for p in skills_dir.iterdir() if p.is_dir() and not p.name.startswith(".")
    )
    if not skill_dirs:
        findings.append(
            Finding(
                file="skills/",
                rule="skills-empty",
                message="skills/ contains no skill directories.",
                fix="add at least one skill directory under skills/.",
            )
        )
        return []

    total_desc_chars = 0
    skill_names: list[str] = []

    for skill_dir in skill_dirs:
        dir_name = skill_dir.name
        skill_md = skill_dir / "SKILL.md"
        rel_skill_md = f"skills/{dir_name}/SKILL.md"
        if not skill_md.is_file():
            findings.append(
                Finding(
                    file=f"skills/{dir_name}/",
                    rule="skill-missing-md",
                    message="skill directory has no SKILL.md.",
                    fix=f"create {rel_skill_md}.",
                )
            )
            continue

        skill_names.append(dir_name)
        text = skill_md.read_text(encoding="utf-8")
        fm, body = parse_frontmatter(text)
        if fm is None:
            findings.append(
                Finding(
                    file=rel_skill_md,
                    rule="skill-frontmatter",
                    message="missing YAML frontmatter delimited by ---.",
                    fix="add YAML frontmatter at top of SKILL.md.",
                )
            )
            continue

        for yaml_line, yaml_key in find_unquoted_colon_scalars(text):
            findings.append(
                Finding(
                    file=rel_skill_md,
                    line=yaml_line,
                    rule="skill-frontmatter-yaml",
                    message=(
                        f"unquoted YAML plain scalar for '{yaml_key}' contains ': ', "
                        "which breaks standard YAML parsers."
                    ),
                    fix="wrap the value in quotes or use a folded block scalar ('>-').",
                )
            )

        fm_name = fm.get("name")
        if (
            fm_name != dir_name
            or not SKILL_NAME_RE.match(dir_name)
            or len(dir_name) > 64
        ):
            findings.append(
                Finding(
                    file=rel_skill_md,
                    rule="skill-name",
                    message=f'frontmatter name "{fm_name}" must match directory "{dir_name}" (kebab-case <= 64 chars).',
                    fix=f"set name: {dir_name}.",
                )
            )

        desc = fm.get("description")
        if not isinstance(desc, str) or not desc.strip():
            findings.append(
                Finding(
                    file=rel_skill_md,
                    rule="skill-description-empty",
                    message="description must be a non-empty string.",
                    fix="add a concise description including 'Not for ...'.",
                )
            )
        else:
            total_desc_chars += len(desc)
            if len(desc) > 700:
                findings.append(
                    Finding(
                        file=rel_skill_md,
                        rule="skill-description-budget",
                        message=f"description is {len(desc)} chars (limit 700).",
                        fix="trim description to <= 700 characters.",
                    )
                )
            if "Not for" not in desc:
                findings.append(
                    Finding(
                        file=rel_skill_md,
                        rule="skill-description-not-for",
                        message="description must include a 'Not for' negative boundary.",
                        fix="add 'Not for ...' to partition sibling skills.",
                    )
                )

        if fm.get("license") != "Apache-2.0":
            findings.append(
                Finding(
                    file=rel_skill_md,
                    rule="skill-license",
                    message=f'license must be "Apache-2.0" (found {fm.get("license")!r}).',
                    fix="set license: Apache-2.0.",
                )
            )

        scripts_dir = skill_dir / "scripts"
        has_scripts = scripts_dir.is_dir()
        compat = fm.get("compatibility")
        if has_scripts:
            if not isinstance(compat, str) or not compat.strip():
                findings.append(
                    Finding(
                        file=rel_skill_md,
                        rule="skill-compatibility-required",
                        message="compatibility frontmatter is required when scripts/ exists.",
                        fix="add compatibility field describing runtime requirements.",
                    )
                )
        elif "compatibility" in fm:
            findings.append(
                Finding(
                    file=rel_skill_md,
                    rule="skill-compatibility-forbidden",
                    message="compatibility must be omitted when the skill has no scripts/.",
                    fix="remove compatibility from frontmatter.",
                )
            )

        metadata = fm.get("metadata")
        if (
            isinstance(metadata, dict)
            and str(metadata.get("internal", "")).lower() == "true"
        ):
            findings.append(
                Finding(
                    file=rel_skill_md,
                    rule="skill-shipped-internal",
                    message='shipped skills must not set metadata.internal: "true".',
                    fix="remove metadata.internal from shipped skill frontmatter.",
                )
            )

        body_lines = body.splitlines()
        if len(body_lines) > 500:
            findings.append(
                Finding(
                    file=rel_skill_md,
                    rule="skill-body-lines",
                    message=f"body has {len(body_lines)} lines (limit 500).",
                    fix="trim SKILL.md body or move detail into references/.",
                )
            )

        outside_lines = [line for _, line in strip_fenced_lines(body)]
        if not any(re.match(r"^# \S", line) for line in outside_lines):
            findings.append(
                Finding(
                    file=rel_skill_md,
                    rule="skill-h1",
                    message="body must contain a top-level '# ' H1 heading.",
                    fix="add '# <Skill Title>' as the first heading in body.",
                )
            )
        if not any(
            re.match(r"^## Rules on every step\s*$", line) for line in outside_lines
        ):
            findings.append(
                Finding(
                    file=rel_skill_md,
                    rule="skill-rules-section",
                    message="body must contain '## Rules on every step'.",
                    fix="add a '## Rules on every step' section.",
                )
            )
        if not any(re.match(r"^## Gotchas\s*$", line) for line in outside_lines):
            findings.append(
                Finding(
                    file=rel_skill_md,
                    rule="skill-gotchas-section",
                    message="body must contain '## Gotchas'.",
                    fix="add a '## Gotchas' section.",
                )
            )

        linked_from_skill = check_skill_links(skill_md, skill_dir, repo, findings)
        refs_dir = skill_dir / "references"
        if refs_dir.is_dir():
            for ref_file in sorted(refs_dir.rglob("*")):
                if not ref_file.is_file():
                    continue
                if any(
                    part.startswith(".")
                    for part in ref_file.relative_to(refs_dir).parts
                ):
                    continue
                if ref_file.resolve() not in linked_from_skill:
                    findings.append(
                        Finding(
                            file=ref_file.relative_to(repo).as_posix(),
                            rule="skill-unreferenced-asset",
                            message="reference file is not linked from SKILL.md.",
                            fix=f"link {ref_file.relative_to(skill_dir).as_posix()} from {rel_skill_md}.",
                        )
                    )
                if ref_file.suffix == ".md":
                    check_skill_links(ref_file, skill_dir, repo, findings)

        if scripts_dir.is_dir():
            for script_file in sorted(scripts_dir.rglob("*")):
                if not script_file.is_file():
                    continue
                rel_parts = script_file.relative_to(scripts_dir).parts
                if any(
                    part.startswith(".") or part == "__pycache__" for part in rel_parts
                ):
                    continue
                if script_file.suffix in {".pyc", ".pyo"}:
                    continue
                if script_file.resolve() not in linked_from_skill:
                    findings.append(
                        Finding(
                            file=script_file.relative_to(repo).as_posix(),
                            rule="skill-unreferenced-script",
                            message="script file is not linked from SKILL.md.",
                            fix=f"link {script_file.relative_to(skill_dir).as_posix()} from {rel_skill_md}.",
                        )
                    )
                if script_file.suffix == ".py":
                    check_script_hygiene(script_file, repo, findings)

        check_forbidden_strings(skill_dir, repo, findings)

    if total_desc_chars > 8000:
        findings.append(
            Finding(
                file="skills/",
                rule="skills-total-description-budget",
                message=f"total description length across shipped skills is {total_desc_chars} chars (limit 8000).",
                fix="shorten shipped skill descriptions so their sum is <= 8000 chars.",
            )
        )

    return skill_names


def check_specs(repo: Path, skill_names: list[str], findings: list[Finding]) -> None:
    tier1 = repo / "openspec" / "specs" / "skill" / "spec.md"
    if not tier1.is_file() or not tier1.read_text(encoding="utf-8").strip():
        findings.append(
            Finding(
                file="openspec/specs/skill/spec.md",
                rule="spec-tier1-missing",
                message="Tier 1 skill specification openspec/specs/skill/spec.md is missing or empty.",
                fix="add openspec/specs/skill/spec.md defining global skill invariants.",
            )
        )

    for name in skill_names:
        tier2 = repo / "openspec" / "specs" / "skill" / name / "spec.md"
        if not tier2.is_file() or not tier2.read_text(encoding="utf-8").strip():
            findings.append(
                Finding(
                    file=f"openspec/specs/skill/{name}/spec.md",
                    rule="spec-tier2-missing",
                    message=f"Tier 2 specification for skill '{name}' is missing or empty.",
                    fix=f"add openspec/specs/skill/{name}/spec.md.",
                )
            )


def parse_justfile_recipes(justfile_path: Path) -> set[str]:
    recipes: set[str] = set()
    for line in justfile_path.read_text(encoding="utf-8").splitlines():
        if line.startswith((" ", "\t", "#")) or not line.strip():
            continue
        match = JUSTFILE_RECIPE_RE.match(line)
        if match:
            recipes.add(match.group(1))
    return recipes


def check_payload_isolation_and_symlinks(repo: Path, findings: list[Finding]) -> None:
    if (repo / "CLAUDE.md").exists() or (repo / "CLAUDE.md").is_symlink():
        findings.append(
            Finding(
                file="CLAUDE.md",
                rule="competing-claude-md",
                message="competing root CLAUDE.md alongside AGENTS.md is forbidden.",
                fix="keep a single root AGENTS.md and remove root CLAUDE.md.",
            )
        )

    if (repo / "agents").exists() or (repo / "agents").is_symlink():
        findings.append(
            Finding(
                file="agents/",
                rule="unexpected-root-agents",
                message="root agents/ directory is forbidden in this Portable-Floor-Only plugin.",
                fix="remove agents/ (plugin ships zero packaged agents).",
            )
        )

    for entry in sorted(repo.iterdir()):
        if entry.name.startswith("com.") and (entry.is_dir() or entry.is_symlink()):
            findings.append(
                Finding(
                    file=f"{entry.name}/",
                    rule="unexpected-client-dir",
                    message=(
                        f"client namespace directory '{entry.name}/' is not declared "
                        "for this Portable-Floor-Only plugin."
                    ),
                    fix=f"remove {entry.name}/ or register hand-written client files in scripts/clients.py.",
                )
            )

    payload_roots = [
        "plugin.json",
        "LICENSE",
        "README.md",
        *all_generated_files(),
    ]
    for rel in [*payload_roots, "README.zh.md"]:
        p = repo / rel
        if p.is_symlink():
            findings.append(
                Finding(
                    file=rel,
                    rule="payload-symlink",
                    message=f"shipped payload path {rel} must not be a symlink.",
                    fix=f"replace symlink {rel} with a regular file.",
                )
            )

    skills_dir = repo / "skills"
    if skills_dir.is_dir():
        if skills_dir.is_symlink():
            findings.append(
                Finding(
                    file="skills/",
                    rule="payload-symlink",
                    message="skills/ directory must not be a symlink.",
                    fix="replace skills/ symlink with a real directory.",
                )
            )
            return
        for root_str, dirnames, filenames in os.walk(skills_dir, followlinks=False):
            root_path = Path(root_str)
            kept_dirs: list[str] = []
            for dname in sorted(dirnames):
                dpath = root_path / dname
                if dpath.is_symlink():
                    findings.append(
                        Finding(
                            file=dpath.relative_to(repo).as_posix(),
                            rule="payload-symlink",
                            message="symlink inside skills/ is forbidden.",
                            fix="replace symlink with a regular file or directory.",
                        )
                    )
                else:
                    kept_dirs.append(dname)
            dirnames[:] = kept_dirs
            for fname in sorted(filenames):
                fpath = root_path / fname
                if fpath.is_symlink():
                    findings.append(
                        Finding(
                            file=fpath.relative_to(repo).as_posix(),
                            rule="payload-symlink",
                            message="symlink inside skills/ is forbidden.",
                            fix="replace symlink with a regular file.",
                        )
                    )


def check_agents_and_internal_skills(
    repo: Path, shipped_skills: list[str], findings: list[Finding]
) -> None:
    agents_path = repo / "AGENTS.md"
    if not agents_path.is_file():
        findings.append(
            Finding(
                file="AGENTS.md",
                rule="agents-md-missing",
                message="AGENTS.md is missing.",
                fix="create AGENTS.md repository entrypoint.",
            )
        )
    else:
        text = agents_path.read_text(encoding="utf-8")
        repo_real = repo.resolve()
        top_entries = {p.name for p in repo.iterdir()}

        for line_no, line in strip_fenced_lines(text):
            cleaned = CODE_SPAN_RE.sub("", line)
            for match in LINK_RE.finditer(cleaned):
                target = match.group(1)
                if target.startswith(("http://", "https://", "mailto:", "#")):
                    continue
                target_path = target.split("#", 1)[0]
                if not target_path:
                    continue
                if target_path.startswith("/"):
                    findings.append(
                        Finding(
                            file="AGENTS.md",
                            line=line_no,
                            rule="agents-link-absolute",
                            message=f"absolute link target {target} is not portable.",
                            fix="use a repo-relative path.",
                        )
                    )
                    continue
                resolved = (agents_path.parent / target_path).resolve()
                try:
                    resolved.relative_to(repo_real)
                except ValueError:
                    findings.append(
                        Finding(
                            file="AGENTS.md",
                            line=line_no,
                            rule="agents-link-escape",
                            message=f"link target {target} escapes repository root.",
                            fix="link only paths inside the repository.",
                        )
                    )
                    continue
                if not resolved.exists():
                    findings.append(
                        Finding(
                            file="AGENTS.md",
                            line=line_no,
                            rule="agents-link-missing",
                            message=f"link target {target} does not exist.",
                            fix="update or remove broken link in AGENTS.md.",
                        )
                    )

            for match in CODE_SPAN_RE.finditer(line):
                span = match.group(1)
                if re.search(r"[\s<>*{}$|,;=()'\"\\[\]]", span) or re.match(
                    r"^[a-z]+://", span
                ):
                    continue
                path_part = re.sub(r":\d+(-\d+)?$", "", span.split("#", 1)[0]).rstrip(
                    "/"
                )
                if not path_part or path_part.startswith("/"):
                    continue
                parts = path_part.split("/")
                if any(part in {".", ".."} for part in parts):
                    continue
                first = parts[0]
                if "/" not in path_part:
                    continue
                if first not in top_entries:
                    continue
                if first == "dist":
                    continue
                if not (repo / path_part).exists():
                    findings.append(
                        Finding(
                            file="AGENTS.md",
                            line=line_no,
                            rule="agents-path-missing",
                            message=f"named repo path `{path_part}` does not exist.",
                            fix="fix the path in AGENTS.md or create the missing target.",
                        )
                    )

        justfile_path = repo / "justfile"
        if not justfile_path.is_file():
            findings.append(
                Finding(
                    file="justfile",
                    rule="justfile-missing",
                    message="justfile is missing.",
                    fix="create justfile with project recipes.",
                )
            )
        else:
            recipes = parse_justfile_recipes(justfile_path)
            for line_no, line in enumerate(text.splitlines(), start=1):
                for match in JUST_RECIPE_MENTION_RE.finditer(line):
                    recipe = match.group(1)
                    if recipe not in recipes:
                        findings.append(
                            Finding(
                                file="AGENTS.md",
                                line=line_no,
                                rule="agents-just-recipe",
                                message=f"mentions `just {recipe}`, which is not defined in justfile.",
                                fix=f"add recipe '{recipe}' to justfile or update AGENTS.md.",
                            )
                        )

    internal_skills_root = repo / ".agents" / "skills"
    if internal_skills_root.is_dir():
        for entry in sorted(internal_skills_root.iterdir()):
            if not entry.is_dir() or entry.name.startswith("."):
                continue
            skill_md = entry / "SKILL.md"
            rel = f".agents/skills/{entry.name}/SKILL.md"
            if not skill_md.is_file():
                findings.append(
                    Finding(
                        file=f".agents/skills/{entry.name}/",
                        rule="internal-skill-missing-md",
                        message="internal skill directory is missing SKILL.md.",
                        fix=f'create {rel} with metadata.internal: "true".',
                    )
                )
                continue
            fm, _ = parse_frontmatter(skill_md.read_text(encoding="utf-8"))
            fm_name = fm.get("name") if fm else None
            if entry.name in shipped_skills or (
                isinstance(fm_name, str) and fm_name in shipped_skills
            ):
                findings.append(
                    Finding(
                        file=rel,
                        rule="skill-name-collision",
                        message=(
                            f"internal skill '{entry.name}' collides with a shipped skill name under skills/."
                        ),
                        fix="rename the internal skill so it never collides with shipped skills/.",
                    )
                )
            metadata = fm.get("metadata") if fm else None
            is_internal = (
                isinstance(metadata, dict)
                and str(metadata.get("internal", "")).lower() == "true"
            )
            if not is_internal:
                findings.append(
                    Finding(
                        file=rel,
                        rule="internal-skill-marker",
                        message='internal skill under .agents/skills/ must declare metadata.internal: "true".',
                        fix='add metadata:\n  internal: "true" to frontmatter.',
                    )
                )


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    repo = Path(args.repo).resolve()
    if not repo.is_dir():
        print(f"error: --repo is not a directory: {repo}", file=sys.stderr)
        return 2

    if args.footprint is not None:
        try:
            client = client_by_id(args.footprint)
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        paths = client_footprint(client, repo)
        if args.json:
            print(
                json.dumps(
                    {
                        "client": client.id,
                        "namespace_dir": client.namespace_dir,
                        "supports_agents": client.supports_agents,
                        "doc_url": client.doc_url,
                        "paths": paths,
                    },
                    indent=2,
                )
            )
        else:
            for rel in paths:
                print(rel)
        return 0

    findings: list[Finding] = []
    check_plugin_manifest(repo, findings)
    check_payload_isolation_and_symlinks(repo, findings)
    skill_names = check_skills(repo, findings)
    check_specs(repo, skill_names, findings)
    check_agents_and_internal_skills(repo, skill_names, findings)

    ok = len(findings) == 0
    if args.json:
        payload = {
            "ok": ok,
            "repo": str(repo),
            "skills": skill_names,
            "finding_count": len(findings),
            "findings": [asdict(f) for f in findings],
        }
        print(json.dumps(payload, indent=2))
    else:
        if ok:
            print(f"check_plugin: OK ({len(skill_names)} shipped skills validated)")
        else:
            for item in findings:
                loc = f"{item.file}:{item.line}" if item.line is not None else item.file
                print(
                    f"ERROR [{item.rule}] {loc}: {item.message} Fix: {item.fix}",
                    file=sys.stderr,
                )
            print(f"check_plugin: FAILED ({len(findings)} finding(s))", file=sys.stderr)

    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
