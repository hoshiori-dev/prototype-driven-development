#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Check that this repository's agent harness still matches the repository.

Tier 1 (always on): every link in the harness documents, and every backticked
path whose top directory exists, resolves; every backticked task-runner mention (`just test`) names a recipe the
runner has; every knowledge file is referenced from the entrypoint; every
mirror pair agrees on the sections that must match; every path the harness
needs to exist does; the anchor document (the harness design document),
when the project keeps one, exists and passes the project's own format validator.
Tier 2 (TIER2 below): skill frontmatter and the entrypoint line budget.

A harness design document is a directory whose SKILL.md carries the type
marker in its frontmatter: a description that starts with [HARNESS.md], and
`type: harness-design` under `metadata`. Inside a knowledge directory such a
directory is one unit: the entrypoint must reference its SKILL.md, and no
file inside it is checked as a knowledge file. Its inside belongs to the
format validator. No file inside a design document is ever run.

Usage:
  python3 scripts/check_harness.py [--root PATH] [--full]
  uv run scripts/check_harness.py

Example:
  python3 scripts/check_harness.py --root .
  python3 scripts/check_harness.py --help

stdout holds JSON: {"count": n, "findings": [{"file", "line", "rule",
"problem", "fix"}, ...]}. stderr holds one "file: rule: problem Fix: fix"
line per finding and every diagnostic. The check is read-only: it never
writes a file.

Exit codes:
  0  no finding
  1  one or more findings
  2  bad arguments or an unusable setting (a configured path is missing, a
     document is not UTF-8, the task runner cannot list its recipes, the
     design validator cannot be started)
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

# Settings: facts of this repository. Change them here and nowhere else.
ENTRYPOINT = "AGENTS.md"
KNOWLEDGE_DIRS: list[str] = [".agents/knowledge"]
EXTRA_DOCS: list[str] = [
    ".agents/skills/pdd-plugin-maintenance/SKILL.md",
    ".agents/skills/github-project-workflow/SKILL.md",
]
TASK_RUNNER: str | None = "just"
RUNNER_FILE = "justfile"
MIRROR_PAIRS: list[tuple[str, str, list[tuple[str, str]]]] = []
IGNORE_PATHS: list[str] = [
    ".claude/settings.local.json",
    ".agents/handoff/",
    ".agents/handoff/<slug>/",
    ".agents/handoff/*/states/",
    "archive/proto/",
    "openspec/specs/skill/<skill>/spec.md",
    "openspec/specs/skill/<name>/spec.md",
    "openspec/changes/<change-id>/",
    "openspec/changes/<id>/",
    "openspec/changes/archive/YYYY-MM-DD-<change-id>/",
    "skills/<name>/SKILL.md",
    "skills/*/SKILL.md",
    "skills/<name>/scripts/",
    "skills/*/scripts/",
    "skills/<name>/references/",
    "tests/scripts/test_<stem>.py",
    "tests/behavioral/eval_cases.json",
    ".github/workflows/*.yml",
    "scripts/check_*.py",
    "scripts/old.py",
    "scripts/proto_worktree.py",
    "scripts/check_handoff.py",
    "scripts/archive_proto.py",
    "hoshiori-dev/prototype-driven-development",
]
TIER2 = True
ENTRYPOINT_BUDGET = 120
SKILL_DIRS: list[str] = [".agents/skills"]
REQUIRED_PATHS: list[str] = [
    ".agents/knowledge/",
    ".agents/knowledge/environment.md",
    ".agents/knowledge/harness-decisions.md",
    ".agents/knowledge/verification.md",
    ".agents/knowledge/checks.md",
    ".agents/knowledge/authority.md",
    ".agents/knowledge/github-workflow.md",
    ".agents/knowledge/platform-settings.md",
    ".agents/knowledge/spec-workflow.md",
    ".agents/knowledge/review.md",
    ".agents/knowledge/reviewer-brief.md",
    ".agents/knowledge/plugin-architecture.md",
    ".agents/knowledge/skill-quality.md",
    ".agents/knowledge/client-matrix.md",
    ".agents/knowledge/compatibility-watch.md",
    ".agents/skills/",
    ".claude/skills/",
    ".claude/settings.json",
    ".codex/config.toml",
    ".codex/rules/authority.rules",
    ".github/CODEOWNERS",
    ".github/labels.json",
    ".github/pull_request_template.md",
    ".github/ISSUE_TEMPLATE/bug.yml",
    ".github/ISSUE_TEMPLATE/feature.yml",
    ".github/ISSUE_TEMPLATE/task.yml",
    ".github/ISSUE_TEMPLATE/config.yml",
    ".github/workflows/checks.yml",
    ".github/workflows/push.yml",
    ".github/workflows/pr.yml",
    ".github/workflows/labels.yml",
    ".github/workflows/secret.yml",
    ".github/workflows/release.yml",
    ".github/actions/setup-tools/action.yml",
    "openspec/config.yaml",
    "openspec/specs/skill/spec.md",
    "justfile",
    "scripts/check_plugin.py",
    "scripts/spec_changes.py",
    "scripts/check_harness.py",
    "scripts/check_pr.py",
    "scripts/check_publish.py",
]
DESIGN_DOC: str | None = None
DESIGN_VALIDATOR: list[str] | None = None

