---
name: stage-tdd-implement
description: 仓库级 Stage 3 TDD 实现流程技能。按已确认的 Stage 1 范围与 Stage 2 设计，分批先写失败测试、再实现到通过，只改允许文件，保持冻结契约与既有测试，记录每批实际命令/结果并停下等待 Stage 4 确认。当用户确认设计后要求进入 Stage 3、开始编码/实现/TDD、按批次开发时使用。
---

# 5 阶段流程 · Stage 3 TDD 实现

适用于本仓库所有子项目的编码实现阶段；不替代 Stage 1/2 设计或 Stage 4 验证收尾。项目内已有专属 skill/命令优先遵循项目 README / `CLAUDE.md`。

## 触发场景

- 用户已确认 Stage 2 设计，要求进入 Stage 3、开始实现、TDD 编码、按设计分批开发
- 需要把设计文档落成代码与测试，但**不得扩大 scope 或改冻结契约**
- 开发过程中某个批次完成、失败、超修复次数或需要回退决策

## 前置检查（不改文件）

| 检查 | 命令/动作 | 说明 |
|---|---|---|
| 工作区/分支 | `git status --short`、`git branch --show-current` | 登记无关 WIP 全程不动；Stage 3 必须在 `feature/*` 分支，不在 `main` 开发 |
| 从主分支起步 | `git fetch --prune origin`；如在工作分支则确认基线/提交 | 不覆盖他人分支；不把无关改动带入本任务 |
| 设计真源 | 读根 `CLAUDE.md`、目标项目 `CLAUDE.md`/`README.md`、Stage 1 范围文档、Stage 2 设计文档 | 只读需要的章节；设计文档里的文件清单/冻结边界是唯一允许范围 |
| 需求登记 | `docs/REQUIREMENTS-NUMBERING.md` / `docs/REQUIREMENTS-INDEX.md` | 确认需求编号与状态；不自行造号 |
| 基线测试 | 项目既有测试命令（如 `.venv/bin/python -m pytest tests -q`） | 先确认当前基线；输出过长只截取尾部关键结果，不整段贴入对话 |
| 路径引用 | `git ls-files --error-unmatch <path>` | 不引用未跟踪文件作为正式契约；临时产物只放 ignored 目录 |

## 批次循环（每个批次严格执行）

### 1. 列 checklist 与允许文件

- 从设计文档抽取本批 **允许修改/新增文件**、不可改冻结文件、对应验收条目与测试命令。
- 仅在用户确认过的 Stage 3 scope 内工作；发现设计缺口/需改冻结契约 → 停，回 Stage 1/2 请求确认，不自行扩 scope。

### 2. 先写失败测试（Red）

- 在对应测试文件先添加**能真实暴露缺失行为**的失败测试；用临时目录/临时 DB/fake 模型/注入时钟，不调用外部 API/远程模型/网络；不写本机 `.lab`/`.chroma`/`temp` 以外的持久数据。
- 运行定向测试，确认失败原因是“功能尚未实现/断言未满足”，不是测试代码自身错误：
  - `.venv/bin/python -m pytest tests/test_<target>.py -q`
- 设计验证边界：正常、边界、错误分支、权限/隔离、回滚/审计（如适用）、回归风险。
- 如批次按设计需要提交失败测试：提交前核对 `git diff --cached --name-only`；只 `git add <明确测试路径>`；提交信息如 `test: add failing ... tests`。不 `git add -A`/`git add .`。

### 3. 实现到通过（Green）

- 只修改本批允许文件；优先最小实现，复用既有模块/依赖；不新增依赖/框架/服务，不改既有测试断言来迁就实现。
- 保持既有输出、步骤、审计、数据库/权限契约；兼容旧库/旧数据（如设计有要求）。
- 必要配置/错误信息有界、脱敏，不硬编码密钥/敏感信息。
- 运行定向测试到通过；再跑本批相关回归测试与既有回归：
  - 定向：`.venv/bin/python -m pytest tests/test_<target>.py -q`
  - 回归：`.venv/bin/python -m pytest tests -q`（或项目既有等价命令）
  - 项目特有检查：按项目 README/`CLAUDE.md`（如 `check_v1_*.py`、`scripts/demo.py`）
