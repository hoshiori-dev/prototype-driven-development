"""Unit tests for skills/prototype-handoff/scripts/check_handoff.py."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "skills" / "prototype-handoff" / "scripts" / "check_handoff.py"

CLEAN_SECTIONS = """# Contract

## Brief
Goals & Non-Goals: Build checkout flow; exclude legacy billing migration.

## Decision Questions
- [x] Currency display format: ISO code + symbol.
- Shipping estimator: deferred to phase 2.

## States Matrix
| State | Trigger | Behavior |
|---|---|---|
| default | initial | shows cart summary |
| empty | 0 items | shows empty state CTA |
| loading | fetching | disables submit |
| error | 500 | shows inline retry banner |

## Interactions
- Clicking Submit validates fields and triggers confirmation.

## Acceptance
- Given an empty cart, user sees empty CTA.
"""


def run_cli(
    args: list[str],
    python_bin: str | None = None,
) -> subprocess.CompletedProcess[str]:
    """Execute check_handoff.py via the selected Python interpreter."""
    exe = python_bin or sys.executable
    return subprocess.run(
        [exe, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        check=False,
    )


def build_openspec_contract(repo: Path, contract_dir: Path, extra_md: str = "") -> None:
    """Create a valid OpenSpec contract layout."""
    (repo / "openspec").mkdir(parents=True, exist_ok=True)
    (repo / "openspec" / "config.yaml").write_text(
        "schema: spec-driven\n", encoding="utf-8"
    )
    contract_dir.mkdir(parents=True, exist_ok=True)
    (contract_dir / "proposal.md").write_text(
        "# Proposal\n\n## Brief\nGoals and non-goals.\n\n## Decision Questions\n- [x] Resolved.\n",
        encoding="utf-8",
    )
    (contract_dir / "design.md").write_text(
        "# Design\n\n## States Matrix\nAll states.\n\n## Interactions\nFlows.\n"
        + extra_md,
        encoding="utf-8",
    )
    spec_dir = contract_dir / "specs" / "checkout"
    spec_dir.mkdir(parents=True, exist_ok=True)
    (spec_dir / "spec.md").write_text(
        "# Checkout Spec\n\n## Acceptance\n- Scenario passes.\n",
        encoding="utf-8",
    )


def test_help_and_exit_2_cases(tmp_path: Path) -> None:
    res = run_cli(["--help"])
    assert res.returncode == 0
    assert "Examples:" in res.stdout
    assert "check_handoff.py" in res.stdout

    if Path("/usr/bin/python3").exists():
        res_sys = run_cli(["--help"], python_bin="/usr/bin/python3")
        assert res_sys.returncode == 0

    repo = tmp_path / "repo"
    contract = tmp_path / "contract"
    repo.mkdir()
    contract.mkdir()

    # Non-abs --repo
    assert run_cli(["--repo", "rel", "--contract-dir", str(contract)]).returncode == 2
    # Non-abs --contract-dir
    assert run_cli(["--repo", str(repo), "--contract-dir", "rel"]).returncode == 2
    # Missing --contract-dir
    assert (
        run_cli(
            ["--repo", str(repo), "--contract-dir", str(tmp_path / "nope")]
        ).returncode
        == 2
    )
    # Non-abs --tokens / --states-dir
    assert (
        run_cli(
            [
                "--repo",
                str(repo),
                "--contract-dir",
                str(contract),
                "--tokens",
                "tokens.json",
            ]
        ).returncode
        == 2
    )
    assert (
        run_cli(
            [
                "--repo",
                str(repo),
                "--contract-dir",
                str(contract),
                "--states-dir",
                "states",
            ]
        ).returncode
        == 2
    )


def test_carrier_autodetect_and_completeness(tmp_path: Path) -> None:
    # 1. OpenSpec valid
    repo1 = tmp_path / "r1"
    c1 = repo1 / "openspec" / "changes" / "c1"
    build_openspec_contract(repo1, c1)
    r_ok = run_cli(["--repo", str(repo1), "--contract-dir", str(c1), "--json"])
    assert r_ok.returncode == 0, r_ok.stderr
    d_ok = json.loads(r_ok.stdout)
    assert d_ok["carrier"] == "openspec"
    assert d_ok["ok"] is True

    # 2. Spec-Kit with --stage3-used missing research.md -> exit 1
    repo2 = tmp_path / "r2"
    (repo2 / ".specify").mkdir(parents=True)
    c2 = repo2 / "specs" / "001-ui"
    c2.mkdir(parents=True)
    (c2 / "spec.md").write_text(CLEAN_SECTIONS, encoding="utf-8")
    (c2 / "plan.md").write_text("# Plan\n", encoding="utf-8")
    r_sk_fail = run_cli(
        ["--repo", str(repo2), "--contract-dir", str(c2), "--stage3-used", "--json"]
    )
    assert r_sk_fail.returncode == 1
    rules = {f["rule"] for f in json.loads(r_sk_fail.stdout)["findings"]}
    assert "missing-required-file" in rules
    assert "missing-semantic-section" in rules

    # Add research.md with Feasibility & Pitfalls -> exit 0
    (c2 / "research.md").write_text(
        "# Research\n\n## Feasibility & Pitfalls\nMeasured 12ms.\n", encoding="utf-8"
    )
    r_sk_ok = run_cli(
        ["--repo", str(repo2), "--contract-dir", str(c2), "--stage3-used", "--json"]
    )
    assert r_sk_ok.returncode == 0, r_sk_ok.stdout

    # 3. Lightweight carrier
    repo3 = tmp_path / "r3"
    repo3.mkdir()
    c3 = repo3 / "docs"
    c3.mkdir()
    (c3 / "SPEC.md").write_text(CLEAN_SECTIONS, encoding="utf-8")
    r_lw = run_cli(["--repo", str(repo3), "--contract-dir", str(c3), "--json"])
    assert r_lw.returncode == 0
    assert json.loads(r_lw.stdout)["carrier"] == "lightweight"

    # 4. Local fallback
    repo4 = tmp_path / "r4"
    repo4.mkdir()
    c4 = repo4 / "handoff"
    c4.mkdir()
    (c4 / "contract.md").write_text(CLEAN_SECTIONS, encoding="utf-8")
    r_loc = run_cli(["--repo", str(repo4), "--contract-dir", str(c4), "--json"])
    assert r_loc.returncode == 0
    assert json.loads(r_loc.stdout)["carrier"] == "local"


def test_decision_questions_unresolved_markers(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    contract = tmp_path / "contract"
    repo.mkdir()
    contract.mkdir()
    (contract / "handoff.md").write_text(
        CLEAN_SECTIONS.replace(
            "- [x] Currency display format: ISO code + symbol.",
            "- [ ] Currency display format\n- Rounding mode: TBD\n- Tax note: [OPEN]",
        ),
        encoding="utf-8",
    )
    res = run_cli(["--repo", str(repo), "--contract-dir", str(contract), "--json"])
    assert res.returncode == 1
    findings = json.loads(res.stdout)["findings"]
    dq_findings = [f for f in findings if f["rule"] == "unresolved-decision-question"]
    assert len(dq_findings) == 3


def test_assets_tokens_and_states_dir(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    contract = tmp_path / "contract"
    repo.mkdir()
    contract.mkdir()
    (contract / "handoff.md").write_text(CLEAN_SECTIONS, encoding="utf-8")

    # Valid .jsonc tokens (with // comment and https:// inside string)
    tokens_jsonc = tmp_path / "tokens.jsonc"
    tokens_jsonc.write_text(
        '{\n  // Design tokens\n  "color": {"url": "https://example.com", "bg": "#111"}\n}\n',
        encoding="utf-8",
    )
    # Valid CSS tokens
    tokens_css = tmp_path / "tokens.css"
    tokens_css.write_text(":root { --color-bg: #111111; }\n", encoding="utf-8")
    # Invalid CSS tokens
    bad_css = tmp_path / "bad.css"
    bad_css.write_text("body { color: red; }\n", encoding="utf-8")

    # Valid states_dir with captures covering 4 core + dark theme
    states_ok = tmp_path / "states_ok"
    states_ok.mkdir()
    for name in (
        "default-light.png",
        "empty.png",
        "loading.png",
        "error.png",
        "default-dark.png",
    ):
        (states_ok / name).write_bytes(b"png")

    r_ok = run_cli(
        [
            "--repo",
            str(repo),
            "--contract-dir",
            str(contract),
            "--tokens",
            str(tokens_jsonc),
            "--states-dir",
            str(states_ok),
            "--json",
        ]
    )
    assert r_ok.returncode == 0, r_ok.stdout

    r_css_ok = run_cli(
        [
            "--repo",
            str(repo),
            "--contract-dir",
            str(contract),
            "--tokens",
            str(tokens_css),
            "--json",
        ]
    )
    assert r_css_ok.returncode == 0

    # States dir via manifest.json documenting human-verified states
    states_manifest = tmp_path / "states_manifest"
    states_manifest.mkdir()
    (states_manifest / "manifest.json").write_text(
        json.dumps(
            {
                "states": {
                    "default": {"status": "human-verified"},
                    "empty": {"status": "human-verified"},
                    "loading": {"status": "human-verified"},
                    "error": {"status": "human-verified"},
                }
            }
        ),
        encoding="utf-8",
    )
    r_man_ok = run_cli(
        [
            "--repo",
            str(repo),
            "--contract-dir",
            str(contract),
            "--states-dir",
            str(states_manifest),
            "--json",
        ]
    )
    assert r_man_ok.returncode == 0

    # Invalid CSS + incomplete states_dir -> exit 1
    states_bad = tmp_path / "states_bad"
    states_bad.mkdir()
    (states_bad / "default.png").write_bytes(b"png")
    r_fail = run_cli(
        [
            "--repo",
            str(repo),
            "--contract-dir",
            str(contract),
            "--tokens",
            str(bad_css),
            "--states-dir",
            str(states_bad),
            "--json",
        ]
    )
    assert r_fail.returncode == 1
    rules = {f["rule"] for f in json.loads(r_fail.stdout)["findings"]}
    assert "tokens-missing-css-vars" in rules
    assert "states-missing-core" in rules


def test_anti_anchoring_allowlist_vs_hard_blocks(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    contract = tmp_path / "contract"
    repo.mkdir()
    contract.mkdir()

    # Allowlisted blocks MUST pass even if text looks structured
    allowlisted_md = (
        CLEAN_SECTIONS
        + """
