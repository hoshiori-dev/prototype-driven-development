#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Decide whether HEAD plugin.json#version should publish a release."""

from __future__ import annotations

import argparse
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
    is_prerelease,
    parse_semver,
    read_version_at_ref,
    resolve_commit,
    tag_commit,
)


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="release_plan.py",
        description="Determine whether HEAD should trigger a versioned release.",
        epilog=(
            "Examples:\n"
            "  scripts/release_plan.py --before HEAD~1\n"
            "  scripts/release_plan.py --dispatch --json\n"
            '  scripts/release_plan.py --dispatch --github-output "$GITHUB_OUTPUT"'
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--repo",
        default=".",
        help="Git repository root containing plugin.json (default: current directory).",
    )
    mode_group = parser.add_mutually_exclusive_group(required=True)
    mode_group.add_argument(
        "--before",
        help="Prior commit SHA before push; skips release when version is unchanged.",
    )
    mode_group.add_argument(
        "--dispatch",
        action="store_true",
        help="Manual dispatch mode: release if HEAD version has no existing v<version> tag.",
    )
    parser.add_argument(
        "--github-output",
        default=None,
        help="Optional GitHub Actions output file to append key=value lines.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON output on stdout.",
    )
    return parser.parse_args(argv)


def emit_plan(
    plan: dict[str, object],
    *,
    as_json: bool,
    github_output: str | None,
) -> None:
    if as_json:
        print(json.dumps(plan, indent=2))
    elif plan["should_release"]:
        print(
            f"release_plan: release {plan['tag']} "
            f"({plan['sha']}, prerelease={str(plan['prerelease']).lower()})"
        )
    else:
        print(f"release_plan: skip ({plan['reason']})")

    if github_output is not None:
        lines = [
            f"should_release={str(plan['should_release']).lower()}",
            f"version={plan['version']}",
            f"tag={plan['tag']}",
            f"prerelease={str(plan['prerelease']).lower()}",
            f"sha={plan['sha']}",
        ]
        for line in lines:
            if "\n" in line or "\r" in line:
                raise ValueError(f"unsafe newline in output line: {line!r}")
        out_path = Path(github_output)
        with out_path.open("a", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    repo = Path(args.repo).resolve()
    if not repo.is_dir():
        print(f"error: --repo is not a directory: {repo}", file=sys.stderr)
        return 2

    try:
        sha = resolve_commit(repo, "HEAD")
        version = read_version_at_ref(repo, "HEAD")
    except GitLookupError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if version is None or parse_semver(version) is None:
        print(
            f"error: HEAD plugin.json version {version!r} is missing or not valid SemVer 2.0.0",
            file=sys.stderr,
        )
        return 2

    tag = f"v{version}"
    prerelease = is_prerelease(version)

    if args.before is not None and args.before != ZERO_SHA:
        try:
            before_version = read_version_at_ref(repo, args.before)
        except GitLookupError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2

        if before_version is None:
            emit_plan(
                {
                    "should_release": False,
                    "version": version,
                    "tag": tag,
                    "prerelease": prerelease,
                    "sha": sha,
                    "reason": f"initial plugin.json introduction at {version}; skipping auto-release",
                },
                as_json=args.json,
                github_output=args.github_output,
            )
            return 0

        if before_version == version:
            emit_plan(
                {
                    "should_release": False,
                    "version": version,
                    "tag": tag,
                    "prerelease": prerelease,
                    "sha": sha,
                    "reason": f"version unchanged ({version})",
                },
                as_json=args.json,
                github_output=args.github_output,
            )
            return 0

        if before_version is not None and parse_semver(before_version) is not None:
            if compare_semver(version, before_version) < 0:
                print(
                    f"error: plugin.json version {version} decreased from {before_version}; refusing to release.",
                    file=sys.stderr,
                )
                return 1

    if tag_commit(repo, tag) is not None:
        emit_plan(
            {
                "should_release": False,
                "version": version,
                "tag": tag,
                "prerelease": prerelease,
                "sha": sha,
                "reason": f"tag {tag} already exists",
            },
            as_json=args.json,
            github_output=args.github_output,
        )
        return 0

    highest = highest_semver_tag(repo)
    if highest is not None and compare_semver(version, highest.version) <= 0:
        print(
            f"error: plugin.json version {version} is not higher than existing tag {highest.tag}; refusing to release.",
            file=sys.stderr,
        )
        return 1

    emit_plan(
        {
            "should_release": True,
            "version": version,
            "tag": tag,
            "prerelease": prerelease,
            "sha": sha,
            "reason": f"release {tag} at {sha}",
        },
        as_json=args.json,
        github_output=args.github_output,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
