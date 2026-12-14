#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Generate client-specific plugin manifests from plugin.json."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from clients import all_generated_files  # noqa: E402

SCHEMA_URL = "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json"
PORTABLE_NAME_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]*[a-z0-9])?$")
ALLOWED_TOP_KEYS = frozenset(
    {
        "$schema",
        "name",
        "version",
        "description",
        "author",
        "homepage",
        "repository",
        "license",
        "keywords",
        "extensions",
    }
)
CLAUDE_METADATA_KEYS = (
    "name",
    "version",
    "description",
    "author",
    "homepage",
    "repository",
    "license",
    "keywords",
)


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="gen_manifests.py",
        description=(
            "Generate client-specific manifests (.claude-plugin/plugin.json, "
            ".claude-plugin/marketplace.json, .agents/plugins/marketplace.json) "
            "from plugin.json."
        ),
        epilog=(
            "Examples:\n"
            "  scripts/gen_manifests.py\n"
            "  scripts/gen_manifests.py --check\n"
            "  scripts/gen_manifests.py --repo /path/to/repo --list"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--repo",
        default=".",
        help="Repository root containing plugin.json (default: current directory).",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Check whether generated files are present and up to date without writing.",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="Print relative paths of generated files and exit.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON output on stdout.",
    )
    return parser.parse_args(argv)


def load_plugin_manifest(repo: Path) -> tuple[dict[str, object] | None, list[str]]:
    manifest_path = repo / "plugin.json"
    if not manifest_path.is_file():
        return None, [f"plugin.json not found in {repo}"]
    try:
        raw = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return None, [f"failed to parse plugin.json: {exc}"]

    if not isinstance(raw, dict):
        return None, ["plugin.json must be a JSON object"]

    errors: list[str] = []
    unknown = sorted(set(raw.keys()) - ALLOWED_TOP_KEYS)
    if unknown:
        errors.append(f"plugin.json has unknown top-level keys: {', '.join(unknown)}")
    if raw.get("$schema") != SCHEMA_URL:
        errors.append(f'plugin.json $schema must equal "{SCHEMA_URL}"')

    name = raw.get("name")
    if (
        not isinstance(name, str)
        or not name
        or len(name) > 64
        or "--" in name
        or not PORTABLE_NAME_RE.match(name)
    ):
        errors.append(
            "plugin.json name must be 1-64 chars of lowercase letters, digits, and single hyphens"
        )

    return raw, errors


def build_expected_files(
    manifest: dict[str, object],
) -> tuple[dict[str, str], list[str]]:
    errors: list[str] = []
    name = str(manifest["name"])
    description = manifest.get("description")
    author = manifest.get("author")

    # Portable-Floor-Only: never emit an "agents" field into .claude-plugin/plugin.json.
    claude_plugin: dict[str, object] = {}
    for key in CLAUDE_METADATA_KEYS:
        if key in manifest:
            claude_plugin[key] = manifest[key]

    claude_marketplace: dict[str, object] = {"name": name}
    if isinstance(author, dict) and isinstance(author.get("name"), str):
        claude_marketplace["owner"] = {"name": author["name"]}
    if isinstance(description, str):
        claude_marketplace["description"] = description
    plugin_entry: dict[str, object] = {"name": name, "source": "./"}
    if isinstance(description, str):
        plugin_entry["description"] = description
    claude_marketplace["plugins"] = [plugin_entry]

    extensions = manifest.get("extensions")
    category: str | None = None
    if isinstance(extensions, dict):
        openai_ext = extensions.get("com.openai")
        if isinstance(openai_ext, dict):
            iface = openai_ext.get("interface")
            if isinstance(iface, dict) and isinstance(iface.get("category"), str):
                category = iface["category"].strip()
    if not category:
        errors.append(
            "plugin.json extensions.com.openai.interface.category is required "
            "for .agents/plugins/marketplace.json"
        )
        return {}, errors

    codex_marketplace = {
        "name": name,
        "plugins": [
            {
                "name": name,
                "source": {"source": "local", "path": "./"},
                "policy": {
                    "installation": "AVAILABLE",
                    "authentication": "ON_INSTALL",
                },
                "category": category,
            }
        ],
    }

    outputs = {
        ".claude-plugin/plugin.json": json.dumps(
            claude_plugin, indent=2, ensure_ascii=False
        )
        + "\n",
        ".claude-plugin/marketplace.json": json.dumps(
            claude_marketplace, indent=2, ensure_ascii=False
        )
        + "\n",
        ".agents/plugins/marketplace.json": json.dumps(
            codex_marketplace, indent=2, ensure_ascii=False
        )
        + "\n",
    }
    return outputs, []


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    repo = Path(args.repo).resolve()
    if not repo.is_dir():
        print(f"error: --repo is not a directory: {repo}", file=sys.stderr)
        return 2

    manifest, manifest_errors = load_plugin_manifest(repo)
    if manifest_errors or manifest is None:
        for err in manifest_errors:
            print(f"error: {err}", file=sys.stderr)
        return 1

    expected, gen_errors = build_expected_files(manifest)
    if gen_errors:
        for err in gen_errors:
            print(f"error: {err}", file=sys.stderr)
        return 1

    registered_files = all_generated_files()
    missing_from_registry = sorted(set(expected.keys()) - set(registered_files))
    if missing_from_registry:
        print(
            "error: generated files not declared in scripts/clients.py: "
            + ", ".join(missing_from_registry),
            file=sys.stderr,
        )
        return 1

    sorted_paths = sorted(expected.keys())
    if args.list:
        if args.json:
            print(json.dumps({"files": sorted_paths}, indent=2))
        else:
            for rel_path in sorted_paths:
                print(rel_path)
        return 0

    drift: list[dict[str, str]] = []
    written: list[str] = []
    unchanged: list[str] = []

    for rel_path in sorted_paths:
        target = repo / rel_path
        expected_text = expected[rel_path]
        current_text: str | None = None
        if target.is_file():
            try:
                current_text = target.read_text(encoding="utf-8")
            except OSError as exc:
                print(f"error: cannot read {rel_path}: {exc}", file=sys.stderr)
                return 1

        if current_text == expected_text:
            unchanged.append(rel_path)
            continue

        status = "missing" if current_text is None else "stale"
        if args.check:
            drift.append(
                {
                    "file": rel_path,
                    "status": status,
                    "fix": "run scripts/gen_manifests.py (or `just gen`)",
                }
            )
            continue

        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(expected_text, encoding="utf-8")
        except OSError as exc:
            print(f"error: failed to write {rel_path}: {exc}", file=sys.stderr)
            return 1
        written.append(rel_path)

    if args.check:
        ok = len(drift) == 0
        if args.json:
            print(
                json.dumps({"ok": ok, "drift": drift, "unchanged": unchanged}, indent=2)
            )
        elif drift:
            for item in drift:
                print(
                    f"error: {item['file']} is {item['status']}; {item['fix']}",
                    file=sys.stderr,
                )
        else:
            print(f"gen --check: {len(unchanged)} generated files up to date.")
        return 0 if ok else 1

    if args.json:
        print(
            json.dumps(
                {"ok": True, "written": written, "unchanged": unchanged}, indent=2
            )
        )
    else:
        for rel_path in written:
            print(f"wrote {rel_path}")
        if not written:
            print(f"gen: all {len(unchanged)} generated files already up to date.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