BANNED_LEAK_RE = re.compile(
    r"(?:"
    + "|".join(
        [
            "harness" + "-md",
            "harness" + "-create",
            "harness" + "-improve",
            "harness" + "-distill",
            "openspec" + "-sdd",
            "<!-- " + "# CONFIGURE:",
        ]
    )
    + r")"
)

SUMMARY_LIMIT = 10_000
SHOWN_WHEN_SUMMARISED = 25
MENTION_PREFIX = {"just": "just", "make": "make", "npm": "npm run"}
LINK_RE = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
CODE_SPAN_RE = re.compile(r"`([^`\n]+)`")
FENCE_RE = re.compile(r"^\s*(```|~~~)")
HEADING_RE = re.compile(r"^(#{1,6})\s")
NOT_A_PATH_RE = re.compile(r"[\s<>{}*?$|()\[\]=,;'\"]|://")
SKILL_NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
MAIN_FILE = "SKILL.md"
MARKER_PREFIX = "[HARNESS.md]"
TOP_KEY_RE = re.compile(r"^([A-Za-z][\w-]*):\s*(.*)$")
BLOCK_SCALAR_RE = re.compile(r"^[>|][+-]?\d?\s*(#.*)?$")
MARKER_TYPE_RE = re.compile(r"^\s+type:\s*([\"']?)harness-design\1\s*(#.*)?$")
MAKE_TARGET_RE = re.compile(r"^([A-Za-z0-9][^$#/\t=:%\s]*):(?!=)")


class ConfigError(Exception):
    """A setting or an input the check cannot use; exit 2."""


@dataclass
class Settings:
    entrypoint: str
    knowledge_dirs: list[str]
    extra_docs: list[str]
    task_runner: str | None
    runner_file: str
    mirror_pairs: list[tuple[str, str, list[tuple[str, str]]]]
    ignore_paths: list[str]
    tier2: bool
    entrypoint_budget: int
    skill_dirs: list[str]
    required_paths: list[str]
    design_doc: str | None
    design_validator: list[str] | None


def configured() -> Settings:
    """The settings block above, read when the check runs."""
    return Settings(
        ENTRYPOINT,
        KNOWLEDGE_DIRS,
        EXTRA_DOCS,
        TASK_RUNNER,
        RUNNER_FILE,
        MIRROR_PAIRS,
        IGNORE_PATHS,
        TIER2,
        ENTRYPOINT_BUDGET,
        SKILL_DIRS,
        REQUIRED_PATHS,
        DESIGN_DOC,
        DESIGN_VALIDATOR,
    )


