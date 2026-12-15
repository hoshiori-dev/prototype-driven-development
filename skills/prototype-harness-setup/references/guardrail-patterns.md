# Guardrail Patterns

Reference patterns for standalone, repository-owned PDD guardrails. Adapt
each snippet into the target repository's native stack and conventions; never
reference plugin directories or external skills from deposited files.

## 1. Standalone Contamination Gate Patterns

The Contamination Gate enforces two invariants:
1. Production source directories never import or dynamically load prototype or
   workbench paths (`proto/`, `prototypes/`, `workbench/`, `*.proto.*`).
2. Production/main builds and router entrypoints never mount active prototype
   routes or prototype dev-only switchers.

### Stack-Specific Checks

| Stack | Production Roots | Blocked Imports / Patterns | Build / Route Check |
|---|---|---|---|
| **Vite / React / Vue / Svelte** | `src/`, `app/`, `packages/*/src/` | `import ... from '@/prototypes/...'`, `import('@/workbench/...')`, `'proto/...'` | Ensure `vite.config.*` and router files mount no `/proto` or `/workbench` routes in production mode; exclude `prototypes/**` from `tsconfig` build inputs. |
| **Next.js** | `app/`, `pages/`, `src/`, `components/` | Relative or alias imports into `prototypes/`, `workbench/`, `proto/` | Fail if `app/proto*` or `pages/proto*` exists on `main`, or if `next.config.*` enables prototype pages without an explicit non-prod guard. |
| **Electron** | `src/main/`, `src/preload/`, `src/renderer/` | Imports from `prototypes/`, `workbench/`, `proto/` in main, preload, or renderer | Check `electron-builder` / `forge` packaging config excludes `prototypes/**` and `workbench/**`, and `main` never loads a prototype URL in prod. |
| **Tauri** | `src/`, `src-tauri/src/` | JS/TS imports into `prototypes/` or `workbench/`; Rust `include_str!` / module paths pointing to `prototypes/` | Check `src-tauri/tauri.conf.json` `build.frontendDist` points only to production dist (never a prototype workbench dir) and `csp` allows no prototype dev host. |
| **Generic Python / Node GUI** | `src/`, `app/`, `lib/` | Python `import` / `from ... import` or Node `require` / `import` referencing `prototypes`, `workbench`, or `proto_` | Check desktop/server entrypoint mounts no prototype debug panel or fixture loader unless gated behind a dev-only workbench command. |

### Minimal `proto/*` Branch Exemption (Only When Needed)

By default, keep the Contamination Gate active everywhere. Add a branch check
**only** when the repository runs strict pre-commit/CI gates on every branch
and exploratory prototype commits on `proto/*` branches need to bypass
production-only route/packaging checks:
- Read current branch (`git rev-parse --abbrev-ref HEAD` or CI branch env).
- Only exempt if the branch matches `^proto/[a-z0-9-]+$` AND emit a clear
  notice (`Contamination gate: relaxed on proto/* branch; enforced on main`).
- Never exempt `main`, `master`, release branches, or pull requests targeting
  `main`.

### Standalone Node Gate Template (JS/TS / Electron / Tauri Frontend)

Adapt paths and regexes to match the target repository:

```js
#!/usr/bin/env node
import fs from "node:fs";
import path from "node:path";

const ROOT = process.cwd();
const PROD_ROOTS = ["src", "app", "packages"];
// Narrow the `.proto` branch if this repo imports raw Protobuf `.proto` schemas.
const PROTO_IMPORT_RE =
  /\b(?:(?:from|import)\s+["']|(?:require|import)\(\s*["'])(?:(?:[^"']*\/)?(?:prototypes|workbench|proto)(?:\/|["'])|[^"']*\.proto(?:\.[A-Za-z0-9_-]+)?["'])/;
const PROTO_ROUTE_RE = /["'`]\/(?:__proto|prototypes|workbench|proto)(?:\/|["'`])/;
const EXTENSIONS = new Set([".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".vue", ".svelte"]);

const findings = [];

function walk(dir) {
  if (!fs.existsSync(dir)) return;
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    if (entry.name === "node_modules" || entry.name === "dist" || entry.name.startsWith(".")) continue;
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      walk(full);
    } else if (EXTENSIONS.has(path.extname(entry.name))) {
      const rel = path.relative(ROOT, full);
      const lines = fs.readFileSync(full, "utf8").split(/\r?\n/);
      lines.forEach((line, idx) => {
        if (PROTO_IMPORT_RE.test(line)) {
          findings.push(`${rel}:${idx + 1}: production file imports prototype path -> move shared tokens/contracts to production or remove import`);
        }
        if (PROTO_ROUTE_RE.test(line)) {
          findings.push(`${rel}:${idx + 1}: active prototype route/mount in production code -> move route to isolated workbench entrypoint`);
        }
      });
    }
  }
}

for (const root of PROD_ROOTS) walk(path.join(ROOT, root));

if (findings.length > 0) {
  console.error("Contamination gate failed:\n" + findings.map((f) => `  - ${f}`).join("\n"));
  process.exit(1);
}
console.log("Contamination gate passed: zero prototype imports or routes in production roots.");
```

### Standalone Python Gate Template (Python GUI / Tauri Rust + Mixed Repos)

Adapt roots, extensions, and patterns to match the target repository:

```python
#!/usr/bin/env python3
import os
from pathlib import Path
import re
import sys

ROOT = Path.cwd()
PROD_ROOTS = [ROOT / "src", ROOT / "app", ROOT / "lib", ROOT / "src-tauri" / "src"]
IGNORED_DIRS = {"node_modules", "dist", "target", "__pycache__"}
PROTO_MOD = r"(?:prototypes|workbench|proto(?:_[A-Za-z0-9_]+)?)"
PY_IMPORT_RE = re.compile(
    rf"(?:^\s*from\s+\S*\b{PROTO_MOD}\b\S*\s+import\b"
    rf"|^\s*from\s+\S+\s+import\s+[^#\n]*\b{PROTO_MOD}\b"
    rf"|^\s*import\s+[^#\n]*\b{PROTO_MOD}\b"
    rf"|\b(?:import_module|__import__)\(\s*[\"'][^\"']*\b{PROTO_MOD}\b"
    r"|[\"'](?!\/)(?:[^\"']*/)?(?:prototypes|workbench|proto)/)"
)
# Narrow the `.proto` branch if this repo imports raw Protobuf `.proto` schemas.
JS_IMPORT_RE = re.compile(
    r"\b(?:(?:from|import)\s+[\"']|(?:require|import)\(\s*[\"'])"
    r"(?:(?:[^\"']*/)?(?:prototypes|workbench|proto)(?:/|[\"'])"
    r"|[^\"']*\.proto(?:\.[A-Za-z0-9_-]+)?[\"'])"
)
RUST_IMPORT_RE = re.compile(
    rf"(?:^\s*(?:pub(?:\([^)]*\))?\s+)?(?:use|mod)\s+[^/\n]*\b{PROTO_MOD}\b"
    r"|\binclude_(?:str|bytes)!\(\s*\"(?:[^\"]*/)?(?:prototypes|workbench|proto)(?:/|\")"
    r"|#\[path\s*=\s*\"(?:[^\"]*/)?(?:prototypes|workbench|proto)(?:/|\"))"
)
PROTO_ROUTE_RE = re.compile(
    r"[\"'`]/(?:__proto|prototypes|workbench|proto)(?:/|[\"'`])"
)
IMPORT_RES = {
    ".py": PY_IMPORT_RE,
    ".rs": RUST_IMPORT_RE,
    **dict.fromkeys(
        (".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".vue", ".svelte"),
        JS_IMPORT_RE,
    ),
}

findings: list[str] = []
for root in PROD_ROOTS:
    if not root.exists():
        continue
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(
            d for d in dirnames if d not in IGNORED_DIRS and not d.startswith(".")
        )
        for filename in sorted(filenames):
            path = Path(dirpath) / filename
            import_re = IMPORT_RES.get(path.suffix)
            if import_re is None:
                continue
            rel = path.relative_to(ROOT)
            for lineno, line in enumerate(
                path.read_text(encoding="utf-8").splitlines(), 1
            ):
                if import_re.search(line):
                    findings.append(
                        f"{rel}:{lineno}: production file imports/references prototype path -> "
                        "remove reference and implement from clean-room spec"
                    )
                if PROTO_ROUTE_RE.search(line):
                    findings.append(
                        f"{rel}:{lineno}: active prototype route/mount in production code -> "
                        "move route to isolated workbench entrypoint"
                    )

if findings:
    print(
        "Contamination gate failed:\n" + "\n".join(f"  - {f}" for f in findings),
        file=sys.stderr,
    )
    sys.exit(1)
print("Contamination gate passed: zero prototype imports or routes in production roots.")
```

## 2. `.gitignore` Snippet

Append only PDD-specific local state-capture and prototype log ignores:

```gitignore
### Prototype-Driven Development (local visual captures & workbench logs) ###
.agents/handoff/*/states/
.proto-workbench/
*.proto.log
```

If the repository uses Git LFS for state screenshots instead of local
gitignoring, track the agreed screenshot directory in `.gitattributes` and
omit that path from `.gitignore`.

## 3. Multi-Client Permission Deny Templates (`archive/proto/*`)

Add client-appropriate rules blocking reads, searches, and git ref inspections
of archived prototypes (`archive/proto/*`):

### `.claude/settings.json`

Merge into `permissions.deny` without removing existing repository rules:

```json
{
  "permissions": {
    "deny": [
      "Read(archive/proto/**)",
      "Grep(archive/proto/**)",
      "Bash(git show *archive/proto/*)",
      "Bash(git checkout *archive/proto/*)",
      "Bash(git diff *archive/proto/*)",
      "Bash(git log *archive/proto/*)"
    ]
  }
}
```

### `.codex/config.toml` / Other Clients

For clients without fine-grained path-deny arrays, record the explicit shell/file
restriction in the client's workspace policy or `AGENTS.md` ban and configure
read-only/restricted workspace profiles so `archive/proto/*` tags and paths are
never inspected during production implementation.

## 4. Minimal `AGENTS.md` Routing & Contract Outline

Keep `AGENTS.md` additions to at most two lines:

```markdown
- **Prototype workflow:** For GUI prototype planning, isolated prototyping, or clean-room handoff, read `.agents/knowledge/prototype-workflow.md`.
- **Chinese wall:** Never read, diff, or check out `archive/proto/*` tags or branches when implementing production code.
```

Outline for `.agents/knowledge/prototype-workflow.md`:
- Isolation rule: dedicated `proto/<slug>` branch/worktree (or `prototypes/<slug>/` if non-git); never merged into the default branch (`main`/`master`), keeping main commit history free of prototype commits.
- Optional remote showcase: `proto/<slug>` stays local by default; when shared for demo/preview (only after fixture sanitization and explicit human direction), push `proto/<slug>` alone for pulling and delete the remote preview branch after handoff archival.
- Allowed workbench & visual-feedback task-runner commands (noting headless
  native desktop human-verification fallback).
- Asset locations: persistent tokens (`DESIGN.md` / `tokens.json`), change specs
  in the repo's spec carrier, local state captures (`.agents/handoff/<slug>/states/`).
- Chinese-wall reset: archive to `archive/proto/<slug>` before production,
  start a fresh session, and treat `archive/proto/*` as unreadable.
