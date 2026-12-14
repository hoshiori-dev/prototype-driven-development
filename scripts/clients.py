"""Explicit registry of targeted coding-agent clients and their repository footprints."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ClientSpec:
    id: str
    namespace_dir: str
    wiring_files: tuple[str, ...]
    generated_files: tuple[str, ...]
    supports_agents: bool
    doc_url: str


SUPPORTED_CLIENTS: tuple[ClientSpec, ...] = (
    ClientSpec(
        id="claude-code",
        namespace_dir="com.anthropic.claude-code",
        wiring_files=(),
        generated_files=(
            ".claude-plugin/plugin.json",
            ".claude-plugin/marketplace.json",
        ),
        supports_agents=False,
        doc_url="https://code.claude.com/docs/en/plugins/overview.md",
    ),
    ClientSpec(
        id="codex",
        namespace_dir="com.openai",
        wiring_files=(".codex/config.toml",),
        generated_files=(".agents/plugins/marketplace.json",),
        supports_agents=False,
        doc_url="https://developers.openai.com/plugins.md",
    ),
    ClientSpec(
        id="antigravity",
        namespace_dir="com.google.antigravity",
        wiring_files=(),
        generated_files=(),
        supports_agents=False,
        doc_url="https://antigravity.google/docs/plugins.md",
    ),
)


def client_by_id(client_id: str) -> ClientSpec:
    for client in SUPPORTED_CLIENTS:
        if client.id == client_id:
            return client
    known = ", ".join(c.id for c in SUPPORTED_CLIENTS)
    raise ValueError(f'unknown client "{client_id}"; known: {known}')


def all_generated_files() -> tuple[str, ...]:
    seen: list[str] = []
    for client in SUPPORTED_CLIENTS:
        for path in client.generated_files:
            if path not in seen:
                seen.append(path)
    return tuple(sorted(seen))


def known_namespace_dirs() -> frozenset[str]:
    return frozenset(client.namespace_dir for client in SUPPORTED_CLIENTS)


def client_footprint(client: ClientSpec, repo: Path) -> list[str]:
    candidates = [
        client.namespace_dir,
        *client.wiring_files,
        *client.generated_files,
    ]
    existing: list[str] = []
    for rel in sorted(set(candidates)):
        target = repo / rel
        if target.exists() or target.is_symlink():
            existing.append(rel)
    return existing
