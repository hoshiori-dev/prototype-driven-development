#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Directly validate built release archives (.zip, .tar.gz, .sha256) without extracting to disk."""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import hashlib
import json
from pathlib import Path, PurePosixPath
import posixpath
import re
import stat
import sys
import tarfile
import zipfile

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from clients import all_generated_files  # noqa: E402
from semver import parse_semver  # noqa: E402

FORBIDDEN_PREFIXES = (
    "scripts/",
    "tests/",
    "specs/",
    ".github/",
    ".devcontainer/",
    ".agents/knowledge/",
    ".agents/skills/",
    ".claude/",
    ".codex/",
    "AGENTS.md",
    "CLAUDE.md",
    "justfile",
    ".pre-commit-config.yaml",
    ".betterleaks.toml",
    ".editorconfig",
)
BASE_ALLOWED_ROOTS = frozenset({"plugin.json", "LICENSE", "README.md", "README.zh.md"})
MD_LINK_RE = re.compile(r"\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
HTML_ATTR_RE = re.compile(r"""(?:href|src)\s*=\s*["']([^"']+)["']""", re.IGNORECASE)
CODE_SPAN_RE = re.compile(r"`[^`\n]+`")
FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})")


@dataclass
class DistFinding:
    target: str
    rule: str
    message: str
    fix: str


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="check_dist.py",
        description="Validate built dist/ archives, SHA-256 checksums, entry allowlists, and packaged README links.",
        epilog=(
            "Examples:\n"
            "  scripts/check_dist.py\n"
            "  scripts/check_dist.py --repo /path/to/repo --dist-dir dist --json"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--repo",
        default=".",
        help="Repository root containing plugin.json (default: current directory).",
    )
    parser.add_argument(
        "--dist-dir",
        default="dist",
        help="Directory holding release archives (default: <repo>/dist).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON output on stdout.",
    )
    return parser.parse_args(argv)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def is_allowed_payload_rel(rel: str, allowed_generated: frozenset[str]) -> bool:
    if rel in BASE_ALLOWED_ROOTS or rel in allowed_generated:
        return True
    if rel.startswith("skills/"):
        parts = PurePosixPath(rel).parts
        if any(
            p in {"__pycache__", ".pytest_cache", ".ruff_cache", ".DS_Store"}
            for p in parts
        ):
            return False
        if rel.endswith((".pyc", ".pyo", "_test.py")):
            return False
        fname = parts[-1]
        if fname.startswith("test_") and fname.endswith(".py"):
            return False
        return True
    return False


def validate_entry_path(
    raw_name: str,
    prefix: str,
    archive_label: str,
    allowed_generated: frozenset[str],
    findings: list[DistFinding],
) -> str | None:
    if raw_name.startswith("/") or "\\" in raw_name:
        findings.append(
            DistFinding(
                target=f"{archive_label}:{raw_name}",
                rule="archive-unsafe-path",
                message=f"archive entry '{raw_name}' uses an absolute path or backslash.",
                fix="rebuild archives using scripts/build_dist.py.",
            )
        )
        return None
    parts = raw_name.split("/")
    if any(part == ".." for part in parts):
        findings.append(
            DistFinding(
                target=f"{archive_label}:{raw_name}",
                rule="archive-path-traversal",
                message=f"archive entry '{raw_name}' contains '..' traversal segment.",
                fix="rebuild archives without path traversal.",
            )
        )
        return None
    expected_prefix = f"{prefix}/"
    if not raw_name.startswith(expected_prefix):
        findings.append(
            DistFinding(
                target=f"{archive_label}:{raw_name}",
                rule="archive-prefix",
                message=f"archive entry '{raw_name}' does not start with '{expected_prefix}'.",
                fix=f"package all files under '{expected_prefix}'.",
            )
        )
        return None

    rel = raw_name[len(expected_prefix) :]
    if not rel or rel.endswith("/"):
        return None

    for forbidden in FORBIDDEN_PREFIXES:
        if rel == forbidden or rel.startswith(forbidden):
            findings.append(
                DistFinding(
                    target=f"{archive_label}:{raw_name}",
                    rule="archive-forbidden-entry",
                    message=f"internal harness or repo file '{rel}' leaked into release archive.",
                    fix="remove internal files from the release payload allowlist.",
                )
            )
            return rel

    if not is_allowed_payload_rel(rel, allowed_generated):
        findings.append(
            DistFinding(
                target=f"{archive_label}:{raw_name}",
                rule="archive-unlisted-entry",
                message=f"entry '{rel}' is outside the explicit plugin payload allowlist.",
                fix="restrict release packaging to plugin.json, LICENSE, README.md, optional README.zh.md, generated manifests, and skills/.",
            )
        )
    return rel