@dataclass
class Finding:
    file: str
    line: int | None
    rule: str
    problem: str
    fix: str

    def text(self) -> str:
        where = self.file if self.line is None else f"{self.file}:{self.line}"
        return f"{where}: {self.rule}: {self.problem} Fix: {self.fix}"


def read(root: Path, rel: str) -> str:
    try:
        return (root / rel).read_text(encoding="utf-8")
    except UnicodeDecodeError as error:
        raise ConfigError(
            f"{rel} is not UTF-8 ({error}); convert it or drop it from the settings."
        ) from error


def require(root: Path, setting: str, rel: str, *, directory: bool = False) -> None:
    path = root / rel
    if not (path.is_dir() if directory else path.is_file()):
        kind = "directory" if directory else "file"
        raise ConfigError(
            f"{setting} names {rel}, which is not an existing {kind}; correct the setting."
        )


def validate(root: Path, s: Settings) -> None:
    require(root, "ENTRYPOINT", s.entrypoint)
    for rel in s.knowledge_dirs:
        require(root, "KNOWLEDGE_DIRS", rel, directory=True)
    for rel in s.extra_docs:
        require(root, "EXTRA_DOCS", rel)
    if s.task_runner is not None:
        if s.task_runner not in MENTION_PREFIX:
            raise ConfigError(
                f'TASK_RUNNER is "{s.task_runner}"; use "just", "make", "npm", or None.'
            )
        require(root, "RUNNER_FILE", s.runner_file)
    for pair in s.mirror_pairs:
        for rel in pair[:2]:
            require(root, "MIRROR_PAIRS", rel)
    for rel in s.skill_dirs:
        require(root, "SKILL_DIRS", rel, directory=True)
    if s.design_validator is not None:
        if s.design_doc is None:
            raise ConfigError(
                "DESIGN_VALIDATOR is set but DESIGN_DOC is None; name the design document or set DESIGN_VALIDATOR = None."
            )
        if not s.design_validator:
            raise ConfigError(
                "DESIGN_VALIDATOR is an empty list; give the command or set it to None."
            )
        for argument in s.design_validator:
            if inside_design_doc(root, argument, s.design_doc):
                raise ConfigError(
                    f"DESIGN_VALIDATOR names {argument}, which lies inside the design document's directory {s.design_doc}: a file a design document carries is a reference copy and is never run in place; copy the validator into this repository's own scripts and name that copy."
                )
            inside = skill_directory(root, argument)
            if inside is not None:
                raise ConfigError(
                    f"DESIGN_VALIDATOR names {argument}, which lies inside the skill directory {inside}: a skill directory is installed and replaced from outside this repository, and a file a design document carries is a reference copy; copy the validator into this repository's own scripts and name that copy."
                )


def existing_file(root: Path, argument: str) -> Path | None:
    """The resolved path of a command argument that names an existing file."""
    path = Path(argument) if os.path.isabs(argument) else root / argument
    return path.resolve() if path.is_file() else None


def inside_design_doc(root: Path, argument: str, design_doc: str) -> bool:
    """Whether an existing file argument lies in the design document's
    directory: what a design document carries is a reference copy, so this
    repository's checks run their own copy, never the file kept there."""
    resolved = existing_file(root, argument)
    return resolved is not None and resolved.is_relative_to(
        (root / design_doc).resolve()
    )


def skill_directory(root: Path, argument: str) -> str | None:
    """The skill directory an existing file argument lies in, if any: a skill
    is installed and replaced from outside, so this repository's checks may
    not depend on a file inside one. A design document kept anywhere is such
    a directory too (it holds a SKILL.md), and its files are reference copies."""
    resolved = existing_file(root, argument)
    if resolved is None:
        return None
    for parent in resolved.parents:
        if (parent / "SKILL.md").is_file():
            return parent.as_posix()
        if parent == root:
            break  # inside this repository: nothing above its root is a skill
    return None


