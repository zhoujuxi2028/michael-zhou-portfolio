# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Repository Overview

This is a multi-project portfolio repository. Each subdirectory is an independent project; most have their own `CLAUDE.md` (see [`AGENTS.md`](./AGENTS.md) for the multi-agent index and [docs/MODULE-MAPS.md](./docs/MODULE-MAPS.md) for module maps).

## Projects

- **projects/data/adas-log-toolchain-lab/** - ADAS log toolchain (TypeScript CLI + rule engine + replay + Pandas/PySpark analysis + ECharts dashboard)
- **projects/android/android-app/** - Android ClockApp (Jetpack Compose + Material3 + MVVM)
- **projects/android/android-testing-demo-compose/** - Login + Todo app (Jetpack Compose + Compose UI Test + Room)
- **projects/android/android-testing-demo-view/** - Login + Todo app (XML View + Espresso)
- **projects/platform/devops-platform-demo/** - DevOps platform demo (GitHub Actions CI/CD + Docker + Kubernetes + Helm + ArgoCD + Terraform + Trivy + Cypress + Newman)
- **projects/engineering/dual-agent-dev-review-demo/** - Writer / Reviewer 双 Agent 开发-审查闭环演示（Node.js + node:test + JSDoc 类型检查）
- **projects/data/edi-reporting-demo/** - EDI message parsing + Jasper report template (Python + EDIFACT + Jasper Reports + SQLite)
- **projects/engineering/gjb-dev-standards-lab/** - GJB 军用软件开发标准学习（笔记 + 文档模板 + 规范级自查 + C 编码门禁示例）
- **projects/engineering/ai-security-evaluation-demo/** - 知识库助手安全评估（Node.js + Ollama），模块地图见项目 README
- **projects/engineering/local-rag-ollama/** - Enterprise AI Agent Lab：九场景工作台 + 本地三角色权限/审计 + 离线 RAG（Ollama + Chroma）
- **progress-dashboard/** - 根级静态进展看板（需求台账 / 全局索引 / 模块地图 / 版本路线与学习进度快照；由 `progress-dashboard/scripts/generate_data.py` 生成，见 [README](./progress-dashboard/README.md)）

## Local Ports

| 端口 | 项目 | 说明 |
|------|------|------|
| 3036 | `ai-security-evaluation-demo/` | `OLLAMA_MODEL=qwen2.5:3b npm start`，仅监听 127.0.0.1 |
| 3035 | `projects/engineering/dual-agent-dev-review-demo/` | `npm start`（`PORT` 可覆盖）；本地演示应用，删除 `data/` 复位 |
| 4173 | `progress-dashboard/` | `python3 -m http.server 4173 --bind 127.0.0.1 --directory progress-dashboard`，仅监听 127.0.0.1 |

## Local Environment Notes

| 项 | 说明 |
|----|------|
| `timeout` 命令 | macOS 无 GNU `timeout`（`command not found`）；限时执行用运行工具自带的超时参数，脚本不要依赖 `timeout` |
| 沙箱内 `javac` | 直接执行 `/Library/Java/.../bin/javac` 会被 sandbox-exec 包装后挂起；改用 `"$(ls /Library/Java/.../bin/javac)" -cp ...` 可正常执行 |

## General Conventions

- 规则真源为本文件；[`AGENTS.md`](./AGENTS.md) 是多 Agent 工具的统一入口索引，[`.github/copilot-instructions.md`](./.github/copilot-instructions.md) 只保留 Copilot 语言偏好，二者均只引用不复制规则正文
- Each project has its own `CLAUDE.md` with project-specific build commands and architecture details (adas-log-toolchain-lab 与两个 android-testing-demo 暂无独立 CLAUDE.md，命令见各自 README)
- Vendor references use anonymized names (Vendor A, Vendor B, Vendor C) for information security
- Navigate to the specific project directory before running any build/dev commands
- Requirements use the repository-level numbering convention `REQ-{PROJECT}-{SEQ}` — see [docs/REQUIREMENTS-NUMBERING.md](docs/REQUIREMENTS-NUMBERING.md) and register every new requirement in [docs/REQUIREMENTS-INDEX.md](docs/REQUIREMENTS-INDEX.md)
- 敏感标识：提交前运行 `python3 scripts/check_sensitive.py`（清单来自本地 `.sensitive-words.txt` 或 CI Secret），避免公司名/平台名进入公开仓库
- **WIP 工作区提交协议**：工作区有无关未提交改动时，先 `git status --short` 登记且全程不动；只用 `git add <明确路径>`（禁 `git add -A` / `git add .`），提交前用 `git diff --cached --name-only` 核对；文档引用仓库内路径前用 `git ls-files --error-unmatch <path>` 确认已跟踪；未推送提交误带/误引用用 `git commit --amend` 修正

## Python Usage

- This macOS environment is externally managed (PEP 668), do NOT use `pip install` directly
- Always use a virtual environment (`python3 -m venv`) for any Python dependencies
- Recommended venv location: `/tmp/<purpose>_env` for temporary/one-off scripts
## Claude Code Guidelines
- **Be concise**: Keep responses and file content brief and to the point
- **No fluff**: Avoid unnecessary explanations, verbose comments, or filler text
- **Tables over prose**: Use tables/lists instead of paragraphs when possible
- **Language**: 与用户交互时使用**中文或英文**，不得使用其他语言（如韩文）；代码、命令、文件名保持英文

## Context & Cost Discipline（上下文与成本纪律）

> 核心公式：成本 ≈ 上下文体积 × 交互轮次 × 模型档位。知识放文件层（`CLAUDE.md` / `docs/` / `.qoder/`），不放对话层。
> 来源：工程师实战《16_积分节约与上下文使用实践》与 `credit-saving-rules.md`（R-1 ~ R-4）。

- **200K 压缩线**：单会话累计上下文达到 200K 时，先把本轮尚未写进文件的结论落盘，再执行压缩；禁止未压缩继续派新任务
- **压缩计数线**：同会话压缩满 2 次 → 输出四段式交接文档（当前状态 / 下一步 / 阻塞与待决 / 真源路径）到 `temp/`，并新建会话接续
- **禁止附件式喂料**：不把 PDF、切图、长日志、需求原文、大段代码贴进对话或当附件；一律给文件路径与章节
- **跑偏即停**：发现方向不对在 1–2 步内 STOP 纠正，不等它跑完
- **回滚用工程化手段**：用 git Revert / Reject 变更，不让 AI 代做回滚
- **期望行为写进规则**：默认不生成过程解释文档、不主动启动 dev server、结论用表格 + 改动清单；不靠对话临时交代
- **同一任务连续推进**：利用 5–10 分钟缓存窗口，避免问一句晾半小时导致缓存失效
- **临时产物**：一次性记录、交接草稿放 `temp/`（已 gitignore，不入库）；长期可复用的结论写入 `docs/` 或对应 `CLAUDE.md`

## Qoder Skills 清单

可复用技能存放在 `.qoder/skills/<name>/SKILL.md`（仓库根存放跨项目流程技能，项目目录存放项目专属技能）；未登记项目按 README / `CLAUDE.md` 命令执行。

| 项目 | 技能 | 用途 |
|------|------|------|
| 仓库根 | `repo-issue-triage` | GitHub issue 批量分诊、按序处理、关闭评论与 PR 收尾（CI 轮询、分支清理） |
| 仓库根 | `stage-design-review` | Stage 1 需求分析/可行性与 Stage 2 方案对比/设计/测试与任务拆分/只读独立复核流程 |
| 仓库根 | `stage-tdd-implement` | Stage 3 按设计分批先失败测试再实现、回归与批次报告、冻结契约保护 |
| 仓库根 | `stage-verify` | Stage 4 验证矩阵、实际命令证据、通过/失败/未执行项与残余风险记录 |
| 仓库根 | `stage-close` | Stage 5 文档同步、明确路径提交、PR/CI/合并、分支清理与需求状态收口 |
| `dual-agent-dev-review-demo` | `dual-agent-write` / `dual-agent-review` | Writer 按冻结 spec 实现与修复；Reviewer 独立评审并产出 `review-report.*` |
| `adas-log-toolchain-lab` | `adas-verify` / `adas-demo-run` | 本地 lint / typecheck / 单测与 CI 排障；gen -> replay 本地演示与统计产物 |
| `devops-platform-demo` | `dvp-verify` / `dvp-local-stack` | 契约测试分类验证与 PR Gate 排障；LocalStack / k3d 演示栈启停与清理 |

- `projects/engineering/dual-agent-dev-review-demo/.qoder/agent-team/` 存放 Writer / Reviewer 子代理定义（`code-write.md`、`pro-reviewer.md`），与 `dual-agent-write` / `dual-agent-review` 配套
- 新增技能后在本表登记；skill 命令必须与项目 README / `CLAUDE.md` 一致，不写敏感信息
- **Skill 编写格式**：frontmatter 仅 `name`（小写连字符）与 `description`（做什么 + 何时用）；正文按「触发场景 → 执行命令/流程 → 边界 → 禁止项 → 参考」组织，有 CI 的项目补「CI 排障映射」；SKILL.md ≤ 500 行，引用的仓库路径必须已跟踪

## ⚠️ Branch Discipline

**CRITICAL: Never work on `main` branch for development, testing, or verification.**

| Phase | 工作内容 | 分支要求 |
|-------|---------|----------|
| 1-5 (需求→收尾) | 代码编写、测试、验证 | ✅ 使用 `feature/*` 分支 |
| 收尾 (PR 合并后) | 文档同步、Wiki 更新 | ✅ main 已合并，可直接更新 |

**Rule**: 
- Stage 3 (开发) → Stage 4 (测试) → Stage 5 (收尾 PR) 都必须在 feature 分支上
- Main 分支仅用于：(1) 接收 PR merge，(2) 生产部署
- 误操作示例：在 main 上 run tests, commit fixes, git merge —abort ❌

**历史教训**: 2026-04-15 在 main 上触发 merge，导致需要回滚到 feature/performance-testing 重新开始 Stage 4 verification

## Worktree Convention

- 默认 worktree 位置：`~/.config/superpowers/worktrees/<repo-name>/`
- 本仓库推荐路径：`~/.config/superpowers/worktrees/michael-zhou-qa-portfolio/`
- 需要隔离开发、测试、设计验证时，优先使用全局 worktree，而不是在仓库内新建 `.worktrees/`

## Development Process（开发流程）

每个新功能/项目遵循 5 阶段流程，**每阶段结束必须暂停等待人工评审**，通过后才能进入下一阶段。

| 阶段 | 活动 | 交付物 | 评审要点 |
|------|------|--------|----------|
| 1. 需求 | Issue 分析、scope 确认、可行性评估 | 需求描述 + 可行性评估 | scope 是否合理、本机环境是否支持 |
| 2. 设计 | 实施计划、架构设计、Plan Review | 实施计划文档 | 架构合理、任务拆分清晰、reviewer 问题已修复 |
| 3. 开发 | TDD 编码、逐步提交 | 代码 + 单元测试 | 代码质量、测试覆盖、commit 规范 |
| 4. 测试 | 本地自测、lint、CI 验证 | 全部测试通过 | lint 通过、所有测试 PASS、CI 绿灯 |
| 5. 收尾 | PR 创建、文档更新、root 注册 | PR merged + 文档同步 | README/CLAUDE.md 更新、Wiki 同步 |

**规则：**
- **每阶段开始时，先对照 checklist 列出本阶段所有交付物**，再逐项完成
- Claude 在每个阶段完成后必须**报告状态并等待确认**，不得自行跳到下一阶段
- 如果评审发现问题，在当前阶段修复后重新评审
- 阶段可根据任务规模简化（小 bugfix 可合并阶段），但需用户同意