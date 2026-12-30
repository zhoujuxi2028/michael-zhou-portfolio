---
name: stage-close
description: 仓库级 Stage 5 收尾与 PR 合并流程技能。Stage 4 验证确认后同步项目 README/CLAUDE.md/roadmap/需求索引/模块地图，核对明确路径、敏感检查、提交推送、创建含阶段证据/未执行项的 PR，等待 CI 后合并、同步 main、清理分支并收口需求状态。当用户确认进入 Stage 5、要求收尾、走 PR 合并或文档同步时使用。
---

# 5 阶段流程 · Stage 5 收尾与 PR 合并

适用于本仓库所有子项目；不替代 Stage 2 设计、Stage 3 修复或 Stage 4 验证。项目内已有专属 skill/命令优先遵循项目 README / `CLAUDE.md`。

## 触发场景

- 用户已确认 Stage 4 验证记录，要求进入 Stage 5、收尾、同步文档、创建 PR、合并到 `main`
- 需要整理 PR 描述（阶段证据 + 未执行项）、等待 CI、合并、切回 `main`、清理合并分支、收口需求状态

## 起手检查（不改文件）

| 检查 | 命令/动作 | 说明 |
|---|---|---|
| 工作区/分支 | `git status --short`、`git branch --show-current`、`git log --oneline -5` | 必须在 `feature/*` 分支；登记无关 WIP 全程不动；不把无关改动带入 PR |
| 远端状态 | `git fetch --prune origin`、`gh pr list --state open` | 确认是否已有同分支 PR；避免重复/冲突 |
| 验证证据 | 读 Stage 1 范围、Stage 2 设计、Stage 4 验证文档 | 未通过/未确认不得收尾；PR 只引用已记录的实际结果 |
| 需求登记 | `docs/REQUIREMENTS-NUMBERING.md`、`docs/REQUIREMENTS-INDEX.md` | 核对需求编号、当前阶段状态与文档链接 |
| 路径引用 | `git ls-files --error-unmatch <path>` | 只在文档引用 tracked 路径；ignored `temp/` 不能作为正式链接 |

## Stage 5 流程

### 1. 同步文档（只改文档）

按项目与变更内容最小同步，不扩写无关内容：

| 文件 | 更新内容 |
|---|---|
| 项目 `README.md` | 新能力/命令/可选模式/已知限制/验证记录链接 |
| 项目 `CLAUDE.md` | 模块地图（新模块/脚本/测试/文档/数据）与边界（能力范围、非目标、模型/安全边界） |
| 项目 `docs/roadmap.md` | 对应版本状态与实施结论（含不推广/未执行项） |
| `docs/REQUIREMENTS-INDEX.md` | 需求状态与验证/设计文档链接；状态先更新为 `Stage 5`/PR，合并后再收口为已合并 |
| `docs/MODULE-MAPS.md` | 项目摘要发生结构变化时同步一行；避免复制详细模块内容 |
| 其他项目文档 | 仅在确需更新时改；不顺手改无关项目/冻结契约 |

要求：

- 结论与证据一致：通过项、未通过/不推广项、未执行项必须写明；不能只写“已完成”。
- 文档只写聚合与路径，不贴大段原始日志/模型原文/敏感信息。
- 提交前运行敏感检查：`python3 scripts/check_sensitive.py`（无词表时如实记录跳过）；`git diff --check`。

### 2. 提交与推送（明确路径）

- 逐文件 `git add <明确路径>`；禁止 `git add -A` / `git add .`。
- 提交前 `git diff --cached --name-only` 核对仅本阶段文档路径；`git status --short` 确认无无关改动。
- conventional commit（如 `docs: sync <version> stage 5 documentation`）；不要 amend 已推送提交。
- `git push -u origin <feature-branch>`（仅当前 feature 分支，不推 main）。

### 3. 创建 PR

- `gh pr create --base main --head <feature-branch> --title ... --body ...`
- PR 描述必须包含：
  - 摘要与需求编号
  - Stage 1–4 关键证据（实际测试数/真实模型结果/门禁/未通过项）
  - 关键改动文件/文档
  - 未执行项/范围边界/不推广结论（如有）
  - 安全/权限/数据迁移影响（如适用）