def outside_fences(text: str) -> list[tuple[int, str]]:
    """(line number, line) for every line outside fenced code blocks."""
    lines, fenced = [], False
    for number, line in enumerate(text.splitlines(), start=1):
        if FENCE_RE.match(line):
            fenced = not fenced
            continue
        if not fenced:
            lines.append((number, line))
    return lines


def claims_path(root: Path, doc: str, token: str) -> bool:
    """A backticked span counts as a path when it has two segments and its
    first segment exists, so `scripts/old.py` is checked and `owner/repo`
    or a bare `SKILL.md` is not."""
    if (
        NOT_A_PATH_RE.search(token)
        or token[0] in "-@~/#"
        or "/" not in token.rstrip("/")
    ):
        return False
    top = token.split("/")[0]
    return (root / top).exists() or (root / doc).parent.joinpath(top).exists()


def exists_from(root: Path, doc: str, target: str) -> bool:
    target = re.sub(r":\d+$", "", target.split("#")[0])
    return (root / doc).parent.joinpath(target).exists() or (root / target).exists()


def list_recipes(root: Path, s: Settings) -> set[str]:
    if s.task_runner == "npm":
        try:
            scripts = json.loads(read(root, s.runner_file)).get("scripts", {})
        except json.JSONDecodeError as error:
            raise ConfigError(
                f"{s.runner_file} is not valid JSON ({error})."
            ) from error
        return set(scripts)
    command = (
        ["just", "--justfile", s.runner_file, "--summary"]
        if s.task_runner == "just"
        else ["make", "-f", s.runner_file, "-pRrq", ":"]
    )
    try:
        result = subprocess.run(
            command, cwd=root, capture_output=True, text=True, check=False
        )
    except FileNotFoundError as error:
        raise ConfigError(
            f"{command[0]} is not installed; install it or set TASK_RUNNER = None."
        ) from error
    if s.task_runner == "just":
        if result.returncode != 0:
            raise ConfigError(
                f"{' '.join(command)} exited {result.returncode}: {result.stderr.strip()}"
            )
        return set(result.stdout.split())
    recipes, not_target = set(), False
    for line in result.stdout.splitlines():
        match = MAKE_TARGET_RE.match(line)
        if match and not not_target:
            recipes.add(match.group(1))
        not_target = line.startswith("# Not a target:")
    if not recipes:
        raise ConfigError(
            f"{' '.join(command)} listed no target: {result.stderr.strip()}"
        )
    return recipes


def check_documents(
    root: Path, s: Settings, docs: list[str], findings: list[Finding]
) -> None:
    recipes = list_recipes(root, s) if s.task_runner else set()
    mention = None
    if s.task_runner:
        mention = re.compile(
            rf"^{re.escape(MENTION_PREFIX[s.task_runner])} ([A-Za-z0-9_][\w:.-]*)"
        )
    for doc in docs:
        for number, line in outside_fences(read(root, doc)):
            for target in LINK_RE.findall(line):
                if re.match(r"^(https?:|mailto:|#)", target) or exists_from(
                    root, doc, target
                ):
                    continue
                findings.append(
                    Finding(
                        doc,
                        number,
                        "doc-link",
                        f"link target {target} does not exist.",
                        "correct the path or remove the link.",
                    )
                )
            for span in CODE_SPAN_RE.findall(line):
                found = mention.match(span) if mention else None
                if found and found.group(1) not in recipes:
                    findings.append(
                        Finding(
                            doc,
                            number,
                            "doc-recipe",
                            f"mentions `{span}`, but {s.runner_file} has no recipe {found.group(1)}.",
                            f"add the recipe to {s.runner_file} or correct the document.",
                        )
                    )
                elif (
                    not found
                    and claims_path(root, doc, span)
                    and span not in s.ignore_paths
                    and not exists_from(root, doc, span)
                ):
                    findings.append(
                        Finding(
                            doc,
                            number,
                            "doc-path",
                            f"mentions {span}, which does not exist.",
                            "correct or remove the mention; list it in IGNORE_PATHS only when it is deliberately not a repository path.",
                        )
                    )


