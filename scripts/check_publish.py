#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Pre-publication scan for secrets, personal data, attribution, and stray paths.

Scans staged or proposed PR inputs (title, body, commit list, diff) plus
optional repository secret scanning with `betterleaks`.

Usage:
  python3 scripts/check_publish.py --repo . --title-file t.txt --body-file b.md
  python3 scripts/check_publish.py --help

Exit codes:
  0  clean
  1  one or more publication findings
  2  bad arguments
"""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import re
import subprocess
import sys

CO_AUTHOR_PREFIX = "Co-" + "authored-by:"
CONFIGURE_MARKER = "<!-- " + "# CONFIGURE:"
PLACEHOLDER_RE = re.compile(r"\{\{[A-Z0-9_]{2,}\}\}")
ATTRIBUTION_RE = re.compile(
    rf"(?i)(?:{re.escape(CO_AUTHOR_PREFIX)}.*(?:claude|anthropic|codex|openai|gemini|antigravity|copilot|cursor)"
    r"|generated (?:by|with)\s+(?:claude|codex|gemini|chatgpt|copilot|antigravity))"
)
LOCAL_PATH_RE = re.compile(
    r"(?:(?<![A-Za-z0-9_])/(?:home|Users)/[A-Za-z0-9._-]+/|C:\\\\Users\\\\[A-Za-z0-9._-]+\\\\)"
)
HOST_HOME = str(Path.home())
PRIVATE_EMAIL_RE = re.compile(
    r"[A-Za-z0-9._%+-]+@(?!users\.noreply\.github\.com|example\.com|example\.org)[A-Za-z0-9.-]+\.[A-Za-z]{2,}"
)
INTERNAL_REF_RE = re.compile(
    r"(?:"
    + "|".join(
        [
            "harness" + "-md",
            "harness" + "-create",
            "harness" + "-improve",
            "harness" + "-distill",
            "openspec" + "-sdd",
        ]
    )
    + r")"
)


@dataclass(frozen=True)
class Finding:
    source: str
    line: int
    rule: str
    message: str


def scan_text(source: str, text: str) -> list[Finding]:
    """Scan one named text payload for disallowed publication patterns."""
    findings: list[Finding] = []
    is_patch = source.endswith(".patch") or source == "diff"
    current_file = ""
    for lineno, raw in enumerate(text.splitlines(), start=1):
        if is_patch and raw.startswith("diff --git "):
            parts = raw.split(" b/", 1)
            current_file = parts[1].strip() if len(parts) == 2 else ""
            continue
        if is_patch and raw.startswith(("--- ", "+++ ", "@@ ", "index ", "-")):
            # Only inspect added lines ('+...') inside unified diffs.
            continue
        line_text = raw[1:] if (is_patch and raw.startswith("+")) else raw
        is_test_or_validator = current_file.startswith("tests/") or current_file in {
            "scripts/check_plugin.py",
        }
        if PLACEHOLDER_RE.search(line_text) or CONFIGURE_MARKER in line_text:
            findings.append(
                Finding(
                    source,
                    lineno,
                    "template-placeholder",
                    "unreplaced template marker found",
                )
            )
        if HOST_HOME in line_text:
            findings.append(
                Finding(source, lineno, "local-path", "host home directory path leaked")
            )
        elif LOCAL_PATH_RE.search(line_text) and not is_test_or_validator:
            findings.append(
                Finding(
                    source, lineno, "local-path", "machine-specific home path leaked"
                )
            )
        if re.search(rf"(?i){re.escape(CO_AUTHOR_PREFIX)}", line_text):
            findings.append(
                Finding(
                    source,
                    lineno,
                    "ai-attribution",
                    "Co-authored attribution trailer is not allowed",
                )
            )
        elif ATTRIBUTION_RE.search(line_text) and not is_test_or_validator:
            findings.append(
                Finding(
                    source,
                    lineno,
                    "ai-attribution",
                    "AI/tool attribution is not allowed",
                )
            )
        if INTERNAL_REF_RE.search(line_text) and not is_test_or_validator:
            findings.append(
                Finding(
                    source,
                    lineno,
                    "internal-tool-ref",
                    "internal harness reference leaked",
                )
            )
        # Flag raw personal emails in PR metadata and commit messages.
        if not is_patch and PRIVATE_EMAIL_RE.search(line_text):
            findings.append(
                Finding(
                    source, lineno, "personal-email", "non-noreply email address found"
                )
            )
    return findings


def run_betterleaks(target: Path) -> Finding | None:
    """Run betterleaks directory scan and return a Finding on leaks or missing tool."""
    try:
        proc = subprocess.run(
            ["betterleaks", "dir", str(target), "--no-banner", "--redact"],
            capture_output=True,
            text=True,
            check=False,
        )
    except FileNotFoundError:
        return Finding(
            "betterleaks", 0, "tool-missing", "`betterleaks` is not installed on PATH"
        )
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip().splitlines()[-1:] or [
            "leaks found"
        ]
        return Finding("betterleaks", 0, "secret-detected", detail[0])
    return None


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Scan repository and PR/push artifacts before publishing.",
        epilog="Example: python3 scripts/check_publish.py --repo . --title-file title.txt --body-file body.md --json",
    )
    parser.add_argument(
        "--repo", type=Path, help="repository root for betterleaks scan"
    )
    parser.add_argument(
        "--title-file", type=Path, help="file containing proposed PR title"
    )
    parser.add_argument(
        "--body-file", type=Path, help="file containing proposed PR body"
    )
    parser.add_argument("--commits-file", type=Path, help="file containing commit list")
    parser.add_argument("--diff-file", type=Path, help="file containing unified diff")
    parser.add_argument(
        "--skip-betterleaks",
        action="store_true",
        help="skip external betterleaks invocation (text checks only)",
    )
    parser.add_argument(
        "--json", action="store_true", help="emit JSON report on stdout"
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    file_inputs = [
        ("title", args.title_file),
        ("body", args.body_file),
        ("commits", args.commits_file),
        ("diff.patch", args.diff_file),
    ]
    provided_files = [(name, path) for name, path in file_inputs if path is not None]
    if args.repo is None and not provided_files:
        parser.error(
            "provide --repo and/or at least one artifact file (--title-file, --body-file, ...)"
        )

    findings: list[Finding] = []
    for name, path in provided_files:
        if not path.is_file():
            print(f"check_publish: error: missing file {path}", file=sys.stderr)
            return 2
        findings.extend(
            scan_text(name, path.read_text(encoding="utf-8", errors="replace"))
        )

    if not args.skip_betterleaks and args.repo is not None:
        if not args.repo.is_dir():
            print(
                f"check_publish: error: --repo is not a directory: {args.repo}",
                file=sys.stderr,
            )
            return 2
        leak = run_betterleaks(args.repo.resolve())
        if leak is not None:
            findings.append(leak)

    ok = len(findings) == 0
    if args.json:
        print(
            json.dumps({"ok": ok, "findings": [asdict(f) for f in findings]}, indent=2)
        )
    elif ok:
        print("check_publish: OK")
    else:
        for item in findings:
            loc = f"{item.source}:{item.line}" if item.line else item.source
            print(f"{loc}: [{item.rule}] {item.message}", file=sys.stderr)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