- 同一失败的修复不超过 **2 次**；仍失败立即停止并报告：失败测试、实际错误、已尝试改动、是否需回 Stage 2/请求确认。不得靠删除断言/放宽校验/伪造结果让测试变绿。

### 4. 提交与报告

- 提交前：`python3 scripts/check_sensitive.py`（如适用）；`git diff --check`；`git status --short` 核对无无关改动混入。
- 只 `git add <明确路径>`；`git diff --cached --name-only` 核对；conventional commit（如 `feat: add ...`）；不推送/合并除非用户明确要求。
- 每批结束用表格报告：批次、文件、失败测试命令/结果、实现后测试命令/结果、回归命令/结果、提交 hash、未执行项/风险/待确认。
- 批次之间只在本 Stage 3 已确认范围内继续；**Stage 3 全部完成后必须停下等待确认**，不得自行进入 Stage 4 或收尾。

## 边界

- Stage 3 只实现 Stage 2 已确认设计；不重写设计、不扩大范围、不新增功能惊喜。
- 既有测试语义、冻结文件、数据库/审计/权限契约不得改；确需修改必须先回 Stage 1/2 确认并记录。
- 不启动 dev server、不访问外部 API/远程模型、不引入新依赖/LangGraph/MCP/前端框架；不提交密钥/敏感数据。
- 测试/命令用真实结果；未执行的检查明确标注，不伪造命令输出或通过状态。
- 业务失败要 fail-closed，不能静默放行、编造默认成功或跳过校验；错误消息不泄露内部路径/堆栈/模型原文。

## 禁止项

- 不得在 `main` 上开发、提交或验证；不得 `git add -A` / `git add .` / 破坏无关 WIP。
- 不得跳过失败测试直接写实现后补测试；不得删除/弱化既有测试断言让套件变绿。
- 不得修改冻结契约/既有测试/设计范围而未获确认；不得自行跳到 Stage 4/Stage 5。
- 不得把模型/工具输出直接写入事实、引用、人工确认或记忆；不得绕过权限/审计/回滚语义。
- 不得引用未跟踪文件作为仓库文档链接；不得把 ignored `temp/` 草稿提交入库。
- 不得用 `--admin`、强推、跳过 CI 或弱化门禁完成实现。

## 报告格式

| 项 | 内容 |
|---|---|
| 批次 | 名称/范围 |
| 允许文件 | 本批实际改动路径 |
| 失败测试 | 命令 + 实际失败摘要 |
| 实现后测试 | 命令 + 实际通过数 |
| 回归 | 命令 + 实际结果 |
| 提交 | commit hash（如提交） |
| 未执行/风险 | 如实列出 |
| 待确认 | 需要用户决定的事项 |

## CI 排障映射

- 本地 pytest/契约检查失败：按项目 README/专属 skill（`adas-verify`、`dvp-verify` 等）复跑；只修本轮明确文件。
- 文档/路径检查失败：核对已跟踪路径与敏感检查；不改无关项目。
- CI 红灯未查清前不合并；分支/PR 收尾按项目约定或 `repo-issue-triage`。

## 参考

- 根 `CLAUDE.md`（5 阶段流程、Branch Discipline、Context & Cost Discipline、WIP 工作区提交协议、Qoder Skills 清单）
- 根 `AGENTS.md`、`docs/MODULE-MAPS.md`
- `.qoder/skills/stage-design-review/SKILL.md`（Stage 1/2 范围与设计流程）
- `docs/REQUIREMENTS-NUMBERING.md`、`docs/REQUIREMENTS-INDEX.md`
- 项目级验证技能：`projects/engineering/dual-agent-dev-review-demo/.qoder/skills/dual-agent-write/SKILL.md`、`projects/data/adas-log-toolchain-lab/.qoder/skills/adas-verify/SKILL.md`、`projects/platform/devops-platform-demo/.qoder/skills/dvp-verify/SKILL.md`
