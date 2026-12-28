---
name: repo-issue-triage
description: 仓库级 GitHub issue 批量分诊与收尾技能。按“拉取核实 → 分诊排序 → 执行处理 → 关闭评论 / PR 收尾”流程处理 issue 列表，覆盖 gh 命令、CI 轮询、PR 自动关闭 issue 与分支清理。当用户给出 issue 列表、询问哪些 issue 可关闭、要求按顺序处理 issue 或需要完成 PR 合并收尾时使用。
---

# 仓库 Issue 分诊与收尾

适用于本仓库（多项目 portfolio）的跨项目 issue 处理；项目内验证命令优先用各项目 `.qoder/skills/` 下的专属技能。

## 触发场景

- 用户给出 issues 链接或列表，询问“哪些能关闭 / 工作量多大 / 怎么排期”
- 用户要求按顺序依次处理 open issue
- 分支已提交，需要走完 PR → CI → 合并 → 关闭 issue → 分支清理

## 流程

### 阶段 0：起手检查

| 检查项 | 命令 | 说明 |
|--------|------|------|
| 当前分支与工作区 | `git status --short`、`git branch --show-current` | 识别无关 WIP，按根 `CLAUDE.md`「WIP 工作区提交协议」全程不动 |
| 远端 issue | `gh issue list --state open --limit 30` | 确认待处理 issue 编号与范围 |
| 已有 PR / 分支 | `gh pr list --state open` | 避免与进行中的 PR 冲突（尤其共用 `CLAUDE.md` 等文件时） |

开发必须从 `main` 切出独立 `feature/*` 分支；不要在当前分支直接叠加改动，也不要改动他人分支。

### 阶段 1：拉取并核实

逐条 `gh issue view <n> --json title,body,state,labels`，然后对照本地代码与提交历史核实，不能只看标题：

- 提交证据：`git log --oneline --grep "<关键词>"`、`git log -S "<符号>" --oneline`
- 文件现状：`Grep` / `Read` 目标文件；确认引用路径已跟踪用 `git ls-files --error-unmatch <path>`
- 判定“可关闭 / 待做 / 工作量”，并记录涉及的 commit 或文件

### 阶段 2：输出分诊表并排序

用表格汇报：`Issue | 结论（可关/待做） | 证据或改动点 | 工作量`。
排序原则：已完成的先核对关闭 → 低风险收尾 → 代码拆分/重构 → 文档与 IaC → 新增 skill 等增值项；有依赖按依赖顺序。用户确认后按序执行。

### 阶段 3：逐条执行与验证

- 每条 issue 对应一个 todo（`TodoWrite`），最后单列“推送 + PR + 合并 + 关闭”。
- 验证命令使用项目已有 skill（如 `adas-verify`、`dvp-verify`）；长输出只用 `| tail -n 40` 等截取关键段，不整段贴进对话。
- 文档改动核实链接、锚点与引用路径均为已跟踪文件。

### 阶段 4：关闭 issue

- 已完成：`gh issue close <n> --comment "<中文说明：根因/改动 + 证据 commit/PR>"`
- 随 PR 关闭：PR 正文逐行写 `Closes #n`（每个 issue 一行），不集中写一行

### 阶段 5：PR 收尾段（推送 → 合并 → 清理）

| 步骤 | 命令 | 要点 |
|------|------|------|
| 暂存 | `git add <明确路径>` | 禁 `git add -A` / `git add .`；提交前 `git diff --cached --name-only` 核对 |
| 提交 | `git commit -m "..."` | conventional commit；正文可带 `Closes #n` / `Refs #n` |
| 推送 | `git push -u origin <feature-branch>` | 沙箱内 SSH 命令若卡在 known_hosts 提示，确认后提权执行并清理残留进程 |
| 建 PR | `gh pr create --title ... --body ...` | 正文含 Summary、验证结果、逐行 `Closes #n` |
| 盯 CI | `gh pr checks <n> --watch --interval 30` | `skipping` = 路径未命中，不算失败；脚本轮询用退出码判断（`gh pr checks <n>` 退出码 0=全绿 / 1=失败 / 8=pending，可配合 `grep -cw pending`），不要用 awk 按列解析输出（列格式不稳定）；失败时只读关键报错段 |
| 合并 | `gh pr merge <n> --merge` | CI 全绿后执行；不用 `--admin` 或强推 |
| 切回 | `git checkout main && git pull --ff-only` | 保留工作区无关 WIP |
| 清理 | `git branch -d <feature-branch>` | 远端分支若已自动删除则无需操作 |
| 复核 | `gh issue list --state open` 逐条 `gh issue view <n> --json state --jq .state` | 确认目标 issue 全部 CLOSED |

## 边界

- 只处理本仓库 issue 与对应 PR；不动他人进行中的分支与 PR
- 分诊结论基于本地仓库与 `gh` 可见信息，不臆测线上系统状态
- 关闭评论与 PR 正文使用中文、结论式表达

## 禁止项

- 不得在 `main` 上直接开发、提交或验证（根 `CLAUDE.md` Branch Discipline）
- 不得 `git add -A` / `git add .`，不得破坏工作区无关 WIP
- 不得跳过 CI 直接合并，不得用 `--admin`、强推或弱化断言让检查变绿
- 不得引用未跟踪文件；不得在 issue 评论 / PR 正文写敏感信息
- 不得未经确认擅自扩展到排序清单之外的大改动

## 参考

- 根 `CLAUDE.md`（Branch Discipline / Context & Cost Discipline / WIP 工作区提交协议 / Qoder Skills 清单）
- `AGENTS.md`、`docs/MODULE-MAPS.md`
- 项目级技能：`projects/data/adas-log-toolchain-lab/.qoder/skills/adas-verify/SKILL.md`、`projects/platform/devops-platform-demo/.qoder/skills/dvp-verify/SKILL.md`
