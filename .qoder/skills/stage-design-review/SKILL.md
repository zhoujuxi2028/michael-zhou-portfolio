---
name: stage-design-review
description: 仓库级 Stage 1 需求分析与 Stage 2 设计评审流程技能。先读规则真源与目标代码/测试，输出范围/可行性/待确认项，再输出方案对比、数据与接口、测试/Harness、任务拆分与验收清单，并做只读独立复核与问题修复对照；每阶段结束停下等待人工确认。当用户要求做需求分析、可行性评估、设计计划、方案评审或进入下一开发阶段前检查时使用。
---

# 5 阶段流程 · 需求分析与设计评审

适用于本仓库所有子项目的 Stage 1（需求）和 Stage 2（设计）；不替代 Stage 3 编码、Stage 4 测试或 Stage 5 收尾。项目内已有专属 skill/命令优先遵循项目 README / `CLAUDE.md`。

## 触发场景

- 用户要求做新功能/新版本的**需求分析、范围界定、可行性评估**
- 用户要求做**实施计划、架构设计、方案对比、测试/Harness 计划、任务拆分**
- 进入开发前需要**设计评审/独立 reviewer 复核**并修订设计
- 用户问“有哪些需求/是否可行/怎么设计/有什么风险/设计是否完整”

## 起手检查与边界

| 检查 | 命令/动作 | 说明 |
|---|---|---|
| 工作区/分支 | `git status --short`、`git branch --show-current` | 登记无关 WIP 并全程不动；开发/设计文档提交必须在 `feature/*` 分支，不在 `main` 开发 |
| 同步主分支 | `git fetch --prune origin`；从最新 `main` 切 `feature/*` | 不覆盖他人分支 |
| 规则真源 | 读根 `CLAUDE.md`、根 `AGENTS.md`、`docs/MODULE-MAPS.md`、`docs/REQUIREMENTS-NUMBERING.md`、`docs/REQUIREMENTS-INDEX.md` | 只读需要的章节，不整仓通读、不贴全文 |
| 项目规则 | 目标项目 `CLAUDE.md` / `README.md` / `docs/roadmap.md` 与相关设计/验证文档 | 项目规则优先于通用流程；已冻结/禁止修改的契约先列出 |
| 代码证据 | 只读目标模块、相关测试与既有验证记录 | 可行性必须基于代码/测试证据，不凭印象 |
| 路径引用 | `git ls-files --error-unmatch <path>` | 文档里引用的仓库路径必须已跟踪；不引用未跟踪草稿/ignored 文件作为正式链接 |

## Stage 1：需求分析与可行性

### Checklist（先列后做）

1. **范围**：目标、最小范围、用户价值/开发收益、明确不在范围内的项。
2. **非目标与硬约束**：不得推翻的边界、冻结契约、依赖/网络/部署约束、安全/隐私要求。
3. **需求条目**：用可验收的条目编号（项目内 R1… 或需求编号 `REQ-{PROJECT}-{SEQ}`）；每条含验收要点。
4. **数据/方案候选**：如涉及模型/迁移/存储/权限/UI，至少比较 2–3 个候选与取舍（可放 Stage 2 细化，但 Stage 1 标出方向）。
5. **可行性**：基于真实模块/测试证据说明可复用点、缺口、风险、工作量级；不能实现的明确标出。
6. **验证与验收口径**：离线测试、模型/真实验证分层、失败/回退、可判定指标、未执行项口径。
7. **风险与收缩方案**：失败/不达标时保留什么、关闭什么、不推广条件。
8. **待确认决策**：列出需要用户拍板的 1–5 项，给推荐默认。

### 输出与停止

- 项目 `docs/` 下新增范围文档（文件名按项目既有约定，如 `<version>-<topic>-scope.md`）。
- 如适用：在 `docs/REQUIREMENTS-NUMBERING.md` 确认/登记项目前缀，在 `docs/REQUIREMENTS-INDEX.md` 登记需求编号与状态；前缀未登记时停下询问，不自行造号。
- 状态/交接草稿只写 ignored 临时目录（如项目 `temp/`，不提交、不作为正式文档链接）。
- 提交前 `python3 scripts/check_sensitive.py`；只 `git add <明确路径>`，提交前核对 `git diff --cached --name-only`。
- **Stage 1 报告后立即停下**：输出完成项/证据/未执行项/风险/待确认，不进入 Stage 2。

## Stage 2：设计、计划与独立复核

### Checklist（先列后做）