def design_marked(main_file: Path) -> bool:
    """Whether a SKILL.md carries both halves of the type marker of a harness
    design document. Reads frontmatter lines only, never the body, and needs
    no YAML library: the description (plain, quoted, or a block scalar) starts
    with [HARNESS.md], and a `type: harness-design` line sits under `metadata`."""
    prefix = typed = False
    key, awaiting_description = None, False
    try:
        # Bytes, decoded line by line: nothing after the frontmatter is read.
        with main_file.open("rb") as handle:
            if handle.readline().decode("utf-8-sig").strip() != "---":
                return False
            for raw in handle:
                line = raw.decode("utf-8").rstrip("\r\n")
                if line.strip() == "---":
                    return prefix and typed
                top = TOP_KEY_RE.match(line)
                if top:
                    key, value = top.group(1), top.group(2).strip()
                    awaiting_description = False
                    if key == "description":
                        if not value or BLOCK_SCALAR_RE.match(value):
                            awaiting_description = True
                        else:
                            prefix = value.lstrip("\"'").startswith(MARKER_PREFIX)
                elif line[:1] in (" ", "\t") and line.strip():
                    if awaiting_description:
                        prefix = line.strip().lstrip("\"'").startswith(MARKER_PREFIX)
                        awaiting_description = False
                    elif key == "metadata" and MARKER_TYPE_RE.match(line):
                        typed = True
    except UnicodeDecodeError:
        # Not a design document as far as this reader can tell: the file is
        # then read as a knowledge file, and that read stops the check.
        return False
    return False  # the frontmatter never closes


def design_units(root: Path, s: Settings) -> list[str]:
    """The directories inside a knowledge directory that are one design
    document each: every one whose SKILL.md carries the type marker, and the
    configured DESIGN_DOC when it lies there. A marked SKILL.md directly in a
    knowledge directory makes no unit: it would swallow the whole directory."""
    bases = [root / os.path.normpath(rel) for rel in s.knowledge_dirs]
    found: set[Path] = set()
    for base in bases:
        for main_file in base.rglob(MAIN_FILE):
            if (
                main_file.parent != base
                and Path(os.path.realpath(main_file)).is_relative_to(root)
                and main_file.is_file()
                and design_marked(main_file)
            ):
                found.add(main_file.parent)
    if s.design_doc is not None:
        doc = root / os.path.normpath(s.design_doc)
        if (doc / MAIN_FILE).is_file() and any(base in doc.parents for base in bases):
            found.add(doc)
    outermost = [d for d in found if not any(o in d.parents for o in found)]
    return sorted(d.relative_to(root).as_posix() for d in outermost)


def knowledge_files(root: Path, s: Settings, units: list[str]) -> list[str]:
    """Every .md file of the knowledge directories outside a design document."""
    files = set()
    for rel in s.knowledge_dirs:
        files.update(
            p.relative_to(root).as_posix()
            for p in (root / os.path.normpath(rel)).rglob("*.md")
            if p.is_file()
        )
    return sorted(
        f for f in files if not any(f.startswith(f"{unit}/") for unit in units)
    )


