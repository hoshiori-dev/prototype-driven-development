#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Audit prototype-to-production handoff contracts for completeness, assets, and anti-anchoring."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

MAX_OUTPUT_CHARS = 10_000

ALLOWLIST_FENCE_LANGS = frozenset(
    {
        "json",
        "jsonc",
        "yaml",
        "yml",
        "openapi",
        "gherkin",
        "mermaid",
        "text",
        "txt",
        "plain",
        "csv",
        "sql",
        "http",
        "graphql",
        "markdown",
        "md",
    }
)

PATH_LEAK_PATTERNS: list[tuple[str, re.Pattern[str], str]] = [
    (
        "path-leak-proto",
        re.compile(r"(?<![A-Za-z0-9_.-])(?:archive/)?proto/[a-z0-9-]+"),
        "Contract references prototype branch/worktree path (proto/<slug> or archive/proto/<slug>).",
    ),
    (
        "path-leak-prototypes",
        re.compile(r"(?<![A-Za-z0-9_.-])prototypes/[a-z0-9-]+"),
        "Contract references fallback prototype directory (prototypes/<slug>).",
    ),
]

IMPL_CODE_PATTERNS: list[tuple[str, re.Pattern[str], str]] = [
    (
        "impl-import",
        re.compile(r"""\bimport\b.+\bfrom\s+['"][^'"]+['"]"""),
        "Implementation ES module import inside non-allowlisted code fence.",
    ),
    (
        "impl-export",
        re.compile(r"\bexport\s+(?:default\s+)?(?:function|const|class)\b"),
        "Implementation export declaration inside non-allowlisted code fence.",
    ),
    (
        "impl-class-extends",
        re.compile(
            r"\bclass\s+[A-Za-z_][A-Za-z0-9_]*\s+extends\s+[A-Za-z_][A-Za-z0-9_]*"
        ),
        "Implementation class inheritance inside non-allowlisted code fence.",
    ),
    (
        "impl-flutter-build",
        re.compile(r"\bWidget\s+build\s*\("),
        "Implementation Flutter Widget build() method inside non-allowlisted code fence.",
    ),
    (
        "impl-jsx-html-tag",
        re.compile(
            r"<(?:div|span|section|main|button|input|form|[A-Z][A-Za-z0-9]*)\b[^>]*>"
        ),
        "Implementation JSX/HTML markup tag inside non-allowlisted code fence.",
    ),
    (
        "impl-reactivity-hook",
        re.compile(
            r"\b(?:useState|useEffect|useMemo|useCallback|useRef|defineProps|defineEmits|createSignal)\s*\("
        ),
        "Implementation UI framework hook/reactivity primitive inside non-allowlisted code fence.",
    ),
]

HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
FENCE_OPEN_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
UNCHECKED_BOX_RE = re.compile(r"^\s*[-*]\s*\[\s\]")
UNRESOLVED_MARKER_RE = re.compile(r"(?i)(?:\bTBD\b|\bTODO\b|\[OPEN\])")
CSS_CUSTOM_PROP_RE = re.compile(r"--[A-Za-z0-9_-]+\s*:")
JSONC_COMMENT_RE = re.compile(r'"(?:\\.|[^"\\])*"|//[^\n]*')
SPECKIT_DIR_RE = re.compile(r"^\d{3,}-[A-Za-z0-9][A-Za-z0-9._-]*$")


class CliError(Exception):
    """Structured CLI error carrying exit code, path, reason, and fix."""

    def __init__(self, exit_code: int, path: str, reason: str, fix: str) -> None:
        super().__init__(reason)
        self.exit_code = exit_code
        self.path = path
        self.reason = reason
        self.fix = fix


def make_finding(
    file_path: str,
    line: int | None,
    rule: str,
    message: str,
    fix: str,
) -> dict[str, object]:
    """Create a normalized finding dictionary."""
    return {
        "file": file_path,
        "line": line,
        "rule": rule,
        "message": message,
        "fix": fix,
    }


