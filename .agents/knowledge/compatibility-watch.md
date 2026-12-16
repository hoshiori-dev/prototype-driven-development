Read this when reviewing client adapters, upgrading client/SDD tooling, running `just versions`, or retiring temporary workarounds.

# Compatibility Watch Register

Every workaround (generated adapter, deferred validation, or omitted draft feature) stays tracked here with a concrete retirement trigger so temporary shims do not ossify.

| ID | Target & Version | Limitation & Workaround | Re-check Command | Resolved When | Retirement Action |
|---|---|---|---|---|---|
| `W1` | Claude Code (`.claude-plugin/`) | Requires generated `.claude-plugin/plugin.json` and `.claude-plugin/marketplace.json` pointer manifests alongside root `plugin.json`. | `just gen --check` and `claude plugin validate .` (on root without `.claude-plugin/`) | Claude Code natively discovers and validates root `plugin.json` without `.claude-plugin/`. | Remove `.claude-plugin/*` entries from `scripts/clients.py` and `scripts/gen_manifests.py`, delete `.claude-plugin/`, update `client-matrix.md`, and remove `W1`. |
| `W2` | Codex (`.agents/plugins/marketplace.json`) | Local workspace discovery uses generated `.agents/plugins/marketplace.json` + `.codex/config.toml`. | `codex plugin marketplace add .` | Codex discovers root `plugin.json` directly without a local marketplace manifest. | Remove `.agents/plugins/marketplace.json` from `scripts/clients.py` and `scripts/gen_manifests.py`, update `client-matrix.md`, and remove `W2`. |
| `W3` | Devcontainer (`claude`, `codex`, `agy` CLIs) | Proprietary client CLIs are omitted from the Portable-Floor-Only container, leaving live `clients-validate` deferred/unverified in CI and container checks. | `just versions` | Target client CLIs are installed locally or a public conformance CLI validates all three targets. | Document verified versions and dates in `client-matrix.md`, add `clients-validate` recipe in `justfile`, and remove `W3`. |
| `W4` | Agent Plugins v1.1.0 Working Draft | `hooks.json`, `hooks/`, and `assets/icon.png` remain excluded from the shipped v1.0.0 Portable Floor until v1.1.0 stabilizes across targeted clients. | Review `https://raw.githubusercontent.com/agentplugins/agent-plugins-spec/refs/heads/main/spec/1.1.0.md` | Agent Plugins v1.1.0 is published and supported by `claude-code`, `codex`, and `antigravity`. | Add chosen v1.1.0 surfaces to `scripts/check_plugin.py`, `scripts/build_dist.py`, `scripts/check_dist.py`, and `client-matrix.md`, then remove `W4`. |

## Periodic Reclamation

Run before each release tag (or monthly if no release has occurred). Last run: 2026-12-14.

Walk `AGENTS.md`, every file in `.agents/knowledge/`, every skill under `.agents/skills/`, and open GitHub issues to audit:
1. Stale or dead content: verify every documented recipe, file path, and link actually works (`just harness-check` + manual spot check).
2. Rules contradicted by current code or CI workflows.
3. Duplicated rules; keep one authoritative owner and link others.
4. Knowledge files or workflows unreachable from `AGENTS.md`.
5. Triggers or compatibility workarounds whose condition already resolved (`W1`–`W4` above).
6. Over-thick constraints that block nothing in practice.
7. Design drift: check that `plugin-architecture.md`, `spec-workflow.md`, and `platform-settings.md` still reflect reality.
8. Premises check: verify each condition in `AGENTS.md` and `.agents/knowledge/harness-decisions.md` still holds (one maintainer, human review between tasks, specs before shipped changes, multi-year maintenance). Report any premise shift to the user rather than redesigning silently.

Give each finding an explicit disposition (`update`, `reconnect`, `merge`, `thin`, or `delete` with concrete evidence); execute thin/delete only with unambiguous proof or owner approval, then update `Last run:`.
