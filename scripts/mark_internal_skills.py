#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Ensure every internal skill under .agents/skills/*/SKILL.md declares metadata.internal: "true"."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="mark_internal_skills.py",
        description='Enforce metadata.internal: "true" on every .agents/skills/*/SKILL.md.',
        epilog=(
            "Examples:\n"
            "  scripts/mark_internal_skills.py --check\n"
            "  scripts/mark_internal_skills.py\n"
            "  scripts/mark_internal_skills.py --repo /path/to/repo --json"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--repo",
        default=".",
        help="Repository root (default: current directory).",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verify internal markers without modifying files.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON output on stdout.",
    )
    return parser.parse_args(argv)


def has_internal_marker(fm_lines: list[str]) -> bool:
    for idx, raw in enumerate(fm_lines):
        if raw.startswith((" ", "\t")) or ":" not in raw:
            continue
        key, rest = raw.split(":", 1)
        if key.strip() != "metadata":
            continue
        if rest.strip() != "":
            continue
        j = idx + 1
        while j < len(fm_lines):
            nxt = fm_lines[j]
            stripped = nxt.strip()
            if not stripped or stripped.startswith("#"):
                j += 1
                continue
            if not nxt.startswith((" ", "\t")):
                break
            if ":" in stripped:
                nkey, nval = stripped.split(":", 1)
                if nkey.strip() == "internal":
                    val = nval.strip().strip('"').strip("'").lower()
                    return val == "true"
            j += 1
    return False


def apply_internal_marker(text: str) -> tuple[str, bool]:
    """Return (updated_text, changed). Raises ValueError if frontmatter is missing."""
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        raise ValueError("missing YAML frontmatter opening '---'")
    end_idx: int | None = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        raise ValueError("missing YAML frontmatter closing '---'")

    fm_lines = [ln.rstrip("\r\n") for ln in lines[1:end_idx]]
    if has_internal_marker(fm_lines):
        return text, False

    line_ending = "\r\n" if lines[0].endswith("\r\n") else "\n"
    new_fm: list[str] = []
    inserted = False
    i = 0
    while i < len(fm_lines):
        raw = fm_lines[i]
        if not raw.startswith((" ", "\t")) and ":" in raw:
            key, rest = raw.split(":", 1)
            if key.strip() == "metadata" and rest.strip() == "":
                new_fm.append(raw)
                j = i + 1
                replaced_existing = False
                while j < len(fm_lines):
                    nxt = fm_lines[j]
                    stripped = nxt.strip()
                    if not stripped or stripped.startswith("#"):
                        new_fm.append(nxt)
                        j += 1
                        continue
                    if not nxt.startswith((" ", "\t")):
                        break
                    if (
                        ":" in stripped
                        and stripped.split(":", 1)[0].strip() == "internal"
                    ):
                        indent = re.match(r"^\s*", nxt).group(0) or "  "
                        new_fm.append(f'{indent}internal: "true"')
                        replaced_existing = True
                    else:
                        new_fm.append(nxt)
                    j += 1
                if not replaced_existing:
                    new_fm.append('  internal: "true"')
                inserted = True
                i = j
                continue
        new_fm.append(raw)
        i += 1

    if not inserted:
        new_fm.append("metadata:")
        new_fm.append('  internal: "true"')

    rebuilt = [lines[0]]
    rebuilt.extend(f"{ln}{line_ending}" for ln in new_fm)
    rebuilt.extend(lines[end_idx:])
    return "".join(rebuilt), True


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    repo = Path(args.repo).resolve()
    if not repo.is_dir():
        print(f"error: --repo is not a directory: {repo}", file=sys.stderr)
        return 2

    skills_root = repo / ".agents" / "skills"
    if not skills_root.is_dir():
        if args.json:
            print(
                json.dumps(
                    {"ok": True, "checked": 0, "updated": [], "missing": []}, indent=2
                )
            )
        else:
            print("mark_internal_skills: OK (no .agents/skills/ directory)")
        return 0

    checked = 0
    updated: list[str] = []
    missing: list[str] = []
    errors: list[str] = []

    for entry in sorted(skills_root.iterdir()):
        if not entry.is_dir() or entry.name.startswith("."):
            continue
        skill_md = entry / "SKILL.md"
        rel = f".agents/skills/{entry.name}/SKILL.md"
        if not skill_md.is_file():
            errors.append(f"{rel} is missing")
            continue
        checked += 1
        raw_text = skill_md.read_text(encoding="utf-8")
        try:
            new_text, changed = apply_internal_marker(raw_text)
        except ValueError as exc:
            errors.append(f"{rel}: {exc}")
            continue

        if not changed:
            continue
        if args.check:
            missing.append(rel)
        else:
            skill_md.write_text(new_text, encoding="utf-8")
            updated.append(rel)

    ok = len(errors) == 0 and (not args.check or len(missing) == 0)
    if args.json:
        print(
            json.dumps(
                {
                    "ok": ok,
                    "checked": checked,
                    "updated": updated,
                    "missing": missing,
                    "errors": errors,
                },
                indent=2,
            )
        )
    else:
        for err in errors:
            print(f"error: {err}", file=sys.stderr)
        if args.check:
            for rel in missing:
                print(
                    f'error: {rel} is missing metadata.internal: "true" (run `just mark-internal-skills`)',
                    file=sys.stderr,
                )
            if ok:
                print(f"mark_internal_skills --check: OK ({checked} internal skill(s))")
        else:
            for rel in updated:
                print(f'marked {rel} with metadata.internal: "true"')
            if not updated and ok:
                print(
                    f"mark_internal_skills: OK ({checked} internal skill(s) already marked)"
                )

    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