def validate_abs_dir(raw_path: str, flag_name: str) -> Path:
    """Validate that a required directory argument is absolute and exists."""
    if not raw_path or not os.path.isabs(raw_path):
        raise CliError(
            2,
            raw_path or "<empty>",
            f"{flag_name} must be an absolute path.",
            f"Pass an absolute directory path to {flag_name}.",
        )
    p = Path(raw_path)
    if not p.is_dir():
        raise CliError(
            2,
            raw_path,
            f"{flag_name} directory does not exist.",
            f"Verify {flag_name} points to an existing directory.",
        )
    return p.resolve()


def validate_optional_abs(raw_path: str | None, flag_name: str) -> Path | None:
    """Validate an optional path argument is absolute if provided."""
    if raw_path is None:
        return None
    if not raw_path or not os.path.isabs(raw_path):
        raise CliError(
            2,
            raw_path or "<empty>",
            f"{flag_name} must be an absolute path.",
            f"Pass an absolute path to {flag_name}.",
        )
    return Path(raw_path).resolve()


def _has_speckit_layout(repo: Path, contract_dir: Path) -> bool:
    """Return True when contract_dir or repo/specs matches Spec-Kit's specs/NNN-<name>/ layout."""
    if (
        contract_dir.parent.name == "specs"
        and SPECKIT_DIR_RE.match(contract_dir.name) is not None
    ):
        return True
    specs_dir = repo / "specs"
    if specs_dir.is_dir():
        try:
            return any(
                entry.is_dir() and SPECKIT_DIR_RE.match(entry.name) is not None
                for entry in specs_dir.iterdir()
            )
        except OSError:
            return False
    return False


def detect_carrier(repo: Path, contract_dir: Path) -> str:
    """Auto-detect spec carrier from repo and contract_dir markers."""
    if (repo / "openspec" / "config.yaml").is_file() or (
        contract_dir / "openspec" / "config.yaml"
    ).is_file():
        return "openspec"
    if (
        (repo / ".specify").exists()
        or (contract_dir / ".specify").exists()
        or _has_speckit_layout(repo, contract_dir)
        or (
            (contract_dir / "spec.md").is_file()
            and (contract_dir / "plan.md").is_file()
        )
    ):
        return "speckit"
    if (
        (contract_dir / "SPEC.md").is_file()
        or (repo / "SPEC.md").is_file()
        or (repo / ".agents" / "knowledge" / "spec-workflow.md").is_file()
    ):
        return "lightweight"
    return "local"


def collect_md_files(contract_dir: Path, carrier: str) -> list[Path]:
    """Collect sorted markdown files for the detected carrier, skipping cache/vcs dirs."""
    if carrier == "lightweight":
        return [
            contract_dir / name
            for name in ("SPEC.md", "PLAN.md")
            if (contract_dir / name).is_file()
        ]
    ignored = {".git", "node_modules", "__pycache__", ".venv"}
    found: list[Path] = []
    for path in sorted(contract_dir.rglob("*.md")):
        rel_parts = path.relative_to(contract_dir).parts
        if any(part in ignored for part in rel_parts):
            continue
        if path.is_file():
            found.append(path)
    return found


def is_fence_close(line: str, fence_char: str, fence_len: int) -> bool:
    """Check whether line closes the currently open code fence."""
    stripped = line.lstrip(" ")
    if len(line) - len(stripped) > 3:
        return False
    if not stripped.startswith(fence_char * fence_len):
        return False
    rest = stripped.lstrip(fence_char)
    return rest.strip() == ""


def parse_fence_open(line: str) -> tuple[str, int, str] | None:
    """Return (char, length, lang) if line opens a fenced code block."""
    match = FENCE_OPEN_RE.match(line)
    if not match:
        return None
    marker = match.group(1)
    info = match.group(2).strip()
    fence_char = marker[0]
    if fence_char == "`" and "`" in info:
        return None
    lang = info.split()[0].lower() if info else ""
    return fence_char, len(marker), lang


