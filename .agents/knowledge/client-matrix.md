Read this when adding, changing, or testing client support, reviewing `scripts/clients.py` or `scripts/gen_manifests.py`, or verifying authoritative Agent Plugins / client documentation.

# Client Scope & Compatibility Matrix

## Declared Scope

- **Scope**: Multi-client on the **Agent Plugins v1.0.0 Portable Floor** (`claude-code`, `codex`, `antigravity`), registered explicitly in `scripts/clients.py`.
- **Catalogs shipped**: `skills/` (4 portable skills + 3 zero-dependency Python 3.10+ scripts) only. Zero MCP servers, zero packaged agents, zero plugin hooks.
- **Root entrypoint**: single root `AGENTS.md` (no competing `CLAUDE.md`).

## Client Loading Matrix

| Client | Portable Paths | Generated Adapters | Repo Wiring | Local Validation Commands | Verification Status |
|---|---|---|---|---|---|
| `claude-code` | `plugin.json`, `skills/` | `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json` | — | `claude plugin validate .` | Deferred / unverified locally (`claude` CLI absent from container) |
| `codex` | `plugin.json`, `skills/` | `.agents/plugins/marketplace.json` | `.codex/config.toml` | `codex plugin marketplace add .` | Deferred / unverified locally (`codex` CLI absent from container) |
| `antigravity` | `plugin.json`, `skills/` | — (loads root layout natively) | — | `agy plugin validate .` / install from `dist/*.zip` | Deferred / unverified locally (`agy` CLI absent from container) |

Run `just client-footprint <id>` (`claude-code`, `codex`, or `antigravity`) to inspect every path owned by a client before dropping or changing its support.

## Authoritative Outside Specifications & Client Docs

Consult these primary sources when verifying loader behaviour, manifest schemas, or forward-compatible v1.1.0 features (instead of relying on cached prose):

- **Normative specifications (always authoritative for portable packaging):**
  - Agent Plugins spec repo (<https://github.com/agentplugins/agent-plugins-spec>): normative schemas (vendored locally at `scripts/schemas/agent-plugins/1.0.0/plugin.schema.json`), conformance checklists, and spec issues.
  - Agent Plugins v1.0.0 (<https://raw.githubusercontent.com/agentplugins/agent-plugins-spec/refs/heads/main/spec/1.0.0.md>): published portable floor for `plugin.json`, `skills/`, MCP servers, and extensions.
  - Agent Plugins v1.1.0 Working Draft (<https://raw.githubusercontent.com/agentplugins/agent-plugins-spec/refs/heads/main/spec/1.1.0.md>): working draft for `assets/icon.png` and portable `hooks.json` / `hooks/`.
  - Agent Plugins documentation index (<https://agent-plugins.org/llms.txt>): machine-readable documentation index.
  - Agent Skills documentation index (<https://agentskills.io/llms.txt>): normative `SKILL.md` format, frontmatter, and relative `scripts/` rules.
- **Targeted client documentation (registered in `scripts/clients.py`):**
  - Claude Code Plugins (<https://code.claude.com/docs/en/plugins/overview.md>): `.claude-plugin/` manifests and marketplace behaviour.
  - OpenAI / Codex Plugins (<https://developers.openai.com/plugins.md>): `plugin.json`, skills, and `.agents/plugins/marketplace.json`.
  - Antigravity Plugins (<https://antigravity.google/docs/plugins.md>): root plugin bundles and `dist/*.zip` installation.
