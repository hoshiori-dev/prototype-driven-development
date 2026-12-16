<div align="center">

<h1>Prototype-Driven Development</h1>

<p><strong>在隔离工作树中构建可丢弃的 GUI 原型，跨隔离墙交付无实现污染的生产规格。</strong></p>

<img src="https://img.shields.io/badge/Agent_Plugins-v1.0.0-111827?style=flat-square" alt="" title="Agent Plugins v1.0.0">&nbsp;<img src="https://img.shields.io/badge/clients-Codex_%C2%B7_Antigravity_%C2%B7_Claude_Code-2563EB?style=flat-square" alt="" title="支持客户端：Codex、Antigravity、Claude Code">&nbsp;<a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache--2.0-16A34A?style=flat-square" alt="" title="Apache-2.0 许可证"></a>

[English](README.md) · 简体中文

<a href="#安装">安装</a> · <a href="#使用入口与典型场景">使用入口与典型场景</a> · <a href="#为什么原型必须隔离">为什么原型必须隔离</a> · <a href="#包含的组件">包含的组件</a>

</div>

---

`prototype-driven-development` 是一个遵循 Agent Plugins v1.0.0 规范的插件，包含 4 个可移植技能与 3 个零外部依赖的 Python 脚本。
它让你在独立的 `proto/<slug>` Git 工作树中，直接用项目现有的界面技术栈验证视觉方向与运行时可行性，防止试错代码流入 `main`。

当原型解答完所有决策问题后，插件会把结论整理为三层生命周期的无实现污染契约，执行防锚定检查，将原型归档到 `archive/proto/*` 隔离墙之后，并生成一段可直接用于新会话的净室开发启动提示词。

## 安装

### Codex

添加插件市场：

```text
codex plugin marketplace add hoshiori-dev/prototype-driven-development
```

安装插件：

```text
codex plugin add prototype-driven-development@prototype-driven-development
```

### Antigravity

```text
agy plugin install https://github.com/hoshiori-dev/prototype-driven-development
```

### 其他 Agent Plugins 客户端

本地运行 `just dist` 构建发布归档（或从带标签的 GitHub Release 下载 `prototype-driven-development-<version>.zip`），解压后将客户端指向包含 `plugin.json` 与 `skills/` 的根目录即可。

### Claude Code

```text
/plugin install prototype-driven-development --marketplace hoshiori-dev/prototype-driven-development
```

<details>
<summary>Claude Code v2.1.275 之前的版本（两步安装）</summary>

```text
/plugin marketplace add hoshiori-dev/prototype-driven-development
```

```text
/plugin install prototype-driven-development@prototype-driven-development
```

</details>

> [!NOTE]
> **环境要求**：运行随附的 3 个脚本（`proto_worktree.py`、`check_handoff.py`、`archive_proto.py`）需要 `git` 与 Python 3.10+（或 `uv`）。
> 脚本仅使用 Python 标准库，不需要安装第三方依赖包。

## 使用入口与典型场景

### 显式调用入口

你可以直接按技能名称调用，也可以由客户端根据意图自动路由：

- `prototype-harness-setup`：每个仓库初始化时运行一次，安装 PDD 工作流契约、隔离工作台冒烟入口、生产代码污染门禁，以及 `archive/proto/*` 禁止读取规则。
- `prototype-plan`：明确目标、非目标与 2 至 5 个可证伪的决策问题，锁定 Stage 1 视觉令牌，判断绿地或棕地接入策略，并选择最轻量的阶段路线。
- `gui-prototype`：在 `proto/<slug>` 隔离工作树中构建 Stage 2 视觉原型（确定性脱敏假数据、悬浮 State Switcher 与完整状态矩阵）或 Stage 3 功能验证原型。
- `prototype-handoff`：识别仓库现有的规格载体，整理三层生命周期契约，运行 `check_handoff.py` 校验，归档 `proto/<slug>`，并输出净室开发启动提示词。

### 典型使用场景

| 目标场景 | 提示词或调用方式 | 插件执行内容 |
|---|---|---|
| 为现有 GUI 仓库接入 PDD 护栏 | `用 prototype-harness-setup 审计并配置 PDD 护栏。` | 先只读检查技术栈与任务运行器，确认后仅写入 5 项 PDD 增量规则。 |
| 需求澄清与阶段路线选择 | `用 prototype-plan 梳理告警队列的决策问题并确定阶段路线。` | 锁定 2 至 5 个可验证问题，提取或生成 Stage 1 令牌，决定走 Stage 2、Stage 3 还是跳过。 |
| 在隔离环境中验证界面各状态 | `用 gui-prototype 在 proto/alert-queue 中构建 Stage 2 原型。` | 创建 `proto/alert-queue` 工作树，嵌入 State Switcher，核对默认、空态、加载、报错与溢出截图。 |
| 压测本地性能或 IPC 可行性 | `用 gui-prototype 运行 Stage 3，测试一万行列表的筛选耗时。` | 实测 p50/p95 延迟、帧率与内存占用，记录结论与被否决方案。 |
| 跨墙交付规格并清理原型 | `用 prototype-handoff 导出契约并归档 proto/alert-queue。` | 执行防锚定扫描，将分支归档为 `archive/proto/alert-queue`，输出净室开发提示词。 |

### 适用与跳过场景