def check_completeness(
    contract_dir: Path,
    carrier: str,
    stage3_used: bool,
    md_files: list[Path],
) -> list[dict[str, object]]:
    """Run Check 1: required files, semantic sections, and Decision Questions markers."""
    findings: list[dict[str, object]] = []

    if carrier == "openspec":
        for req in ("proposal.md", "design.md"):
            if not (contract_dir / req).is_file():
                findings.append(
                    make_finding(
                        str(contract_dir / req),
                        None,
                        "missing-required-file",
                        f"OpenSpec contract requires '{req}'.",
                        f"Create {contract_dir / req} with the required handoff section.",
                    )
                )
        specs_root = contract_dir / "specs"
        spec_files = sorted(specs_root.rglob("spec.md")) if specs_root.is_dir() else []
        if not spec_files:
            findings.append(
                make_finding(
                    str(contract_dir / "specs"),
                    None,
                    "missing-required-file",
                    "OpenSpec contract requires at least one 'specs/*/spec.md' file.",
                    f"Add at least one capability delta spec under {contract_dir / 'specs'}/<cap>/spec.md.",
                )
            )
    elif carrier == "speckit":
        req_files = ["spec.md", "plan.md"]
        if stage3_used:
            req_files.append("research.md")
        for req in req_files:
            if not (contract_dir / req).is_file():
                findings.append(
                    make_finding(
                        str(contract_dir / req),
                        None,
                        "missing-required-file",
                        f"Spec-Kit contract requires '{req}'.",
                        f"Create {contract_dir / req} in the contract directory.",
                    )
                )
    elif carrier == "lightweight":
        req_files = ["SPEC.md"]
        if stage3_used:
            req_files.append("PLAN.md")
        for req in req_files:
            if not (contract_dir / req).is_file():
                findings.append(
                    make_finding(
                        str(contract_dir / req),
                        None,
                        "missing-required-file",
                        f"Lightweight SPEC contract requires '{req}'.",
                        f"Create {contract_dir / req} in the contract directory.",
                    )
                )
    else:
        if not md_files:
            findings.append(
                make_finding(
                    str(contract_dir),
                    None,
                    "missing-required-file",
                    "Local handoff contract requires at least one .md file.",
                    f"Write the handoff contract markdown file(s) inside {contract_dir}.",
                )
            )

    if not md_files:
        return findings

    has_brief = False
    has_goals = False
    has_nongoals = False
    has_decision_questions = False
    has_states_matrix = False
    has_interactions = False
    has_acceptance = False
    has_feasibility_pitfalls = False

    for md_path in md_files:
        try:
            lines = md_path.read_text(encoding="utf-8").splitlines()
        except OSError as exc:
            findings.append(
                make_finding(
                    str(md_path),
                    None,
                    "unreadable-file",
                    f"Could not read markdown file: {exc}",
                    "Ensure the markdown file is UTF-8 encoded and readable.",
                )
            )
            continue

        in_fence = False
        fence_char = ""
        fence_len = 0
        decision_section_level: int | None = None

        for idx, line in enumerate(lines, start=1):
            if in_fence:
                if is_fence_close(line, fence_char, fence_len):
                    in_fence = False
                continue

            opened = parse_fence_open(line)
            if opened is not None:
                in_fence = True
                fence_char, fence_len, _ = opened
                continue

            heading_match = HEADING_RE.match(line)
            if heading_match:
                level = len(heading_match.group(1))
                title = heading_match.group(2).strip()
                lower_title = title.lower()

                if (
                    decision_section_level is not None
                    and level <= decision_section_level
                ):
                    decision_section_level = None

                if re.search(r"\bbrief\b", lower_title):
                    has_brief = True
                if re.search(r"\bgoals?\b", lower_title):
                    has_goals = True
                if re.search(r"\bnon-?goals?\b", lower_title):
                    has_nongoals = True
                if re.search(r"\bdecision\s*questions?\b", lower_title):
                    has_decision_questions = True
                    decision_section_level = level
                if re.search(
                    r"\b(?:states?\s*matrix|ui\s+states?|states?)\b", lower_title
                ):
                    has_states_matrix = True
                if re.search(r"\binteractions?\b", lower_title):
                    has_interactions = True
                if re.search(
                    r"\b(?:acceptance(?:\s+criteria|\s+scenarios)?|scenarios?)\b",
                    lower_title,
                ):
                    has_acceptance = True
                if re.search(r"\b(?:feasibility|pitfalls?)\b", lower_title):
                    has_feasibility_pitfalls = True
                if decision_section_level is not None and UNRESOLVED_MARKER_RE.search(
                    title
                ):
                    findings.append(
                        make_finding(
                            str(md_path),
                            idx,
                            "unresolved-decision-question",
                            "Unresolved marker (TBD/TODO/[OPEN]) inside Decision Questions heading.",
                            "Replace TBD/TODO/[OPEN] with the finalized answer before handoff.",
                        )
                    )
                continue

            if decision_section_level is not None:
                if UNCHECKED_BOX_RE.match(line):
                    findings.append(
                        make_finding(
                            str(md_path),
                            idx,
                            "unresolved-decision-question",
                            "Unchecked item '- [ ]' found inside Decision Questions section.",
                            "Resolve the decision question and mark '- [x]' or document the decision.",
                        )
                    )
                elif UNRESOLVED_MARKER_RE.search(line):
                    findings.append(
                        make_finding(
                            str(md_path),
                            idx,
                            "unresolved-decision-question",
                            "Unresolved marker (TBD/TODO/[OPEN]) inside Decision Questions section.",
                            "Replace TBD/TODO/[OPEN] with the finalized answer before handoff.",
                        )
                    )

    if not (has_brief or (has_goals and has_nongoals)):
        findings.append(
            make_finding(
                str(contract_dir),
                None,
                "missing-semantic-section",
                "Missing required semantic section: Brief / Goals & Non-Goals.",
                "Add a 'Brief' or 'Goals & Non-Goals' heading summarizing scope and explicit non-goals.",
            )
        )
    if not has_decision_questions:
        findings.append(
            make_finding(
                str(contract_dir),
                None,
                "missing-semantic-section",
                "Missing required semantic section: Decision Questions.",
                "Add a 'Decision Questions' heading listing resolved design/product decisions.",
            )
        )
    if not has_states_matrix:
        findings.append(
            make_finding(
                str(contract_dir),
                None,
                "missing-semantic-section",
                "Missing required semantic section: States Matrix.",
                "Add a 'States Matrix' heading covering default, empty, loading, error, and edge states.",
            )
        )
    if not has_interactions:
        findings.append(
            make_finding(
                str(contract_dir),
                None,
                "missing-semantic-section",
                "Missing required semantic section: Interactions.",
                "Add an 'Interactions' heading describing user triggers, feedback, and state transitions.",
            )
        )
    if not has_acceptance:
        findings.append(
            make_finding(
                str(contract_dir),
                None,
                "missing-semantic-section",
                "Missing required semantic section: Acceptance.",
                "Add an 'Acceptance' (or 'Acceptance Criteria' / 'Scenarios') heading.",
            )
        )
    if stage3_used and not has_feasibility_pitfalls:
        findings.append(
            make_finding(
                str(contract_dir),
                None,
                "missing-semantic-section",
                "Missing required semantic section for Stage 3: Feasibility & Pitfalls.",
                "Add a 'Feasibility & Pitfalls' heading capturing Stage 3 measurements and pitfalls.",
            )
        )

    return findings