def check_packaged_readme_links(
    readme_rel: str,
    text: str,
    entry_set: set[str],
    archive_label: str,
    findings: list[DistFinding],
) -> None:
    readme_dir = posixpath.dirname(readme_rel)
    in_fence = False
    fence_char = ""
    fence_len = 0

    for line_no, line in enumerate(text.splitlines(), start=1):
        fence_match = FENCE_RE.match(line)
        if fence_match:
            marker = fence_match.group(1)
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
        if in_fence:
            continue

        cleaned = CODE_SPAN_RE.sub("", line)
        targets = [m.group(1) for m in MD_LINK_RE.finditer(cleaned)]
        targets.extend(m.group(1) for m in HTML_ATTR_RE.finditer(cleaned))

        for raw_target in targets:
            if raw_target.startswith(("http://", "https://", "mailto:", "#", "data:")):
                continue
            target_clean = raw_target.split("#", 1)[0].split("?", 1)[0]
            if not target_clean:
                continue
            if target_clean.startswith("/"):
                findings.append(
                    DistFinding(
                        target=f"{archive_label}:{readme_rel}:{line_no}",
                        rule="readme-absolute-link",
                        message=f"packaged {readme_rel} contains non-portable absolute link '{raw_target}'.",
                        fix="replace with a relative link to a packaged file or an external https:// URL.",
                    )
                )
                continue
            joined = posixpath.normpath(
                posixpath.join(readme_dir, target_clean) if readme_dir else target_clean
            )
            if joined.startswith("..") or joined == ".":
                findings.append(
                    DistFinding(
                        target=f"{archive_label}:{readme_rel}:{line_no}",
                        rule="readme-link-escape",
                        message=f"packaged {readme_rel} link '{raw_target}' escapes the archive root.",
                        fix="link only files inside the packaged archive or use an https:// URL.",
                    )
                )
                continue

            if joined not in entry_set and not any(
                e.startswith(f"{joined.rstrip('/')}/") for e in entry_set
            ):
                findings.append(
                    DistFinding(
                        target=f"{archive_label}:{readme_rel}:{line_no}",
                        rule="readme-broken-link",
                        message=(
                            f"packaged {readme_rel} links to '{raw_target}', "
                            "which is absent from the release archive."
                        ),
                        fix="remove or replace the internal link in README before distributing.",
                    )
                )