- 若仓库要求 PR 描述关闭 issue，每个 issue 单独一行 `Closes #n`；不要合并成一行。

### 4. CI 等待与合并

```bash
gh pr checks <n> --watch --interval 10
```

- 只修本轮明确路径导致的失败；不弱化断言/门禁、不改无关项目；失败时只读关键报错段。
- 不用 `--admin`、强推或跳过 CI。CI 未全绿前不合并。
- 用户明确要求合并后执行：`gh pr merge <n> --merge`（按仓库合入约定；不擅自 squash/rebase）。
- 若仓库规则要求合并后状态更新也走 PR（`main` 受保护，直接 push 会被拒）：从 `main` 新建小分支提交状态收口，走同样 PR/CI/合并，不直接推 `main`。

### 5. 合并后同步与清理

```bash
git switch main && git pull --ff-only origin main
git branch -d <feature-branch>
git fetch --prune origin
```

- 核对 `git branch -vv`、`git branch -r`、`git status --short --branch`、`git log --oneline --decorate -4`。
- 确认远端合并分支已删除；清理自己创建的临时合并分支；不删除他人分支/未合并分支。
- 如需求索引/验证文档需合并后收口为“✅ Stage 5 已合并 PR #n”，按仓库规则走 PR 更新（不直接 push main）。
- 更新 ignored 状态/交接文件（如 `temp/<version>-state.md`），记录合并 commit、PR、分支清理、未执行项。

## 边界

- Stage 5 只做文档同步、提交、PR/CI/合并与状态收口；不改生产代码/测试/依赖。发现代码缺陷应回 Stage 3/4，不在收尾顺手修。
- 不扩大 PR 范围；不把未验证/未确认阶段标记为完成；不隐藏失败或未执行项。
- 不修改 V1/V2/V3/V4 冻结契约；文档同步不改既有行为。
- 不自动启动 dev server；不访问外部 API；不提交原始大报告/敏感词表/密钥。

## 禁止项

- 不得在 `main` 上直接开发/提交/推送；不得 `git add -A` / `git add .` / 破坏无关 WIP。
- 不得跳过 Stage 4 人工确认直接收尾；不得绕过 CI、使用 `--admin`、强推或弱化测试让检查变绿。
- 不得伪造测试/验证/CI 结果；未执行项必须如实写入 PR 与文档。
- 不得引用未跟踪路径；不得把 ignored `temp/` 产物提交入库。
- 不得未经用户要求删除远端/他人分支或合并未确认 PR；不得把不推广/未通过功能写成已通过。

## 报告格式

| 项 | 内容 |
|---|---|
| PR / 状态 | 编号、链接、OPEN/MERGED、合并 commit |
| 分支 | feature → main，是否已清理 |
| 文档同步 | 修改文件列表与提交 hash |
| 检查 | 敏感检查、`git diff --check`、CI 结果 |
| 提交路径 | 明确路径列表；确认无 `git add -A` |
| 未执行/边界 | 如实列出 |
| 工作区 | 当前分支、同步状态、是否干净 |

## CI 排障映射

- 文档/layout 检查失败：核对 tracked 路径、格式、敏感检查；只修本轮文档。
- 项目测试/门禁失败：回对应项目 README/验证 skill 复跑定位；必要时回 Stage 3/4，不在 PR 中弱化断言。
- 合并被 ruleset 拒绝（如 main 保护）：不要强推或 `--admin`；按 PR 方式提交状态更新并等待必需检查。
- PR/issue 收尾细节可参考 `repo-issue-triage`；不替代其 issue 分诊。

## 参考

- 根 `CLAUDE.md`（5 阶段流程、Branch Discipline、Context & Cost Discipline、WIP 工作区提交协议、Qoder Skills 清单）
- 根 `AGENTS.md`、`docs/MODULE-MAPS.md`
- `docs/REQUIREMENTS-NUMBERING.md`、`docs/REQUIREMENTS-INDEX.md`
- `.qoder/skills/stage-design-review/SKILL.md`、`.qoder/skills/stage-tdd-implement/SKILL.md`、`.qoder/skills/stage-verify/SKILL.md`、`.qoder/skills/repo-issue-triage/SKILL.md`
- `scripts/check_sensitive.py`