def strip_jsonc_comments(text: str) -> str:
    """Strip // line comments while preserving quoted JSON string literals."""
    return JSONC_COMMENT_RE.sub(
        lambda m: m.group(0) if m.group(0).startswith('"') else "",
        text,
    )


MANIFEST_VERIFICATION_KEYS = (
    "verified",
    "human_verified",
    "human-verified",
    "status",
    "verification",
    "verification_status",
    "result",
)
MANIFEST_IDENTITY_KEYS = (
    "state",
    "name",
    "id",
    "cell",
    "key",
    "label",
    "title",
    "file",
    "path",
)
UNVERIFIED_MANIFEST_RE = re.compile(
    r"\b(?:unverified|not\s+verified|pending|todo|tbd|open|failed|incomplete)\b"
)


def _classify_verification_text(text: str) -> bool | None:
    """Return True if text confirms verification, False if unverified, else None."""
    lv = text.lower().strip()
    if UNVERIFIED_MANIFEST_RE.search(lv) is not None:
        return False
    if (
        "human-verified" in lv
        or "human_verified" in lv
        or re.search(r"\bverified\b", lv) is not None
    ):
        return True
    return None


def _container_verification_status(node: dict[object, object]) -> bool | None:
    """Inspect explicit verification keys directly on a dict; False wins over True."""
    statuses: list[bool] = []
    for k, v in node.items():
        if str(k).lower() not in MANIFEST_VERIFICATION_KEYS:
            continue
        if isinstance(v, bool):
            statuses.append(v)
        elif isinstance(v, str):
            classified = _classify_verification_text(v)
            if classified is not None:
                statuses.append(classified)
    if False in statuses:
        return False
    if True in statuses:
        return True
    return None