def verify_checksums(
    dist_dir: Path,
    sha_path: Path,
    zip_path: Path,
    tar_gz_path: Path,
    findings: list[DistFinding],
) -> None:
    if not sha_path.is_file():
        findings.append(
            DistFinding(
                target=str(sha_path),
                rule="dist-sha-missing",
                message=f"checksum file {sha_path.name} is missing.",
                fix="run scripts/build_dist.py (or `just dist`).",
            )
        )
        return

    parsed: dict[str, str] = {}
    for line in sha_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        parts = stripped.split()
        if len(parts) != 2:
            findings.append(
                DistFinding(
                    target=sha_path.name,
                    rule="dist-sha-format",
                    message=f"malformed line in {sha_path.name}: {stripped!r}",
                    fix="regenerate checksums with scripts/build_dist.py.",
                )
            )
            continue
        parsed[parts[1]] = parts[0]

    for archive in (zip_path, tar_gz_path):
        if not archive.is_file():
            continue
        expected = parsed.get(archive.name)
        if expected is None:
            findings.append(
                DistFinding(
                    target=sha_path.name,
                    rule="dist-sha-entry-missing",
                    message=f"{archive.name} is missing from {sha_path.name}.",
                    fix="regenerate archives with scripts/build_dist.py.",
                )
            )
            continue
        actual = sha256_file(archive)
        if actual != expected:
            findings.append(
                DistFinding(
                    target=archive.name,
                    rule="dist-sha-mismatch",
                    message=f"SHA-256 mismatch for {archive.name}: expected {expected}, got {actual}.",
                    fix="rebuild release archives with scripts/build_dist.py.",
                )
            )


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    repo = Path(args.repo).resolve()
    if not repo.is_dir():
        print(f"error: --repo is not a directory: {repo}", file=sys.stderr)
        return 2

    manifest_path = repo / "plugin.json"
    if not manifest_path.is_file():
        print(f"error: plugin.json not found in {repo}", file=sys.stderr)
        return 1
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"error: failed to parse plugin.json: {exc}", file=sys.stderr)
        return 1

    name = manifest.get("name")
    version = manifest.get("version")
    if (
        not isinstance(name, str)
        or not isinstance(version, str)
        or parse_semver(version) is None
    ):
        print(
            "error: plugin.json must define valid string name and SemVer version",
            file=sys.stderr,
        )
        return 1

    dist_raw = Path(args.dist_dir)
    dist_dir = dist_raw if dist_raw.is_absolute() else (repo / dist_raw)
    stem = f"{name}-{version}"
    zip_path = dist_dir / f"{stem}.zip"
    tar_gz_path = dist_dir / f"{stem}.tar.gz"
    sha_path = dist_dir / f"{stem}.sha256"

    findings: list[DistFinding] = []
    allowed_generated = frozenset(all_generated_files())

    for archive in (zip_path, tar_gz_path):
        if not archive.is_file():
            findings.append(
                DistFinding(
                    target=str(archive),
                    rule="dist-archive-missing",
                    message=f"missing release archive {archive.name}.",
                    fix="run scripts/build_dist.py (or `just dist`).",
                )
            )

    verify_checksums(dist_dir, sha_path, zip_path, tar_gz_path, findings)

    zip_entries: set[str] = set()
    tar_entries: set[str] = set()

    if zip_path.is_file():
        try:
            with zipfile.ZipFile(zip_path, "r") as zf:
                for info in zf.infolist():
                    mode = info.external_attr >> 16
                    if stat.S_ISLNK(mode):
                        findings.append(
                            DistFinding(
                                target=f"{zip_path.name}:{info.filename}",
                                rule="archive-symlink",
                                message=f"symlink entry '{info.filename}' is forbidden in zip archive.",
                                fix="remove symlinks from packaged files and rebuild.",
                            )
                        )
                        continue
                    rel = validate_entry_path(
                        info.filename, name, zip_path.name, allowed_generated, findings
                    )
                    if rel is None:
                        continue
                    zip_entries.add(rel)
                    if rel.startswith("skills/") and rel.endswith(".py"):
                        if not (mode & stat.S_IXUSR):
                            findings.append(
                                DistFinding(
                                    target=f"{zip_path.name}:{info.filename}",
                                    rule="archive-script-mode",
                                    message=f"script '{rel}' lost executable permission in zip archive.",
                                    fix=f"chmod +x {rel} and rebuild archive.",
                                )
                            )
                for rel in sorted(zip_entries):
                    if PurePosixPath(rel).name.lower().startswith(
                        "readme"
                    ) and rel.endswith(".md"):
                        text = zf.read(f"{name}/{rel}").decode("utf-8")
                        check_packaged_readme_links(
                            rel, text, zip_entries, zip_path.name, findings
                        )
        except (OSError, zipfile.BadZipFile) as exc:
            findings.append(
                DistFinding(
                    target=zip_path.name,
                    rule="archive-corrupt",
                    message=f"cannot inspect {zip_path.name}: {exc}",
                    fix="rebuild archive with scripts/build_dist.py.",
                )
            )

    if tar_gz_path.is_file():
        try:
            with tarfile.open(tar_gz_path, "r:gz") as tf:
                for member in tf.getmembers():
                    if member.issym() or member.islnk():
                        findings.append(
                            DistFinding(
                                target=f"{tar_gz_path.name}:{member.name}",
                                rule="archive-symlink",
                                message=f"symlink/hardlink entry '{member.name}' is forbidden in tar.gz archive.",
                                fix="remove links from packaged files and rebuild.",
                            )
                        )
                        continue
                    if member.isdir():
                        continue
                    rel = validate_entry_path(
                        member.name, name, tar_gz_path.name, allowed_generated, findings
                    )
                    if rel is None:
                        continue
                    tar_entries.add(rel)
                    if rel.startswith("skills/") and rel.endswith(".py"):
                        if not (member.mode & stat.S_IXUSR):
                            findings.append(
                                DistFinding(
                                    target=f"{tar_gz_path.name}:{member.name}",
                                    rule="archive-script-mode",
                                    message=f"script '{rel}' lost executable permission in tar.gz archive.",
                                    fix=f"chmod +x {rel} and rebuild archive.",
                                )
                            )
        except (OSError, tarfile.TarError) as exc:
            findings.append(
                DistFinding(
                    target=tar_gz_path.name,
                    rule="archive-corrupt",
                    message=f"cannot inspect {tar_gz_path.name}: {exc}",
                    fix="rebuild archive with scripts/build_dist.py.",
                )
            )

    if zip_entries and tar_entries and zip_entries != tar_entries:
        findings.append(
            DistFinding(
                target=stem,
                rule="archive-parity",
                message=(
                    "zip and tar.gz entry sets differ: "
                    f"only_zip={sorted(zip_entries - tar_entries)}, "
                    f"only_tar={sorted(tar_entries - zip_entries)}"
                ),
                fix="rebuild both archives from the same clean tree via scripts/build_dist.py.",
            )
        )

    ok = len(findings) == 0
    if args.json:
        print(
            json.dumps(
                {
                    "ok": ok,
                    "name": name,
                    "version": version,
                    "entry_count": len(zip_entries),
                    "finding_count": len(findings),
                    "findings": [asdict(f) for f in findings],
                },
                indent=2,
            )
        )
    else:
        if ok:
            print(
                f"check_dist: OK ({stem}, {len(zip_entries)} packaged entries verified)"
            )
        else:
            for item in findings:
                print(
                    f"ERROR [{item.rule}] {item.target}: {item.message} Fix: {item.fix}",
                    file=sys.stderr,
                )
            print(f"check_dist: FAILED ({len(findings)} finding(s))", file=sys.stderr)

    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
