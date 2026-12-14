"""Strict SemVer 2.0.0 parsing, comparison, and read-only Git tag/version lookups."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
import subprocess

ZERO_SHA = "0" * 40

SEMVER_RE = re.compile(
    r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"
    r"(?:-((?:0|[1-9]\d*|\d*[A-Za-z-][0-9A-Za-z-]*)"
    r"(?:\.(?:0|[1-9]\d*|\d*[A-Za-z-][0-9A-Za-z-]*))*))?\Z"
)
NUMERIC_ID_RE = re.compile(r"^(?:0|[1-9]\d*)\Z")
SHA_RE = re.compile(r"^[0-9a-f]{40}\Z")


@dataclass(frozen=True)
class SemVer:
    major: int
    minor: int
    patch: int
    prerelease: tuple[int | str, ...]


@dataclass(frozen=True)
class ReleaseTag:
    tag: str
    version: str
    commit: str


class GitLookupError(RuntimeError):
    """Raised when a required git ref lookup fails."""


def parse_semver(version: str) -> SemVer | None:
    match = SEMVER_RE.match(version)
    if not match:
        return None
    major = int(match[1])
    minor = int(match[2])
    patch = int(match[3])
    pre_raw = match[4]
    prerelease: tuple[int | str, ...] = ()
    if pre_raw:
        parts: list[int | str] = []
        for part in pre_raw.split("."):
            parts.append(int(part) if NUMERIC_ID_RE.match(part) else part)
        prerelease = tuple(parts)
    return SemVer(major=major, minor=minor, patch=patch, prerelease=prerelease)


def is_prerelease(version: str) -> bool:
    parsed = parse_semver(version)
    return parsed is not None and len(parsed.prerelease) > 0


def _cmp_num(a: int, b: int) -> int:
    return -1 if a < b else (1 if a > b else 0)


def _cmp_identifier(a: int | str, b: int | str) -> int:
    if isinstance(a, int) and isinstance(b, int):
        return _cmp_num(a, b)
    if isinstance(a, int):
        return -1
    if isinstance(b, int):
        return 1
    return -1 if a < b else (1 if a > b else 0)


def compare_semver(a: str, b: str) -> int:
    pa = parse_semver(a)
    pb = parse_semver(b)
    if pa is None or pb is None:
        raise ValueError(f'invalid SemVer comparison: "{a}" vs "{b}"')
    for x, y in ((pa.major, pb.major), (pa.minor, pb.minor), (pa.patch, pb.patch)):
        c = _cmp_num(x, y)
        if c != 0:
            return c

    la = len(pa.prerelease)
    lb = len(pb.prerelease)
    if la == 0 and lb == 0:
        return 0
    if la == 0:
        return 1
    if lb == 0:
        return -1

    for id_a, id_b in zip(pa.prerelease, pb.prerelease):
        c = _cmp_identifier(id_a, id_b)
        if c != 0:
            return c
    return _cmp_num(la, lb)


def _run_git(repo: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=repo,
        capture_output=True,
        text=True,
        check=False,
    )


def resolve_commit(repo: Path, ref: str) -> str:
    res = _run_git(repo, ["rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"])
    sha = res.stdout.strip()
    if res.returncode != 0 or not SHA_RE.match(sha):
        detail = res.stderr.strip() or "ref not found"
        raise GitLookupError(f'cannot resolve git commit "{ref}": {detail}')
    return sha


def read_version_at_ref(repo: Path, ref: str) -> str | None:
    resolve_commit(repo, ref)
    has_file = _run_git(repo, ["cat-file", "-e", f"{ref}:plugin.json"])
    if has_file.returncode != 0:
        return None
    shown = _run_git(repo, ["show", f"{ref}:plugin.json"])
    if shown.returncode != 0:
        raise GitLookupError(
            f"cannot read plugin.json at {ref}: {shown.stderr.strip()}"
        )
    try:
        import json

        parsed = json.loads(shown.stdout)
    except ValueError as exc:
        raise GitLookupError(f"plugin.json at {ref} is not valid JSON: {exc}") from exc
    if not isinstance(parsed, dict):
        return None
    version = parsed.get("version")
    return version if isinstance(version, str) else None


def tag_commit(repo: Path, tag: str) -> str | None:
    res = _run_git(
        repo, ["rev-parse", "--verify", "--quiet", f"refs/tags/{tag}^{{commit}}"]
    )
    if res.returncode != 0:
        return None
    sha = res.stdout.strip()
    return sha if SHA_RE.match(sha) else None


def list_semver_tags(repo: Path) -> list[ReleaseTag]:
    res = _run_git(
        repo,
        [
            "for-each-ref",
            "--format=%(refname:short) %(objectname) %(*objectname)",
            "refs/tags/v*",
        ],
    )
    if res.returncode != 0:
        raise GitLookupError(
            f"git for-each-ref exited {res.returncode}: {res.stderr.strip()}"
        )
    tags: list[ReleaseTag] = []
    for line in res.stdout.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        parts = stripped.split()
        if len(parts) < 2:
            continue
        tag, object_sha = parts[0], parts[1]
        peeled_sha = parts[2] if len(parts) > 2 else ""
        if not tag.startswith("v"):
            continue
        version = tag[1:]
        if parse_semver(version) is None:
            continue
        commit = peeled_sha if peeled_sha else object_sha
        tags.append(ReleaseTag(tag=tag, version=version, commit=commit))
    from functools import cmp_to_key

    tags.sort(key=cmp_to_key(lambda a, b: compare_semver(a.version, b.version)))
    return tags


def highest_semver_tag(repo: Path) -> ReleaseTag | None:
    tags = list_semver_tags(repo)
    return tags[-1] if tags else None