def _entry_verification_status(node: object) -> bool | None:
    """Determine verification status of a manifest entry from bool, string, or direct dict fields."""
    if isinstance(node, bool):
        return node
    if isinstance(node, str):
        return _classify_verification_text(node)
    if isinstance(node, dict):
        explicit = _container_verification_status(node)
        if explicit is not None:
            return explicit
        statuses: list[bool] = []
        for k, v in node.items():
            if str(k).lower() in MANIFEST_IDENTITY_KEYS:
                continue
            if isinstance(v, bool):
                statuses.append(v)
            elif isinstance(v, str):
                classified = _classify_verification_text(v)
                if classified is not None:
                    statuses.append(classified)
        if False in statuses:
            return False
        if True in statuses:
            return True
    return None


def inspect_manifest(
    obj: object,
    found_states: set[str],
    state_names: tuple[str, ...],
) -> bool:
    """Walk manifest.json to record only verified states and reject partial verification."""
    verified_any_entry = False
    saw_unverified_entry = False

    def walk(
        node: object,
        inherited: bool | None = None,
        context_states: tuple[str, ...] = (),
    ) -> None:
        nonlocal verified_any_entry, saw_unverified_entry
        if isinstance(node, dict):
            container_status = _container_verification_status(node)
            if container_status is False:
                saw_unverified_entry = True
            next_inherited = (
                container_status if container_status is not None else inherited
            )

            record_states: list[str] = []
            for id_key in MANIFEST_IDENTITY_KEYS:
                for k, v in node.items():
                    if str(k).lower() == id_key and isinstance(v, str):
                        lv = v.lower()
                        for st in state_names:
                            if st in lv and st not in record_states:
                                record_states.append(st)
            if record_states:
                record_status = _entry_verification_status(node)
                effective = (
                    record_status if record_status is not None else next_inherited
                )
                if effective is True:
                    found_states.update(record_states)
                    verified_any_entry = True
                else:
                    saw_unverified_entry = True

            for k, v in node.items():
                lk = str(k).lower()
                if lk in MANIFEST_VERIFICATION_KEYS or lk in MANIFEST_IDENTITY_KEYS:
                    continue
                matched_key_states = tuple(st for st in state_names if st in lk)
                if matched_key_states:
                    v_status = _entry_verification_status(v)
                    effective = v_status if v_status is not None else next_inherited
                    if isinstance(v, (dict, list)) and v_status is None:
                        if not v:
                            saw_unverified_entry = True
                        else:
                            walk(v, next_inherited, matched_key_states)
                    elif effective is True:
                        found_states.update(matched_key_states)
                        verified_any_entry = True
                    else:
                        saw_unverified_entry = True
                elif isinstance(v, (dict, list)):
                    walk(v, next_inherited, context_states)
        elif isinstance(node, list):
            if not node and context_states:
                saw_unverified_entry = True
            for item in node:
                walk(item, inherited, context_states)
        elif isinstance(node, str):
            lv = node.lower()
            matched = tuple(st for st in state_names if st in lv) or context_states
            if matched:
                txt_status = _classify_verification_text(lv)
                effective = txt_status if txt_status is not None else inherited
                if effective is True:
                    found_states.update(matched)
                    verified_any_entry = True
                else:
                    saw_unverified_entry = True

    walk(obj)
    return verified_any_entry and not saw_unverified_entry