1. **目标/范围/已确认决策**：与 Stage 1 范围逐项对齐，不扩 scope。
2. **方案对比与推荐**：列出备选方案、优点、问题、最终选择；如需迁移/改冻结契约，给迁移、回滚、旧库/旧测试兼容论证。
3. **数据模型与接口**：表/JSON schema、字段/枚举/版本、文件落点、存储/迁移/回滚、错误码与失败语义。
4. **流程/状态机**：正常路径、上限、超时、非法输入、回退/拒绝、循环边界；必要时给状态图/流程表。
5. **权限/审计/UI/边界**：复用现有 RBAC/owner/审计语义；新增事件/事务/回滚；UI 变更与非目标；明确冻结文件清单与允许改动文件。
6. **Harness 与测试矩阵**：离线 pytest（fake 注入、边界、回退、权限/隔离/审计篡改/回滚）、真实模型/手工验证分层（CI 不调用模型）、报告字段与未执行项口径。
7. **任务拆分**：按批次拆分文件所有权、每批测试命令、依赖与提交粒度；避免重叠修改。
8. **风险与收缩**：每项风险给缓解/收缩；验收 checklist 与未执行项。

### 输出与独立复核

- 项目 `docs/` 下新增设计文档（如 `<version>-<topic>-design.md`），包含以上全部内容。
- 需要独立复核时，用**只读 reviewer 子代理/会话**：明确禁止修改文件、只读设计稿+范围+相关代码/测试；要求按 Blocker / Major / Minor 输出“文件/章节 + 问题 + 建议”。
- 按问题逐条修订设计，并在设计文档末尾保留**问题与修复对照表**；不能口头带过或只改一半。
- 复核结论与未解决项写入 Stage 2 报告；提交文档前运行敏感检查并核对 explicit paths。
- **Stage 2 报告后立即停下**：等待人工确认后才可进入 Stage 3；不得自行写实现代码/测试。

## 报告格式（每阶段结束）

用简短中文 + 表格报告：

| 项 | 内容 |
|---|---|
| 阶段 | Stage 1 / Stage 2 |
| 分支/提交 | 分支、commit（如有） |
| 文档 | 范围/设计文档路径 |
| 完成项与证据 | 实际读过的规则/代码/测试命令结果 |
| 未执行项/风险 | 明确列出，不隐瞒 |
| 待确认 | 需要用户拍板的事项 |

## 边界

- 本 skill 只覆盖 Stage 1/2；Stage 3 编码前必须得到确认，测试/CI/合并按根 `CLAUDE.md` 与项目 skill 执行。
- Stage 1/2 默认**不改生产代码/测试/依赖**；除非用户明确要求补充最小原型/验证，否则只改范围/设计文档与需求登记。
- 设计必须可落地到当前仓库：给出真实文件路径、现有可复用模块、测试命令与冻结边界；不写空泛框架清单。
- 真实模型/浏览器验证不是设计阶段默认动作；如需原型证据，必须隔离数据且只写 ignored `temp/`，不能动本机 `.lab/`/`.chroma/`。
- 范围/设计中包含安全、权限或迁移时，必须写清威胁/回滚/兼容与验证证据；不得只写“已考虑”。

## 禁止项

- 不得在 `main` 上开发、提交或验证；不得 `git add -A` / `git add .` / 破坏工作区无关 WIP。
- 不得未经确认进入下一阶段，不得跳过 Stage 1/2 的停下等待确认。
- 不得扩大 scope、暗改冻结契约、删减既有测试/断言以让设计看起来可行。
- 不得伪造测试命令结果、模型输出、证据路径或需求编号；未执行项必须如实标注。
- 不得把 ignored `temp/` 草稿/原型路径作为正式仓库文档链接；不得整仓通读、贴长日志/大段代码/全文文档。
- 不得默认启动 dev server、安装新依赖、访问外部 API/远程模型或引入未批准框架。
- 不得引用未跟踪仓库路径；文档提交前必须确认 tracked；不得在文档/提交中写敏感信息。

## CI 排障映射

- 文档 PR 的 CI 失败：先看是否路径未跟踪/格式/layout 检查（`scripts/check_sensitive.py`、项目布局测试）；只修本轮明确路径，不顺手改无关项目。
- 代码 PR 的 CI 失败：切换到对应项目 README/专属 skill（如 `adas-verify`、`dvp-verify`）复跑；本 skill 不替代代码验证。
- CI 红灯/未确认前不得合并；PR/分支收尾用 `repo-issue-triage` 的 PR 收尾流程或项目约定。

## 参考

- 根 `CLAUDE.md`（5 阶段流程、Branch Discipline、Context & Cost Discipline、WIP 工作区提交协议、Qoder Skills 清单）
- 根 `AGENTS.md`、`docs/MODULE-MAPS.md`
- `docs/REQUIREMENTS-NUMBERING.md`、`docs/REQUIREMENTS-INDEX.md`
- `.qoder/skills/repo-issue-triage/SKILL.md`
- 既有项目技能示例：`projects/engineering/dual-agent-dev-review-demo/.qoder/skills/dual-agent-review/SKILL.md`、`projects/data/adas-log-toolchain-lab/.qoder/skills/adas-verify/SKILL.md`、`projects/platform/devops-platform-demo/.qoder/skills/dvp-verify/SKILL.md`
