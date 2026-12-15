# Brownfield Routing & Uncertainty Matrix

Decision tables for choosing how a prototype attaches to an existing codebase
and which PDD stages to run.

## 1. Greenfield vs. Brownfield Integration Strategies

| Strategy | When to Choose | How Prototype Runs | Required Handoff Carryover |
|---|---|---|---|
| **Greenfield** | New app or standalone surface with no host shell dependencies | Isolated workbench on the target production UI stack | Locked tokens + clean-room contract |
| **A — Incremental Workbench** | Existing app has clean component/module seams and a local buildable UI root | Mount an isolated workbench view/route inside the `proto/<slug>` worktree using existing UI primitives | Note host component boundaries reused vs. new contracts |
| **B-Mockable — Edge-Recorded Sanitized Snapshot** | App relies on clean API, GraphQL, or IPC endpoints that can be replayed deterministically | Record representative edge responses into static JSON fixtures served locally inside the workbench | Sanitized fixture schema + explicit mock boundaries |
| **B-Legacy — Shell Screenshot + JSON Snapshot** | Legacy host shell has tangled globals, monolithic store, or auth coupling blocking isolated mounting | Capture a sanitized host shell screenshot + scrubbed JSON state snapshot into a standalone workbench outside legacy globals | Queue the required host-decoupling steps in `delta` during handoff |
| **C — Cross-Module Direct to Stage 3** | Primary risk is cross-module state, real IPC/DB latency, drag-and-drop sync, or offline storage | Skip static visual-only shell; build a Stage 3 functional spike exercising real local seams | Feasibility & Pitfalls log + measured thresholds |

## 2. Mandatory PII & Secret Sanitization Rule (Strategies B-Mockable & B-Legacy)

Before committing or saving any recorded snapshot or shell screenshot to a
prototype branch or fixture directory:
1. **Strip credentials & headers:** Remove `Authorization`, `Cookie`,
   `Set-Cookie`, API keys, bearer JWTs, and session IDs.
2. **Scrub personal & tenant data:** Replace real user names, emails, phone
   numbers, IP addresses, account IDs, and free-text customer notes with clearly
   synthetic placeholders (`operator-01@example.invalid`, `Tenant Alpha`).
3. **Sanitize screenshots:** Crop out browser bookmarks/account badges and mask
   any live customer records before saving a Strategy B-Legacy shell backdrop.
4. **Never connect to live prod:** Prototype fixtures replay static sanitized
   files locally; never point a prototype workbench at production databases or
   live auth endpoints.

## 3. Uncertainty-Driven Stage Routing (5-Row Table)

Choose the lightest stage path that answers the locked Decision Questions:

| Primary Uncertainty | Route | Skip / Shortcut Rationale |
|---|---|---|
| **1. Routine change** (copy edit, 4px spacing fix, minor bugfix, standard CRUD form using existing components) | **Skip prototype** -> straight to production / spec change | Zero visual or technical novelty; prototyping adds pure overhead |
| **2. Visual direction, layout hierarchy, or information density** (logic and backend contracts are straightforward) | **Stage 1 -> Stage 2 -> Handoff** | Lock theme first, validate states/overflow visually in Stage 2, skip Stage 3 |
| **3. Technical feasibility, runtime latency, IPC/SDK, or cross-panel sync** (visual design/tokens already locked or standard) | **Stage 3 only -> Handoff** | Skip Stage 1–2 visual exploration; run a functional spike measuring real behavior |
| **4. Both visual/interaction structure AND runtime feasibility/state sync** (new complex GUI tool or workspace) | **Stage 1 -> Stage 2 -> Stage 3 -> Handoff** | Lock theme, verify visual baseline in Stage 2, then reuse shell in Stage 3 spike |
| **5. Legacy brownfield redesign** (tangled host globals block mounting + layout/flow needs rework) | **Stage 1 -> Stage 2 (B-Legacy standalone workbench) [-> Stage 3 if runtime spike needed] -> Handoff** | Isolate redesign from legacy store, log decoupling requirements in `delta` |