def check_assets(
    tokens_path: Path | None,
    states_dir: Path | None,
) -> list[dict[str, object]]:
    """Run Check 2: validate optional --tokens file and --states-dir directory."""
    findings: list[dict[str, object]] = []

    if tokens_path is not None:
        if not tokens_path.is_file():
            findings.append(
                make_finding(
                    str(tokens_path),
                    None,
                    "tokens-missing",
                    "Tokens file does not exist.",
                    "Export design tokens to a .json, .jsonc, or .css file and pass its path.",
                )
            )
        else:
            suffix = tokens_path.suffix.lower()
            try:
                content = tokens_path.read_text(encoding="utf-8")
            except OSError as exc:
                findings.append(
                    make_finding(
                        str(tokens_path),
                        None,
                        "tokens-unreadable",
                        f"Could not read tokens file: {exc}",
                        "Ensure the tokens file is UTF-8 encoded and readable.",
                    )
                )
                content = ""

            if suffix in (".json", ".jsonc"):
                try:
                    parsed = json.loads(strip_jsonc_comments(content))
                    if not isinstance(parsed, dict):
                        findings.append(
                            make_finding(
                                str(tokens_path),
                                None,
                                "tokens-invalid-json",
                                "Tokens JSON/JSONC root must be a JSON object.",
                                "Wrap design tokens in a top-level JSON object {...}.",
                            )
                        )
                except json.JSONDecodeError as exc:
                    findings.append(
                        make_finding(
                            str(tokens_path),
                            exc.lineno,
                            "tokens-invalid-json",
                            f"Invalid JSON/JSONC in tokens file: {exc.msg}",
                            "Fix JSON syntax (only // comments are stripped).",
                        )
                    )
            elif suffix == ".css":
                if not CSS_CUSTOM_PROP_RE.search(content):
                    findings.append(
                        make_finding(
                            str(tokens_path),
                            None,
                            "tokens-missing-css-vars",
                            "CSS tokens file contains no '--<name>:' custom properties.",
                            "Define CSS custom properties such as '--color-bg: #111111;' in :root.",
                        )
                    )
            else:
                findings.append(
                    make_finding(
                        str(tokens_path),
                        None,
                        "tokens-unsupported-format",
                        f"Unsupported tokens extension '{suffix or '<none>'}'.",
                        "Use a .json, .jsonc, or .css file for --tokens.",
                    )
                )

    if states_dir is not None:
        if not states_dir.is_dir():
            findings.append(
                make_finding(
                    str(states_dir),
                    None,
                    "states-dir-missing",
                    "States capture directory does not exist.",
                    "Create the states directory with required state captures or manifest.json.",
                )
            )
        else:
            core_states = ("default", "empty", "loading", "error")
            found_core: set[str] = set()
            has_extra_category = False
            extra_re = re.compile(
                r"(?:overflow|long|truncate|scroll|viewport|mobile|tablet|desktop|narrow|wide|\d+x\d+|theme|light|dark)"
            )

            for item in sorted(states_dir.rglob("*")):
                if not item.is_file():
                    continue
                if item.name.startswith(".") or item.name == "manifest.json":
                    continue
                rel_lower = str(item.relative_to(states_dir)).lower()
                for st in core_states:
                    if st in rel_lower:
                        found_core.add(st)
                if extra_re.search(rel_lower):
                    has_extra_category = True

            manifest_path = states_dir / "manifest.json"
            manifest_verified = False
            if manifest_path.is_file():
                try:
                    manifest_data = json.loads(
                        manifest_path.read_text(encoding="utf-8")
                    )
                    if not isinstance(manifest_data, (dict, list)):
                        findings.append(
                            make_finding(
                                str(manifest_path),
                                None,
                                "states-invalid-manifest",
                                "manifest.json must be a JSON object or array.",
                                "Structure manifest.json as an object or list documenting state verification.",
                            )
                        )
                    else:
                        manifest_verified = inspect_manifest(
                            manifest_data, found_core, core_states
                        )
                except (OSError, json.JSONDecodeError) as exc:
                    findings.append(
                        make_finding(
                            str(manifest_path),
                            None,
                            "states-invalid-manifest",
                            f"Failed to parse manifest.json: {exc}",
                            "Fix JSON syntax in manifest.json.",
                        )
                    )

            missing_core = [st for st in core_states if st not in found_core]
            if missing_core:
                findings.append(
                    make_finding(
                        str(states_dir),
                        None,
                        "states-missing-core",
                        f"States directory is missing core state coverage: {', '.join(missing_core)}.",
                        "Capture or document default, empty, loading, and error states in --states-dir.",
                    )
                )
            if not has_extra_category and not manifest_verified:
                findings.append(
                    make_finding(
                        str(states_dir),
                        None,
                        "states-missing-edge-or-manifest",
                        (
                            "States directory lacks overflow/viewport/theme captures "
                            "or a manifest.json documenting verified/human-verified states."
                        ),
                        (
                            "Add overflow/viewport/theme captures or a manifest.json "
                            "recording verified/human-verified states."
                        ),
                    )
                )

    return findings


