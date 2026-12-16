#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Build deterministic release archives (.zip, .tar.gz, .sha256) from a strict allowlist."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import re
import stat
import sys
import tarfile
import zipfile

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from clients import all_generated_files  # noqa: E402
from semver import SEMVER_RE  # noqa: E402

PORTABLE_NAME_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]*[a-z0-9])?$")
FIXED_ZIP_TIME = (2020, 1, 1, 0, 0, 0)
FIXED_TAR_MTIME = 1577836800  # 2020-01-01T00:00:00Z

BASE_ROOT_FILES = (
    "plugin.json",
    "LICENSE",
    "README.md",
)
OPTIONAL_ROOT_FILES = ("README.zh.md",)


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="build_dist.py",
        description=(
            "Build deterministic .zip, .tar.gz, and .sha256 distribution artifacts "
            "from the strict plugin payload allowlist."
        ),
        epilog=(
            "Examples:\n"
            "  scripts/build_dist.py\n"
            "  scripts/build_dist.py --tag v0.1.0 --json\n"
            "  scripts/build_dist.py --repo /path/to/repo --out-dir /tmp/out"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--repo",
        default=".",
        help="Repository root containing plugin.json (default: current directory).",
    )
    parser.add_argument(
        "--out-dir",
        default="dist",
        help="Output directory for release archives (default: <repo>/dist).",
    )
    parser.add_argument(
        "--tag",
        default=None,
        help="Optional release tag vX.Y.Z that must match plugin.json#version.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON output on stdout.",
    )
    return parser.parse_args(argv)


def is_excluded_skill_path(rel_parts: tuple[str, ...]) -> bool:
    for part in rel_parts:
        if part in {"__pycache__", ".pytest_cache", ".ruff_cache", ".DS_Store"}:
            return True
    filename = rel_parts[-1]
    if filename.endswith((".pyc", ".pyo")):
        return True
    if (
        filename.endswith("_test.py")
        or filename.startswith("test_")
        and filename.endswith(".py")
    ):
        return True
    return False


def collect_allowlist(repo: Path) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    files: list[str] = []

    required_root_files = (*BASE_ROOT_FILES, *all_generated_files())
    for rel in required_root_files:
        candidate = repo / rel
        if candidate.is_symlink():
            errors.append(f"shipped payload file {rel} must not be a symlink")
        elif not candidate.is_file():
            hint = (
                "run scripts/gen_manifests.py" if rel.startswith(".") else f"add {rel}"
            )
            errors.append(f"missing required payload file {rel} ({hint})")
        else:
            files.append(rel)

    for rel in OPTIONAL_ROOT_FILES:
        candidate = repo / rel
        if candidate.is_symlink():
            errors.append(f"shipped payload file {rel} must not be a symlink")
        elif candidate.is_file():
            files.append(rel)
        elif candidate.exists():
            errors.append(f"optional payload path {rel} must be a regular file")

    skills_dir = repo / "skills"
    if skills_dir.is_symlink():
        errors.append("skills/ must not be a symlink")
        return [], errors
    if not skills_dir.is_dir():
        errors.append("missing skills/ directory")
        return [], errors

    skill_files: list[str] = []
    for root_str, dirnames, filenames in os.walk(skills_dir, followlinks=False):
        kept_dirs: list[str] = []
        root_path = Path(root_str)
        for d in sorted(dirnames):
            if d in {"__pycache__", ".pytest_cache", ".ruff_cache"}:
                continue
            dpath = root_path / d
            if dpath.is_symlink():
                errors.append(
                    f"symlink inside skills/ is forbidden: {dpath.relative_to(repo).as_posix()}"
                )
            else:
                kept_dirs.append(d)
        dirnames[:] = kept_dirs
        for fname in sorted(filenames):
            file_path = root_path / fname
            if file_path.is_symlink():
                errors.append(
                    f"symlink inside skills/ is forbidden: {file_path.relative_to(repo).as_posix()}"
                )
                continue
            rel_posix = file_path.relative_to(repo).as_posix()
            rel_parts = file_path.relative_to(skills_dir).parts
            if is_excluded_skill_path(rel_parts):
                continue
            skill_files.append(rel_posix)

    if not skill_files:
        errors.append("skills/ contains no shippable files")

    files.extend(sorted(skill_files))
    return sorted(set(files)), errors