| 核心不确定性 | 推荐路线 | 原因 |
|---|---|---|
| 常规改文案、4px 间距微调、小缺陷修复或复用现有组件的 CRUD 表单 | **跳过原型** -> 直接进入生产开发 / 规格变更 | 视觉与技术方案都已明确，做原型只会增加多余成本。 |
| 视觉方向、布局层级或信息密度不明确（逻辑清晰） | **Stage 1 -> Stage 2 -> 交付** | 先锁视觉令牌，在 Stage 2 核对边界状态与视口适配，跳过 Stage 3。 |
| 运行时延迟、IPC/SDK 限制或跨面板同步风险（视觉已定） | **仅 Stage 3 -> 交付** | 跳过 Stage 1–2 视觉探索，直接用功能原型测真实本地行为。 |
| 界面结构与运行时可行性均未验证 | **Stage 1 -> Stage 2 -> Stage 3 -> 交付** | 先定视觉骨架，再沿用同一外壳测本地性能与可行性。 |
| 宿主全局状态耦合严重的旧系统改版 | **Stage 1 -> Stage 2（`B-Legacy` 独立工作台）[-> Stage 3] -> 交付** | 用脱敏快照在独立工作台验证改版，把解耦任务记入 `delta` 交付。 |

```mermaid
flowchart LR
  setup["护栏配置"] --> plan["规划与路线选择"]
  plan -->|"常规改动"| skip["跳过原型，直接生产"]
  plan -->|"视觉不确定"| s2["Stage 2：视觉原型"]
  plan -->|"运行时不确定"| s3["Stage 3：功能验证"]
  s2 -->|"需要技术验证"| s3
  s2 -->|"问题已解答"| handoff["隔离墙交付"]
  s3 --> handoff
  handoff -->|"归档 proto/*"| clean["新会话净室开发"]
```

> [!TIP]
> 动手写原型前先定好可证伪的决策问题，例如“在 1280px 宽度下操作员能否无横向滚动筛选 50 条告警”。
> 一旦每个问题都有了实测结论，停止继续打磨原型，直接进入交付。

## 为什么原型必须隔离

**按不确定性选路，不为走流程而做原型。**
不是每个功能都要过一遍全阶段。
`prototype-plan` 会把常规 CRUD 与细微样式修改直接交给生产流程，只把 Stage 2 留给布局与交互风险，把 Stage 3 留给延迟、存储或跨进程风险。

**把 `proto/<slug>` 挡在 `main` 之外。**
`gui-prototype` 默认在同级 Git 工作树（`../<repo>-proto-<slug>`）中开发原型；仅当原生桌面工具链绑定固定目录时退回到本地分支，非 Git 目录则退回到 `prototypes/<slug>/`。
原型直接使用项目的真实组件与样式系统，配合脱敏的确定性假数据渲染；仓库污染门禁也会拦截生产代码对原型路径的任何引用。

**跨墙交付的是契约，不是原型代码。**
`prototype-handoff` 将验证结论整理为三层生命周期产出：
持久化的设计令牌与 `DESIGN.md`、写入仓库既有规格载体（`OpenSpec`、`Spec-Kit`、`SPEC.md` 或 `.agents/handoff/`）的变更级无实现契约，以及独立存放的状态矩阵截图。
随后 `check_handoff.py` 会扫描所有 `proto/*` 路径与实现代码片段泄漏，`archive_proto.py` 将原型打标为 `archive/proto/<slug>` 并移除工作树，新的生产会话则在明确禁止读取 `archive/proto/*` 的约束下从零实现。

## 包含的组件

| 技能 | 调用方式 | 随附脚本 | 用途 |
|---|---|---|---|
| [`prototype-harness-setup`](skills/prototype-harness-setup/SKILL.md) | 显式调用或按意图触发 | — | 先只读检查技术栈，经确认后只安装 5 项 PDD 专属护栏。 |
| [`prototype-plan`](skills/prototype-plan/SKILL.md) | 显式调用或按意图触发 | — | 梳理决策问题、锁定 Stage 1 令牌、分类棕地策略并选择阶段路线。 |
| [`gui-prototype`](skills/gui-prototype/SKILL.md) | 显式调用或按意图触发 | [`proto_worktree.py`](skills/gui-prototype/scripts/proto_worktree.py) | 管理 `proto/<slug>` 工作树，构建 Stage 2 视觉原型与 Stage 3 功能原型。 |
| [`prototype-handoff`](skills/prototype-handoff/SKILL.md) | 显式调用或按意图触发 | [`check_handoff.py`](skills/prototype-handoff/scripts/check_handoff.py), [`archive_proto.py`](skills/prototype-handoff/scripts/archive_proto.py) | 整理三层契约、执行防锚定校验、归档原型并输出净室启动提示词。 |

<details>
<summary>开发与贡献</summary>

`plugin.json` 是插件元数据的唯一权威来源；`.claude-plugin/` 与 `.agents/plugins/` 下的客户端清单均由 `just gen` 自动生成，请勿手工修改。
仓库约定、护栏规则与协作流程见 [AGENTS.md](https://github.com/hoshiori-dev/prototype-driven-development/blob/main/AGENTS.md)。

运行快速检查（清单一致性、内部技能标记、`ruff`、插件校验、护栏检查与单元测试）：

```text
just check-fast
```

运行完整验证套件（包含快速检查、确定性发布归档构建、归档链接检查与 `betterleaks` 密钥扫描）：

```text
just check
```

</details>

## 许可证

Apache-2.0，详见 [LICENSE](LICENSE)。