def check_reachable(
    root: Path, s: Settings, files: list[str], units: list[str], findings: list[Finding]
) -> None:
    text = read(root, s.entrypoint)
    base = (root / s.entrypoint).parent
    targets = {(base / t.split("#")[0]).resolve() for t in LINK_RE.findall(text)}

    def referenced(rel: str) -> bool:
        relative_to_entry = Path(os.path.relpath(root / rel, base)).as_posix()
        return (
            rel in text
            or relative_to_entry in text
            or (root / rel).resolve() in targets
        )

    for unit in units:
        main_file = f"{unit}/{MAIN_FILE}"
        if referenced(main_file):
            continue
        findings.append(
            Finding(
                main_file,
                None,
                "knowledge-reachable",
                f"is the main file of the harness design document {unit}/, which {s.entrypoint} does not reference.",
                f"when the document is this project's design, name this file in one line of {s.entrypoint} as the design to open only when the harness is checked or changed; otherwise move the directory out of the knowledge directory or delete it.",
            )
        )
    for rel in files:
        if referenced(rel):
            continue
        findings.append(
            Finding(
                rel,
                None,
                "knowledge-reachable",
                f"is not referenced from {s.entrypoint}.",
                f"add a when-to-read pointer to it in {s.entrypoint}, or delete the file.",
            )
        )


def section(text: str, heading: str) -> str | None:
    lines = text.splitlines()
    for start, line in enumerate(lines):
        if line.rstrip() == heading.rstrip():
            level = (
                len(HEADING_RE.match(line).group(1)) if HEADING_RE.match(line) else 7
            )
            end = start + 1
            while end < len(lines):
                other = HEADING_RE.match(lines[end])
                if other and len(other.group(1)) <= level:
                    break
                end += 1
            return "\n".join(lines[start + 1 : end])
    return None


def neutral(text: str, own_names: set[str]) -> dict[str, set[str] | int]:
    """What a translation keeps unchanged: link targets, code, and table rows."""
    links, code, fenced_lines, rows, fenced = set(), set(), set(), 0, False
    for line in text.splitlines():
        if FENCE_RE.match(line):
            fenced = not fenced
            continue
        if fenced:
            if line.strip():
                fenced_lines.add(line.strip())
            continue
        links.update(
            t
            for t in LINK_RE.findall(line)
            if Path(t.split("#")[0]).name not in own_names
        )
        code.update(CODE_SPAN_RE.findall(line))
        rows += line.lstrip().startswith("|")
    return {
        "link targets": links,
        "code spans": code,
        "code block lines": fenced_lines,
        "table rows": rows,
    }


def check_mirrors(root: Path, s: Settings, findings: list[Finding]) -> None:
    for first, second, sections in s.mirror_pairs:
        texts = (read(root, first), read(root, second))
        names = {Path(first).name, Path(second).name}
        for heading_a, heading_b in sections or [("", "")]:
            parts = (
                [texts[0], texts[1]]
                if not heading_a
                else [section(texts[0], heading_a), section(texts[1], heading_b)]
            )
            label = (
                "the whole file"
                if not heading_a
                else f'section "{heading_a}" / "{heading_b}"'
            )
            missing = [f for f, part in zip((first, second), parts) if part is None]
            if missing:
                findings.append(
                    Finding(
                        missing[0],
                        None,
                        "mirror-pair",
                        f"has no heading for {label} of the mirror pair {first} / {second}.",
                        "restore the heading, or correct the pair in MIRROR_PAIRS if the section was renamed in both.",
                    )
                )
                continue
            a, b = neutral(parts[0], names), neutral(parts[1], names)
            for key in a:
                if a[key] == b[key]:
                    continue
                if isinstance(a[key], int):
                    detail = f"{a[key]} vs {b[key]}"
                else:
                    detail = f"only in {first}: {sorted(a[key] - b[key])[:5]}; only in {second}: {sorted(b[key] - a[key])[:5]}"
                findings.append(
                    Finding(
                        second,
                        None,
                        "mirror-pair",
                        f"{label} differs from {first} in {key} ({detail}).",
                        f"edit {second} to match {first}; {first} is the source side of the mirror pair.",
                    )
                )


