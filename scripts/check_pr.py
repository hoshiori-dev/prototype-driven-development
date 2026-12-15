#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Validate a pull request title, body structure, and optional commit subjects.

Usage:
  python3 scripts/check_pr.py --title-file title.txt --body-file body.md --commits-file commits.txt
  python3 scripts/check_pr.py --help

Exit codes:
  0  pull request metadata passes checks
  1  one or more validation findings
  2  bad arguments
"""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import re
import sys

TITLE_MAX = 72
TITLE_RE = re.compile(
    r"^(feat|fix|docs|refactor|test|chore|ci|build|perf|style|revert)"
    r"(\([a-z0-9-]+\))?: [a-z].{0,70}[^.]$"
)
HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
CONFIGURE_MARKER = "<!-- " + "# CONFIGURE:"
ISSUE_REF_RE = re.compile(r"(?i)(?:closes|fixes|resolves)\s+#\d+|#\d+")
NONE_RATIONALE_RE = re.compile(r"(?im)^\s*(?:none|n/a)\b")
ATTRIBUTION_RE = re.compile(
    r"(?i)(?:Co-"
    + r"authored-by:|generated (?:by|with)\s+(?:claude|codex|gemini|chatgpt|copilot|antigravity))"
)
BOT_AUTHORS = {"dependabot[bot]"}


@dataclass(frozen=True)
class Finding:
    field: str
    rule: str
    message: str


def extract_sections(body: str) -> dict[str, str]:
    """Split markdown body by level-2 headings."""
    sections: dict[str, list[str]] = {}
    current: str | None = None
    for line in body.splitlines():
        if line.startswith("## "):
            current = line[3:].strip().lower()
            sections.setdefault(current, [])
        elif current is not None:
            sections[current].append(line)
    return {k: "\n".join(v).strip() for k, v in sections.items()}


def meaningful_text(section_text: str) -> str:
    """Strip HTML comments and whitespace to test whether a section was filled."""
    return HTML_COMMENT_RE.sub("", section_text).strip()


def validate_pr(
    title: str,
    body: str,
    commits: list[str],
    *,
    draft: bool = False,
    allow_no_issue: bool = False,
    author: str | None = None,
) -> list[Finding]:
    """Validate PR title, body sections, checklist, and commit subjects."""
    if author and author in BOT_AUTHORS:
        return []

    findings: list[Finding] = []
    clean_title = title.strip()
    if not clean_title:
        findings.append(Finding("title", "empty-title", "PR title must not be empty"))
    else:
        if len(clean_title) > TITLE_MAX:
            findings.append(
                Finding(
                    "title",
                    "title-length",
                    f"PR title is {len(clean_title)} chars (max {TITLE_MAX})",
                )
            )
        if not TITLE_RE.match(clean_title):
            findings.append(
                Finding(
                    "title",
                    "conventional-title",
                    "PR title must follow Conventional Commits (lowercase imperative subject, no trailing period)",
                )
            )

    if CONFIGURE_MARKER in body:
        findings.append(
            Finding(
                "body",
                "unconfigured-template",
                "body contains unreplaced template marker",
            )
        )
    if ATTRIBUTION_RE.search(body) or ATTRIBUTION_RE.search(clean_title):
        findings.append(
            Finding("body", "ai-attribution", "AI or tool attribution is forbidden")
        )

    sections = extract_sections(body)
    for req in ("what and why", "validation"):
        if req not in sections:
            findings.append(
                Finding("body", "missing-section", f"missing `## {req}` section")
            )
        elif not meaningful_text(sections[req]):
            findings.append(
                Finding(
                    "body", "empty-section", f"`## {req}` has no substantive content"
                )
            )

    related = meaningful_text(sections.get("related work", ""))
    has_issue_or_none = bool(
        ISSUE_REF_RE.search(body) or (related and NONE_RATIONALE_RE.search(related))
    )
    if not allow_no_issue and not has_issue_or_none:
        findings.append(
            Finding(
                "body",
                "missing-issue-link",
                "link an issue (e.g. `Closes #12`) or state explicit `None (...)` rationale in `## Related work`",
            )
        )

    if not draft:
        unchecked = [
            line.strip()
            for line in body.splitlines()
            if re.match(r"^\s*-\s*\[\s\]\s+", line)
        ]
        if unchecked:
            findings.append(
                Finding(
                    "body",
                    "unchecked-checklist",
                    f"{len(unchecked)} unchecked checklist item(s) remain before marking ready",
                )
            )

    for idx, line in enumerate(commits, start=1):
        subject = line.strip()
        if not subject:
            continue
        if re.match(r"^[0-9a-f]{7,40}\s+", subject):
            subject = subject.split(None, 1)[1]
        if subject.startswith("checkpoint:"):
            findings.append(
                Finding(
                    f"commits[{idx}]",
                    "draft-commit",
                    f"draft checkpoint commit left in branch: {subject!r}",
                )
            )
        elif ATTRIBUTION_RE.search(subject):
            findings.append(
                Finding(
                    f"commits[{idx}]",
                    "ai-attribution",
                    f"AI/tool attribution in commit: {subject!r}",
                )
            )

    return findings


def _read_arg_text(value: str | None, file_path: Path | None, label: str) -> str:
    if file_path is not None:
        if not file_path.is_file():
            raise FileNotFoundError(f"missing {label} file: {file_path}")
        return file_path.read_text(encoding="utf-8")
    return value or ""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Validate pull request title, body sections, checklist, and commit subjects.",
        epilog="Example: python3 scripts/check_pr.py --title-file t.txt --body-file b.md --commits-file c.txt",
    )
    parser.add_argument("--title", help="PR title string")
    parser.add_argument("--title-file", type=Path, help="file containing PR title")
    parser.add_argument("--body", help="PR body markdown")
    parser.add_argument(
        "--body-file", type=Path, help="file containing PR body markdown"
    )
    parser.add_argument(
        "--commits-file", type=Path, help="file with one commit subject per line"
    )
    parser.add_argument(
        "--author", help="PR author login (bot authors like dependabot[bot] are exempt)"
    )
    parser.add_argument(
        "--draft",
        action="store_true",
        help="validate as draft (allows unchecked checklist boxes)",
    )
    parser.add_argument(
        "--allow-no-issue",
        action="store_true",
        help="allow PRs without an issue reference or explicit None rationale",
    )
    parser.add_argument("--json", action="store_true", help="emit JSON report")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.title is None and args.title_file is None:
        parser.error("provide --title or --title-file")
    if args.body is None and args.body_file is None:
        parser.error("provide --body or --body-file")

    try:
        title = _read_arg_text(args.title, args.title_file, "title")
        body = _read_arg_text(args.body, args.body_file, "body")
        commits_raw = _read_arg_text(None, args.commits_file, "commits")
    except FileNotFoundError as exc:
        print(f"check_pr: error: {exc}", file=sys.stderr)
        return 2

    findings = validate_pr(
        title,
        body,
        commits_raw.splitlines(),
        draft=args.draft,
        allow_no_issue=args.allow_no_issue,
        author=args.author,
    )
    ok = len(findings) == 0
    if args.json:
        print(
            json.dumps({"ok": ok, "findings": [asdict(f) for f in findings]}, indent=2)
        )
    elif ok:
        print("check_pr: OK")
    else:
        for item in findings:
            print(f"{item.field}: [{item.rule}] {item.message}", file=sys.stderr)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