def check_anti_anchoring(md_files: list[Path]) -> list[dict[str, object]]:
    """Run Check 3: path-leak scan on all lines + code scan in non-allowlisted fences."""
    findings: list[dict[str, object]] = []

    for md_path in md_files:
        try:
            lines = md_path.read_text(encoding="utf-8").splitlines()
        except OSError:
            continue

        in_fence = False
        fence_char = ""
        fence_len = 0
        fence_lang = ""

        for idx, line in enumerate(lines, start=1):
            for rule, pattern, msg in PATH_LEAK_PATTERNS:
                if pattern.search(line):
                    findings.append(
                        make_finding(
                            str(md_path),
                            idx,
                            rule,
                            msg,
                            "Remove prototype branch/directory paths from the clean-room contract.",
                        )
                    )

            if in_fence:
                if is_fence_close(line, fence_char, fence_len):
                    in_fence = False
                    fence_lang = ""
                    continue
                if fence_lang not in ALLOWLIST_FENCE_LANGS:
                    for rule, pattern, msg in IMPL_CODE_PATTERNS:
                        if pattern.search(line):
                            findings.append(
                                make_finding(
                                    str(md_path),
                                    idx,
                                    rule,
                                    f"{msg} (fence: '{fence_lang or 'untagged'}')",
                                    (
                                        "Replace prototype UI/framework implementation code with "
                                        "implementation-free behavior tables, schemas, or mermaid/gherkin."
                                    ),
                                )
                            )
            else:
                opened = parse_fence_open(line)
                if opened is not None:
                    in_fence = True
                    fence_char, fence_len, fence_lang = opened

    return findings


def format_text_report(data: dict[str, object]) -> str:
    """Format check_handoff results as human-readable text."""
    findings = data.get("findings", [])
    status = "PASS" if data.get("ok") else "FAIL"
    lines = [
        f"Handoff Check: {status}",
        f"Carrier: {data.get('carrier')}",
        f"Contract Dir: {data.get('contract_dir')}",
        f"Findings: {data.get('finding_count')}",
    ]
    if isinstance(findings, list) and findings:
        lines.append("")
        for f in findings:
            if not isinstance(f, dict):
                continue
            loc = (
                f"{f['file']}:{f['line']}"
                if f.get("line") is not None
                else str(f["file"])
            )
            lines.append(f"[{f['rule']}] {loc}")
            lines.append(f"  Reason: {f['message']}")
            lines.append(f"  Fix: {f['fix']}")
    return "\n".join(lines)


def apply_truncation_text(text: str, full: bool, output_file: str | None) -> str:
    """Guard stdout text output at ~10,000 chars unless --full is set."""
    if full or len(text) <= MAX_OUTPUT_CHARS:
        return text
    hint = "\n... [truncated at ~10,000 chars; re-run with --full or --output FILE for full findings]"
    limit = MAX_OUTPUT_CHARS - len(hint)
    cut = text.rfind("\n", 0, limit)
    if cut <= 0:
        cut = limit
    out = text[:cut] + hint
    if output_file:
        out += f"\nFull report written to: {output_file}"
    return out


def apply_truncation_json(
    data: dict[str, object], full: bool, output_file: str | None
) -> str:
    """Serialize JSON, keeping stdout <= 10,000 chars unless --full is set."""
    raw = json.dumps(data, indent=2)
    if full or len(raw) <= MAX_OUTPUT_CHARS:
        return raw
    findings = data.get("findings")
    if not isinstance(findings, list):
        return raw
    trimmed = dict(data)
    kept = list(findings)
    hint = "Output truncated to ~10,000 chars. Re-run with --full or --output FILE."
    if output_file:
        hint += f" Full report written to {output_file}."
    while kept:
        kept.pop()
        trimmed["findings"] = kept
        trimmed["truncated"] = True
        trimmed["total_findings"] = len(findings)
        trimmed["shown_findings"] = len(kept)
        trimmed["hint"] = hint
        candidate = json.dumps(trimmed, indent=2)
        if len(candidate) <= MAX_OUTPUT_CHARS:
            return candidate
    return json.dumps(trimmed, indent=2)