def check_required_paths(root: Path, s: Settings, findings: list[Finding]) -> None:
    for rel in s.required_paths:
        path = root / rel
        wants_directory = rel.endswith("/")
        if path.is_dir() if wants_directory else path.exists():
            continue
        kind = "directory" if wants_directory else "path"
        findings.append(
            Finding(
                rel,
                None,
                "required-path",
                f"is a {kind} the harness needs to exist, and it does not exist.",
                "create it, or remove it from REQUIRED_PATHS; where the project keeps an anchor document (DESIGN_DOC), amend that document first.",
            )
        )


def check_design_doc(root: Path, s: Settings, findings: list[Finding]) -> None:
    if s.design_doc is None:
        return
    if not (root / s.design_doc / MAIN_FILE).is_file():
        findings.append(
            Finding(
                s.design_doc,
                None,
                "design-doc",
                f"is configured as the harness design document, and it is not a directory that holds {MAIN_FILE}.",
                f"restore the directory and its {MAIN_FILE}, or correct DESIGN_DOC to the directory (never a file) that holds it; or, when the project no longer keeps a design document, set DESIGN_DOC = None and DESIGN_VALIDATOR = None.",
            )
        )
        return
    if s.design_validator is None:
        return
    command = [*s.design_validator, s.design_doc]
    try:
        result = subprocess.run(
            command, cwd=root, capture_output=True, text=True, check=False
        )
    except OSError as error:
        raise ConfigError(
            f"DESIGN_VALIDATOR could not be started ({' '.join(command)}: {error}); correct the command or set it to None."
        ) from error
    if result.returncode != 0:
        output = (result.stderr.strip() or result.stdout.strip()).splitlines()
        detail = " | ".join(output[:5]) or "no output"
        findings.append(
            Finding(
                s.design_doc,
                None,
                "design-format",
                f"{' '.join(command)} exited {result.returncode}: {detail}",
                f"run the command and correct the document in {s.design_doc} until it exits 0.",
            )
        )


def frontmatter(text: str) -> dict[str, str] | None:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    fields: dict[str, str] = {}
    key = None
    for line in lines[1:]:
        if line.strip() == "---":
            return {k: v.strip().strip("\"'") for k, v in fields.items()}
        match = re.match(r"^([A-Za-z][\w-]*):\s*(.*)$", line)
        if match:
            key, value = match.group(1), match.group(2)
            fields[key] = "" if value in (">", ">-", "|", "|-") else value
        elif key and line.startswith((" ", "\t")):
            fields[key] = f"{fields[key]} {line.strip()}".strip()
    return None


def check_tier2(root: Path, s: Settings, findings: list[Finding]) -> None:
    count = len(read(root, s.entrypoint).splitlines())
    if count > s.entrypoint_budget:
        findings.append(
            Finding(
                s.entrypoint,
                None,
                "entrypoint-budget",
                f"has {count} lines; the budget is {s.entrypoint_budget}.",
                "move detail into a knowledge file and leave a when-to-read pointer.",
            )
        )
    for rel in s.skill_dirs:
        for skill in sorted((root / rel).glob("*/SKILL.md")):
            file = skill.relative_to(root).as_posix()
            name = skill.parent.name
            attrs = frontmatter(read(root, file))
            if attrs is None:
                findings.append(
                    Finding(
                        file,
                        1,
                        "skill-frontmatter",
                        "has no frontmatter.",
                        "start the file with --- name / description ---.",
                    )
                )
                continue
            if attrs.get("name") != name:
                findings.append(
                    Finding(
                        file,
                        None,
                        "skill-name",
                        f'name is "{attrs.get("name", "")}", not the directory name.',
                        f"set name: {name}.",
                    )
                )
            elif not SKILL_NAME_RE.match(name) or len(name) > 64:
                findings.append(
                    Finding(
                        file,
                        None,
                        "skill-name",
                        f'"{name}" is not a valid skill name.',
                        "use 1-64 lowercase letters, digits, and single hyphens.",
                    )
                )
            description = attrs.get("description", "")
            if not description or len(description) > 1024:
                findings.append(
                    Finding(
                        file,
                        None,
                        "skill-description",
                        f"description is empty or over 1024 characters ({len(description)}).",
                        "write a 1-1024 character description that names the capability and its triggers.",
                    )
                )