def file_is_executable(path: Path) -> bool:
    return bool(path.stat().st_mode & stat.S_IXUSR)


def write_deterministic_zip(
    repo: Path, prefix: str, rel_files: list[str], zip_path: Path
) -> None:
    with zipfile.ZipFile(zip_path, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for rel in rel_files:
            src = repo / rel
            data = src.read_bytes()
            mode = 0o100755 if file_is_executable(src) else 0o100644
            info = zipfile.ZipInfo(filename=f"{prefix}/{rel}", date_time=FIXED_ZIP_TIME)
            info.create_system = 3
            info.external_attr = (mode & 0xFFFF) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(info, data)


def write_deterministic_tar_gz(
    repo: Path, prefix: str, rel_files: list[str], tar_gz_path: Path
) -> None:
    with tar_gz_path.open("wb") as raw_file:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw_file, mtime=0) as gz:
            with tarfile.open(fileobj=gz, mode="w") as tf:
                for rel in rel_files:
                    src = repo / rel
                    data = src.read_bytes()
                    ti = tarfile.TarInfo(name=f"{prefix}/{rel}")
                    ti.size = len(data)
                    ti.mtime = FIXED_TAR_MTIME
                    ti.mode = 0o755 if file_is_executable(src) else 0o644
                    ti.uid = 0
                    ti.gid = 0
                    ti.uname = ""
                    ti.gname = ""
                    tf.addfile(ti, io.BytesIO(data))


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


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

    if not isinstance(manifest, dict):
        print("error: plugin.json must be a JSON object", file=sys.stderr)
        return 1

    name = manifest.get("name")
    version = manifest.get("version")
    if (
        not isinstance(name, str)
        or not name
        or len(name) > 64
        or "--" in name
        or not PORTABLE_NAME_RE.match(name)
    ):
        print("error: plugin.json#name is invalid", file=sys.stderr)
        return 1

    if not isinstance(version, str) or not SEMVER_RE.match(version):
        print(
            f'error: plugin.json#version "{version}" is not valid SemVer (X.Y.Z)',
            file=sys.stderr,
        )
        return 1

    if args.tag is not None:
        if not args.tag.startswith("v") or not SEMVER_RE.match(args.tag[1:]):
            print(
                f'error: --tag "{args.tag}" must match vX.Y.Z (or vX.Y.Z-prerelease)',
                file=sys.stderr,
            )
            return 2
        if args.tag[1:] != version:
            print(
                f"error: --tag {args.tag} does not match plugin.json version {version}",
                file=sys.stderr,
            )
            return 1

    rel_files, errors = collect_allowlist(repo)
    if errors:
        for err in errors:
            print(f"error: {err}", file=sys.stderr)
        return 1

    out_dir_raw = Path(args.out_dir)
    out_dir = out_dir_raw if out_dir_raw.is_absolute() else (repo / out_dir_raw)
    out_dir.mkdir(parents=True, exist_ok=True)

    stem = f"{name}-{version}"
    zip_path = out_dir / f"{stem}.zip"
    tar_gz_path = out_dir / f"{stem}.tar.gz"
    sha_path = out_dir / f"{stem}.sha256"

    write_deterministic_zip(repo, name, rel_files, zip_path)
    write_deterministic_tar_gz(repo, name, rel_files, tar_gz_path)

    hashes = {
        tar_gz_path.name: sha256_file(tar_gz_path),
        zip_path.name: sha256_file(zip_path),
    }
    sha_lines = [f"{hashes[fname]}  {fname}\n" for fname in sorted(hashes)]
    sha_path.write_text("".join(sha_lines), encoding="utf-8")

    if args.json:
        print(
            json.dumps(
                {
                    "ok": True,
                    "name": name,
                    "version": version,
                    "files": rel_files,
                    "artifacts": {
                        "zip": str(zip_path),
                        "tar_gz": str(tar_gz_path),
                        "sha256": str(sha_path),
                    },
                    "sha256": hashes,
                },
                indent=2,
            )
        )
    else:
        print(f"wrote {zip_path}")
        print(f"wrote {tar_gz_path}")
        print(f"wrote {sha_path} ({len(rel_files)} files packaged)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
