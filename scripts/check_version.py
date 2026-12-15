#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Verify plugin.json#version is valid SemVer 2.0.0, monotonic against base, and untagged when bumped."""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import sys

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from semver import (  # noqa: E402
    ZERO_SHA,
    GitLookupError,
    compare_semver,
    highest_semver_tag,
    parse_semver,
    read_version_at_ref,
    resolve_commit,
    tag_commit,
)


@dataclass
class VersionFinding:
    file: str
    rule: str
    message: str
    fix: str


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="check_version.py",
        description="Check SemVer 2.0.0 validity, base monotonicity, and release-tag ordering.",
        epilog=(
            "Examples:\n"
            "  scripts/check_version.py\n"
            "  scripts/check_version.py --base origin/main --json"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--repo",
        default=".",
        help="Repository root containing plugin.json (default: current directory).",
    )
    parser.add_argument(
        "--base",
        default="main",
        help="Base git ref to compare against (default: main).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON output on stdout.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    repo = Path(args.repo).resolve()
    if not repo.is_dir():
        print(f"error: --repo is not a directory: {repo}", file=sys.stderr)
        return 2

    manifest_path = repo / "plugin.json"
    if not manifest_path.is_file():
        print(f"error: plugin.json not found in {repo}", file=sys.stderr)
        return 2
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"error: invalid plugin.json: {exc}", file=sys.stderr)
        return 2

    version = manifest.get("version") if isinstance(manifest, dict) else None
    findings: list[VersionFinding] = []
    if not isinstance(version, str) or parse_semver(version) is None:
        findings.append(
            VersionFinding(
                file="plugin.json",
                rule="version-semver",
                message=f'version "{version}" is missing or not valid SemVer 2.0.0.',
                fix="set version to X.Y.Z (or X.Y.Z-prerelease) without a leading 'v'.",
            )
        )
        return _emit(args.json, version, args.base, findings)

    if args.base == ZERO_SHA:
        return _emit(args.json, version, args.base, findings)

    try:
        base_version = read_version_at_ref(repo, args.base)
    except GitLookupError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if base_version is not None and parse_semver(base_version) is not None:
        cmp_val = compare_semver(version, base_version)
        if cmp_val < 0:
            findings.append(
                VersionFinding(
                    file="plugin.json",
                    rule="version-downgrade",
                    message=f"version {version} is lower than {args.base} ({base_version}).",
                    fix=f"keep {base_version} or bump to a higher SemVer version.",
                )
            )
        elif cmp_val > 0:
            _check_tag_order(repo, version, findings)
    elif base_version is None:
        _check_tag_order(repo, version, findings)

    return _emit(args.json, version, args.base, findings)


def _check_tag_order(
    repo: Path, current_version: str, findings: list[VersionFinding]
) -> None:
    head_commit = resolve_commit(repo, "HEAD")
    target_tag = f"v{current_version}"
    existing_commit = tag_commit(repo, target_tag)
    if (
        existing_commit == head_commit
        and read_version_at_ref(repo, "HEAD") == current_version
    ):
        return
    if existing_commit is not None:
        findings.append(
            VersionFinding(
                file="plugin.json",
                rule="version-tag-exists",
                message=f"release tag {target_tag} already exists.",
                fix="bump to a newer version that has not been released.",
            )
        )
        return
    highest = highest_semver_tag(repo)
    if highest is not None and compare_semver(current_version, highest.version) <= 0:
        findings.append(
            VersionFinding(
                file="plugin.json",
                rule="version-below-tag",
                message=(
                    f"version {current_version} is not higher than existing tag {highest.tag}."
                ),
                fix=f"bump to a version higher than {highest.version}.",
            )
        )


def _emit(
    as_json: bool,
    version: object,
    base: str,
    findings: list[VersionFinding],
) -> int:
    ok = len(findings) == 0
    if as_json:
        print(
            json.dumps(
                {
                    "ok": ok,
                    "version": version,
                    "base": base,
                    "finding_count": len(findings),
                    "findings": [asdict(f) for f in findings],
                },
                indent=2,
            )
        )
    elif ok:
        print(f"check_version: OK ({version} against {base})")
    else:
        for item in findings:
            print(
                f"ERROR [{item.rule}] {item.file}: {item.message} Fix: {item.fix}",
                file=sys.stderr,
            )
        print(f"check_version: FAILED ({len(findings)} finding(s))", file=sys.stderr)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