def check_pdd_harness_invariants(
    root: Path, files: list[str], findings: list[Finding]
) -> None:
    """Verify PDD repository-specific harness invariants."""
    claude_skills = root / ".claude" / "skills"
    if (
        not claude_skills.is_symlink()
        or os.readlink(claude_skills) != "../.agents/skills"
    ):
        findings.append(
            Finding(
                ".claude/skills",
                None,
                "skills-symlink",
                ".claude/skills must be a symlink to ../.agents/skills.",
                "run `ln -sfn ../.agents/skills .claude/skills`.",
            )
        )

    for rel in files:
        if not rel.startswith(".agents/knowledge/") or not rel.endswith(".md"):
            continue
        text = read(root, rel)
        first_line = text.splitlines()[0] if text.splitlines() else ""
        if not first_line.startswith("Read this when "):
            findings.append(
                Finding(
                    rel,
                    1,
                    "knowledge-opening",
                    "knowledge file must open with 'Read this when ...'.",
                    "rewrite line 1 to start with 'Read this when '.",
                )
            )

    for rel in [ENTRYPOINT, *files]:
        text = read(root, rel)
        for lineno, line in enumerate(text.splitlines(), start=1):
            if BANNED_LEAK_RE.search(line):
                findings.append(
                    Finding(
                        rel,
                        lineno,
                        "banned-template-leak",
                        "harness document contains unreplaced template or creator marker.",
                        "remove internal harness-creator markers and template placeholders.",
                    )
                )


def run(root: Path, s: Settings) -> list[Finding]:
    validate(root, s)
    findings: list[Finding] = []
    units = design_units(root, s)
    files = knowledge_files(root, s, units)
    docs = list(dict.fromkeys([s.entrypoint, *files, *s.extra_docs]))
    check_documents(root, s, docs, findings)
    check_reachable(root, s, files, units, findings)
    check_mirrors(root, s, findings)
    check_required_paths(root, s, findings)
    check_design_doc(root, s, findings)
    check_pdd_harness_invariants(root, files, findings)
    if s.tier2:
        check_tier2(root, s, findings)
    else:
        print(
            "check_harness: tier 2 (skill frontmatter, entrypoint budget) is off; set TIER2 = True to run it.",
            file=sys.stderr,
        )
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Check the agent harness against the repository it describes.",
        epilog="example: python3 scripts/check_harness.py --root .",
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=Path.cwd(),
        help="repository root (default: current directory)",
    )
    parser.add_argument(
        "--full",
        action="store_true",
        help="print every finding even past 10,000 characters",
    )
    args = parser.parse_args(argv)
    root = args.root.resolve()
    if not root.is_dir():
        parser.print_usage(sys.stderr)
        print(f"check_harness: --root {args.root} is not a directory.", file=sys.stderr)
        return 2
    try:
        findings = run(root, configured())
    except ConfigError as error:
        print(f"check_harness: {error}", file=sys.stderr)
        return 2
    report = {"count": len(findings), "findings": [asdict(f) for f in findings]}
    full = json.dumps(report, indent=2, ensure_ascii=False)
    shown = findings
    if not args.full and len(full) > SUMMARY_LIMIT:
        shown = findings[:SHOWN_WHEN_SUMMARISED]
        report = {
            "count": len(findings),
            "findings": [asdict(f) for f in shown],
            "truncated": True,
        }
        print(
            f"check_harness: showing {len(shown)} of {len(findings)} findings; rerun with --full.",
            file=sys.stderr,
        )
    print(json.dumps(report, indent=2, ensure_ascii=False))
    for finding in shown:
        print(finding.text(), file=sys.stderr)
    print(f"check_harness: {len(findings)} finding(s).", file=sys.stderr)
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