def build_parser() -> argparse.ArgumentParser:
    """Construct CLI parser with concrete usage examples."""
    examples = (
        "Examples:\n"
        "  check_handoff.py --repo /abs/app --contract-dir /abs/app/openspec/changes/checkout --json\n"
        "  check_handoff.py --repo /abs/app --contract-dir /abs/app/specs/001-ui "
        "--stage3-used --tokens /abs/app/tokens.jsonc --states-dir /abs/app/states --full\n"
        "  check_handoff.py --repo /abs/app --contract-dir /abs/app/handoff --output /tmp/report.json --json"
    )
    parser = argparse.ArgumentParser(
        prog="check_handoff.py",
        description=(
            "Read-only validator for prototype-to-production handoff contracts "
            "(completeness, assets, and anti-anchoring)."
        ),
        epilog=examples,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--repo", required=True, help="Absolute path to target repository."
    )
    parser.add_argument(
        "--contract-dir",
        required=True,
        help="Absolute path to compiled contract directory.",
    )
    parser.add_argument(
        "--carrier",
        choices=["openspec", "speckit", "lightweight", "local"],
        default=None,
        help="Spec carrier format (auto-detected if omitted).",
    )
    parser.add_argument(
        "--stage3-used",
        action="store_true",
        help="Require Stage 3 artifacts (research.md / PLAN.md) and Feasibility & Pitfalls.",
    )
    parser.add_argument(
        "--tokens",
        default=None,
        help="Optional absolute path to exported tokens file (.json, .jsonc, or .css).",
    )
    parser.add_argument(
        "--states-dir",
        default=None,
        help="Optional absolute path to state-matrix captures / manifest directory.",
    )
    parser.add_argument(
        "--json", action="store_true", help="Emit JSON output on stdout."
    )
    parser.add_argument(
        "--full", action="store_true", help="Disable ~10,000 char output guard."
    )
    parser.add_argument(
        "--output", default=None, help="Write full untruncated output to FILE."
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint."""
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        repo = validate_abs_dir(args.repo, "--repo")
        contract_dir = validate_abs_dir(args.contract_dir, "--contract-dir")
        tokens_path = validate_optional_abs(args.tokens, "--tokens")
        states_dir = validate_optional_abs(args.states_dir, "--states-dir")
    except CliError as err:
        print(f"Error [{err.path}]: {err.reason}\nFix: {err.fix}", file=sys.stderr)
        return err.exit_code

    carrier = args.carrier or detect_carrier(repo, contract_dir)
    md_files = collect_md_files(contract_dir, carrier)

    findings: list[dict[str, object]] = []
    findings.extend(
        check_completeness(contract_dir, carrier, args.stage3_used, md_files)
    )
    findings.extend(check_assets(tokens_path, states_dir))
    findings.extend(check_anti_anchoring(md_files))

    ok = len(findings) == 0
    payload: dict[str, object] = {
        "ok": ok,
        "repo": str(repo),
        "contract_dir": str(contract_dir),
        "carrier": carrier,
        "stage3_used": bool(args.stage3_used),
        "scanned_markdown_files": len(md_files),
        "finding_count": len(findings),
        "findings": findings,
    }

    full_rendered = (
        json.dumps(payload, indent=2) if args.json else format_text_report(payload)
    )
    if args.output:
        try:
            out_path = Path(args.output)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(full_rendered + "\n", encoding="utf-8")
        except OSError as exc:
            print(
                f"Error [{args.output}]: Failed to write --output file: {exc}\n"
                "Fix: Verify the output path is writable.",
                file=sys.stderr,
            )
            return 2

    if args.json:
        print(apply_truncation_json(payload, args.full, args.output))
    else:
        print(apply_truncation_text(full_rendered, args.full, args.output))

    if not ok:
        for f in findings[:20]:
            loc = (
                f"{f['file']}:{f['line']}"
                if f.get("line") is not None
                else str(f["file"])
            )
            print(
                f"[{f['rule']}] {loc}: {f['message']} | Fix: {f['fix']}",
                file=sys.stderr,
            )
        if len(findings) > 20:
            print(
                f"... and {len(findings) - 20} more finding(s).",
                file=sys.stderr,
            )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