```json
{
  "event": "submit",
  "div": "not-jsx"
}
```

```gherkin
Scenario: Empty state
  Given 0 items
  Then show empty state
```

```mermaid
flowchart LR
  Idle --> Loading
```

```openapi
paths:
  /orders:
    get:
      summary: List orders
```
"""
    )
    (contract / "clean.md").write_text(allowlisted_md, encoding="utf-8")
    r_clean = run_cli(["--repo", str(repo), "--contract-dir", str(contract), "--json"])
    assert r_clean.returncode == 0, r_clean.stdout

    # Now add path leaks and non-allowlisted code fences
    bad_md = (
        allowlisted_md
        + """
See proto/checkout-v2 and prototypes/sandbox-1.
Also see archive/proto/old-ui on another line.
Safe non-match: my_proto/folder should not trigger.

```tsx
import React, { useState } from 'react';
export default function CheckoutView() {
  const [open, setOpen] = useState(false);
  return <div className="box"><Button /></div>;
}
```

```dart
class MyScreen extends StatelessWidget {
  Widget build(BuildContext context) { return Container(); }
}
```

```
defineProps(['items'])
```
"""
    )
    (contract / "clean.md").write_text(bad_md, encoding="utf-8")
    before = (contract / "clean.md").read_text(encoding="utf-8")
    r_bad = run_cli(["--repo", str(repo), "--contract-dir", str(contract), "--json"])
    after = (contract / "clean.md").read_text(encoding="utf-8")

    # Script must be strictly read-only
    assert before == after
    assert r_bad.returncode == 1
    findings = json.loads(r_bad.stdout)["findings"]
    rules = {f["rule"] for f in findings}
    assert "path-leak-proto" in rules
    assert "path-leak-prototypes" in rules
    assert "impl-import" in rules
    assert "impl-export" in rules
    assert "impl-reactivity-hook" in rules
    assert "impl-jsx-html-tag" in rules
    assert "impl-class-extends" in rules
    assert "impl-flutter-build" in rules
    # Ensure both proto/ and archive/proto/ were flagged, while my_proto/folder was NOT
    assert len([f for f in findings if f["rule"] == "path-leak-proto"]) == 2


def test_truncation_full_and_output_file(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    contract = tmp_path / "contract"
    repo.mkdir()
    contract.mkdir()

    leaks = "\n".join(f"- Ref proto/leak-{i:03d}" for i in range(60))
    (contract / "big.md").write_text(
        CLEAN_SECTIONS + "\n" + leaks + "\n", encoding="utf-8"
    )

    r_trunc = run_cli(["--repo", str(repo), "--contract-dir", str(contract), "--json"])
    assert r_trunc.returncode == 1
    assert len(r_trunc.stdout) <= 10_050
    d_trunc = json.loads(r_trunc.stdout)
    assert d_trunc["truncated"] is True
    assert d_trunc["total_findings"] == 60
    assert d_trunc["shown_findings"] < 60

    out_file = tmp_path / "handoff-report.json"
    r_full = run_cli(
        [
            "--repo",
            str(repo),
            "--contract-dir",
            str(contract),
            "--json",
            "--full",
            "--output",
            str(out_file),
        ]
    )
    assert r_full.returncode == 1
    assert len(r_full.stdout) > 10_000
    d_full = json.loads(r_full.stdout)
    assert d_full["finding_count"] == 60
    assert json.loads(out_file.read_text(encoding="utf-8"))["finding_count"] == 60


def test_lightweight_scope_spec_workflow_detect_and_nested_openspec(
    tmp_path: Path,
) -> None:
    # 1. Lightweight repo-root contract_dir must ignore unrelated README.md
    lw_repo = tmp_path / "lw_repo"
    lw_repo.mkdir()
    (lw_repo / "README.md").write_text(
        "# App\n\n```tsx\nexport function Demo() { return <div />; }\n```\n",
        encoding="utf-8",
    )
    (lw_repo / "SPEC.md").write_text(CLEAN_SECTIONS, encoding="utf-8")
    res_lw = run_cli(["--repo", str(lw_repo), "--contract-dir", str(lw_repo), "--json"])
    assert res_lw.returncode == 0, res_lw.stdout
    d_lw = json.loads(res_lw.stdout)
    assert d_lw["carrier"] == "lightweight"
    assert d_lw["scanned_markdown_files"] == 1

    # 2. .agents/knowledge/spec-workflow.md detects lightweight even when SPEC.md missing
    lw_missing = tmp_path / "lw_missing"
    (lw_missing / ".agents" / "knowledge").mkdir(parents=True)
    (lw_missing / ".agents" / "knowledge" / "spec-workflow.md").write_text(
        "Read this when changing specs.\n", encoding="utf-8"
    )
    res_miss = run_cli(
        ["--repo", str(lw_missing), "--contract-dir", str(lw_missing), "--json"]
    )
    assert res_miss.returncode == 1
    d_miss = json.loads(res_miss.stdout)
    assert d_miss["carrier"] == "lightweight"
    assert any(f["rule"] == "missing-required-file" for f in d_miss["findings"])

    # 3. Nested OpenSpec capability spec (specs/skill/demo/spec.md) passes
    os_repo = tmp_path / "os_repo"
    (os_repo / "openspec").mkdir(parents=True)
    (os_repo / "openspec" / "config.yaml").write_text(
        "schema: spec-driven\n", encoding="utf-8"
    )
    os_c = os_repo / "openspec" / "changes" / "nested-cap"
    nested_spec = os_c / "specs" / "skill" / "demo"
    nested_spec.mkdir(parents=True)
    (os_c / "proposal.md").write_text(
        "# Proposal\n\n## Brief\nGoals.\n\n## Decision Questions\n- [x] Done.\n",
        encoding="utf-8",
    )
    (os_c / "design.md").write_text(
        "# Design\n\n## States Matrix\nCovered.\n\n## Interactions\nKeyboard.\n",
        encoding="utf-8",
    )
    (nested_spec / "spec.md").write_text(
        "# Nested Spec\n\n## Acceptance\n- Passes.\n", encoding="utf-8"
    )
    res_os = run_cli(["--repo", str(os_repo), "--contract-dir", str(os_c), "--json"])
    assert res_os.returncode == 0, res_os.stdout
    assert json.loads(res_os.stdout)["ok"] is True

    # 4. Local handoff containing proposal.md (no openspec/config.yaml) stays local
    loc_repo = tmp_path / "loc_prop"
    loc_c = loc_repo / ".agents" / "handoff" / "demo"
    loc_c.mkdir(parents=True)
    (loc_c / "proposal.md").write_text(CLEAN_SECTIONS, encoding="utf-8")
    res_loc = run_cli(["--repo", str(loc_repo), "--contract-dir", str(loc_c), "--json"])
    assert res_loc.returncode == 0, res_loc.stdout
    assert json.loads(res_loc.stdout)["carrier"] == "local"


def test_decision_question_subheading_unresolved_markers(tmp_path: Path) -> None:
    repo = tmp_path / "repo_dq_heading"
    contract = repo / ".agents" / "handoff" / "demo"
    contract.mkdir(parents=True)

    unresolved_md = CLEAN_SECTIONS.replace(
        "## Decision Questions\n- [x] Currency display format: ISO code + symbol.\n- Shipping estimator: deferred to phase 2.",
        "## Decision Questions\n### Q1: Tax rounding — TBD\n- Pending sign-off.",
    )
    handoff_file = contract / "HANDOFF.md"
    handoff_file.write_text(unresolved_md, encoding="utf-8")

    res_fail = run_cli(["--repo", str(repo), "--contract-dir", str(contract), "--json"])
    assert res_fail.returncode == 1, res_fail.stdout
    data_fail = json.loads(res_fail.stdout)
    dq_findings = [
        f for f in data_fail["findings"] if f["rule"] == "unresolved-decision-question"
    ]
    assert len(dq_findings) == 1
    assert dq_findings[0]["line"] == 7

    resolved_md = unresolved_md.replace(
        "### Q1: Tax rounding — TBD\n- Pending sign-off.",
        "### Q1: Tax rounding — Half-up\n- Confirmed for checkout totals.",
    )
    handoff_file.write_text(resolved_md, encoding="utf-8")
    res_pass = run_cli(["--repo", str(repo), "--contract-dir", str(contract), "--json"])
    assert res_pass.returncode == 0, res_pass.stdout
    assert json.loads(res_pass.stdout)["ok"] is True


def test_manifest_per_state_verification(tmp_path: Path) -> None:
    repo = tmp_path / "repo_manifest_states"
    contract = repo / ".agents" / "handoff" / "demo"
    contract.mkdir(parents=True)
    (contract / "HANDOFF.md").write_text(CLEAN_SECTIONS, encoding="utf-8")

    # 1. One verified state + three explicitly unverified states must fail
    partial = tmp_path / "states_partial"
    partial.mkdir()
    (partial / "manifest.json").write_text(
        json.dumps(
            {
                "states": {
                    "default": {"verified": True},
                    "empty": {"verified": False},
                    "loading": {"verified": False},
                    "error": {"verified": False},
                }
            }
        ),
        encoding="utf-8",
    )
    res_partial = run_cli(
        [
            "--repo",
            str(repo),
            "--contract-dir",
            str(contract),
            "--states-dir",
            str(partial),
            "--json",
        ]
    )
    assert res_partial.returncode == 1, res_partial.stdout
    partial_rules = {f["rule"] for f in json.loads(res_partial.stdout)["findings"]}
    assert "states-missing-core" in partial_rules
    assert "states-missing-edge-or-manifest" in partial_rules

    # 2. List-form state records with one unverified status must fail
    list_partial = tmp_path / "states_list_partial"
    list_partial.mkdir()
    (list_partial / "manifest.json").write_text(
        json.dumps(
            {
                "states": [
                    {"state": "default", "status": "human-verified"},
                    {"state": "empty", "status": "unverified"},
                    {"state": "loading", "status": "human-verified"},
                    {"state": "error", "status": "human-verified"},
                ]
            }
        ),
        encoding="utf-8",
    )
    res_list = run_cli(
        [
            "--repo",
            str(repo),
            "--contract-dir",
            str(contract),
            "--states-dir",
            str(list_partial),
            "--json",
        ]
    )
    assert res_list.returncode == 1, res_list.stdout
    list_rules = {f["rule"] for f in json.loads(res_list.stdout)["findings"]}
    assert "states-missing-core" in list_rules
    assert "states-missing-edge-or-manifest" in list_rules

    # 3. Top-level verified flag inherited by bare state list passes
    inherited_ok = tmp_path / "states_inherited_ok"
    inherited_ok.mkdir()
    (inherited_ok / "manifest.json").write_text(
        json.dumps(
            {
                "verified": True,
                "states": ["default", "empty", "loading", "error"],
            }
        ),
        encoding="utf-8",
    )
    res_ok = run_cli(
        [
            "--repo",
            str(repo),
            "--contract-dir",
            str(contract),
            "--states-dir",
            str(inherited_ok),
            "--json",
        ]
    )
    assert res_ok.returncode == 0, res_ok.stdout
    assert json.loads(res_ok.stdout)["ok"] is True

    # 4. Explicit child override under top-level verified: true fails
    (inherited_ok / "manifest.json").write_text(
        json.dumps(
            {
                "verified": True,
                "states": {
                    "default": {"notes": "ok"},
                    "empty": {"verified": False},
                    "loading": {"notes": "ok"},
                    "error": {"notes": "ok"},
                },
            }
        ),
        encoding="utf-8",
    )
    res_override = run_cli(
        [
            "--repo",
            str(repo),
            "--contract-dir",
            str(contract),
            "--states-dir",
            str(inherited_ok),
            "--json",
        ]
    )
    assert res_override.returncode == 1, res_override.stdout
    override_rules = {f["rule"] for f in json.loads(res_override.stdout)["findings"]}
    assert "states-missing-core" in override_rules
    assert "states-missing-edge-or-manifest" in override_rules


def test_speckit_numbered_layout_autodetect_without_specify(tmp_path: Path) -> None:
    # 1. specs/001-checkout/ without .specify/ and missing plan.md must detect speckit and fail
    repo = tmp_path / "repo_sk"
    cdir = repo / "specs" / "001-checkout"
    cdir.mkdir(parents=True)
    (cdir / "spec.md").write_text(CLEAN_SECTIONS, encoding="utf-8")

    res_missing_plan = run_cli(
        ["--repo", str(repo), "--contract-dir", str(cdir), "--json"]
    )
    assert res_missing_plan.returncode == 1, res_missing_plan.stdout
    d_missing_plan = json.loads(res_missing_plan.stdout)
    assert d_missing_plan["carrier"] == "speckit"
    missing_plan_files = [
        Path(f["file"]).name
        for f in d_missing_plan["findings"]
        if f["rule"] == "missing-required-file"
    ]
    assert "plan.md" in missing_plan_files

    res_stage3_missing = run_cli(
        [
            "--repo",
            str(repo),
            "--contract-dir",
            str(cdir),
            "--stage3-used",
            "--json",
        ]
    )
    assert res_stage3_missing.returncode == 1, res_stage3_missing.stdout
    d_stage3 = json.loads(res_stage3_missing.stdout)
    assert d_stage3["carrier"] == "speckit"
    missing_stage3_files = {
        Path(f["file"]).name
        for f in d_stage3["findings"]
        if f["rule"] == "missing-required-file"
    }
    assert {"plan.md", "research.md"}.issubset(missing_stage3_files)
    assert any(
        f["rule"] == "missing-semantic-section"
        and "Feasibility & Pitfalls" in f["message"]
        for f in d_stage3["findings"]
    )

    # 2. Adding plan.md passes default check; adding research.md passes --stage3-used
    (cdir / "plan.md").write_text("# Plan\n\n- Tokens: DESIGN.md\n", encoding="utf-8")
    res_plan_ok = run_cli(["--repo", str(repo), "--contract-dir", str(cdir), "--json"])
    assert res_plan_ok.returncode == 0, res_plan_ok.stdout
    assert json.loads(res_plan_ok.stdout)["carrier"] == "speckit"

    (cdir / "research.md").write_text(
        "# Research\n\n## Feasibility & Pitfalls\nMeasured 12ms.\n",
        encoding="utf-8",
    )
    res_stage3_ok = run_cli(
        [
            "--repo",
            str(repo),
            "--contract-dir",
            str(cdir),
            "--stage3-used",
            "--json",
        ]
    )
    assert res_stage3_ok.returncode == 0, res_stage3_ok.stdout
    assert json.loads(res_stage3_ok.stdout)["carrier"] == "speckit"

    # 3. Non-numbered specs/notes/ without .specify/ must NOT be misclassified as speckit
    repo_non_num = tmp_path / "repo_non_num"
    notes_dir = repo_non_num / "specs" / "notes"
    notes_dir.mkdir(parents=True)
    (notes_dir / "contract.md").write_text(CLEAN_SECTIONS, encoding="utf-8")
    res_non_num = run_cli(
        ["--repo", str(repo_non_num), "--contract-dir", str(notes_dir), "--json"]
    )
    assert res_non_num.returncode == 0, res_non_num.stdout
    assert json.loads(res_non_num.stdout)["carrier"] == "local"

    # 4. Priority check: OpenSpec still wins when openspec/config.yaml coexists with specs/001-checkout/
    repo_prio = tmp_path / "repo_prio"
    os_c = repo_prio / "openspec" / "changes" / "c1"
    build_openspec_contract(repo_prio, os_c)
    (repo_prio / "specs" / "001-checkout").mkdir(parents=True)
    res_prio = run_cli(
        ["--repo", str(repo_prio), "--contract-dir", str(os_c), "--json"]
    )
    assert res_prio.returncode == 0, res_prio.stdout
    assert json.loads(res_prio.stdout)["carrier"] == "openspec"
